"""Rutas de la pasarela (docs/web/api.md §3).

Orden de las comprobaciones en las rutas que usan el motor: Origin (403) -> sesión (401) -> validación
de la entrada (415/413/422) -> estado del motor (503 si está en reposo) -> reenvío. Sin sesión no se
llama al motor (RF-15).
"""

from __future__ import annotations

import re
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Request, Response

from gapwise.dominio.contratos import Debilidad, PerfilDebilidades, Resultado
from gapwise.dominio.categorias import (
    CATEGORIAS_GENERICAS,
    DESCRIPCION_ES,
    ETIQUETA_ES,
    EXCLUIDAS_POR_DEFECTO,
)
from gapwise.dominio.idiomas import IDIOMAS, NOMBRES
from gapwise.api.comun import limites
from gapwise.api.comun.errores import ERRORES, ErrorApiHttp
from gapwise.api.comun.secreto import secretos_coinciden
from gapwise.api.esquemas import (
    CategoriaInfo,
    CodigoIdioma,
    ErrorApi,
    EstadoServicio,
    EstadoSesion,
    EstadoTrabajo,
    IdiomaInfo,
    ResultadoNivel,
    SolicitudAcceso,
    SolicitudCalificar,
    SolicitudNivel,
    SolicitudPractica,
    SolicitudPracticaMotor,
    TextoEjemplo,
    TrabajoCreado,
)
from gapwise.api.pasarela.cliente_motor import validar_respuesta
from gapwise.api.pasarela.contexto import (
    DepContexto,
    DepOrigen,
    DepSesion,
    ip_cliente,
    sesion_opcional,
)
from gapwise.api.pasarela.estaticos import EJEMPLOS
from gapwise.api.pasarela.sesion import SesionActiva

router = APIRouter(prefix="/api")

_ID_TRABAJO = re.compile(r"[A-Za-z0-9_-]{8,64}")


def _errores(*codigos: str) -> dict[int | str, dict]:
    """Documenta en OpenAPI los errores posibles, agrupados por estado HTTP."""
    por_estado: dict[int, list[str]] = {}
    for c in codigos:
        por_estado.setdefault(ERRORES[c][0], []).append(c)
    return {
        estado: {"model": ErrorApi, "description": "Códigos: " + ", ".join(cs)}
        for estado, cs in por_estado.items()
    }


# ------------------------------------------------------------------- Acceso


@router.post(
    "/acceso",
    status_code=204,
    response_class=Response,
    dependencies=[DepOrigen],
    responses=_errores("codigo_invalido", "demasiados_intentos", "origen_invalido", "entrada_invalida", "cuerpo_grande"),
    summary="Entrar con el código de acceso",
    tags=["acceso"],
)
def acceso(solicitud: SolicitudAcceso, peticion: Request, contexto: DepContexto) -> Response:
    ip = ip_cliente(peticion, contexto)
    espera = contexto.intentos.segundos_de_espera(ip)
    if espera:
        raise ErrorApiHttp("demasiados_intentos", cabeceras={"Retry-After": str(espera)})
    if not secretos_coinciden(solicitud.codigo, contexto.config.codigo_acceso):
        contexto.intentos.registrar_fallo(ip)
        raise ErrorApiHttp("codigo_invalido")
    valor, _expira = contexto.sesiones.emitir()
    respuesta = Response(status_code=204)
    # Cookie de sesión del navegador (sin Max-Age); la caducidad de 8 h va firmada dentro del valor.
    respuesta.set_cookie(
        contexto.nombre_cookie,
        valor,
        httponly=True,
        secure=not contexto.config.desarrollo,
        samesite="strict",
        path="/",
    )
    return respuesta


@router.get("/sesion", response_model=EstadoSesion, tags=["acceso"], summary="¿Hay una sesión válida? (no usa el motor)")
def sesion(activa: Annotated[SesionActiva | None, Depends(sesion_opcional)]) -> EstadoSesion:
    if activa is None:
        return EstadoSesion(activa=False, expira=None)
    return EstadoSesion(activa=True, expira=activa.expira)


@router.post(
    "/salir",
    status_code=204,
    response_class=Response,
    dependencies=[DepOrigen],
    responses=_errores("origen_invalido"),
    tags=["acceso"],
    summary="Cerrar la sesión (no usa el motor)",
)
def salir(contexto: DepContexto) -> Response:
    respuesta = Response(status_code=204)
    respuesta.delete_cookie(
        contexto.nombre_cookie,
        path="/",
        httponly=True,
        secure=not contexto.config.desarrollo,
        samesite="strict",
    )
    return respuesta


# ------------------------------------------------------------------- Estado


@router.get(
    "/salud",
    response_model=EstadoServicio,
    summary="Estado del servicio (no despierta la GPU ni devuelve la URL del motor)",
    tags=["estado"],
)
async def salud(contexto: DepContexto) -> EstadoServicio:
    return await contexto.motor.estado_servicio()


@router.post(
    "/motor/encender",
    response_model=EstadoServicio,
    status_code=202,
    dependencies=[DepOrigen],
    responses={
        200: {"model": EstadoServicio, "description": "El motor ya estaba listo."},
        **_errores("sin_sesion", "origen_invalido", "motor_apagado"),
    },
    tags=["estado"],
)
async def encender_motor(contexto: DepContexto, _sesion: DepSesion, respuesta: Response) -> EstadoServicio:
    estado, ya_listo = await contexto.motor.encender()
    if ya_listo:
        respuesta.status_code = 200
    return estado


# ----------------------------------------------------------------- Catálogos


@router.get("/idiomas", response_model=list[IdiomaInfo], tags=["catalogos"])
def idiomas() -> list[IdiomaInfo]:
    return [IdiomaInfo(codigo=c, nombre=NOMBRES[c]) for c in IDIOMAS]


@router.get("/debilidades", response_model=list[CategoriaInfo], tags=["catalogos"])
def debilidades() -> list[CategoriaInfo]:
    return [
        CategoriaInfo(
            id=c,
            etiqueta_es=ETIQUETA_ES[c],
            descripcion_es=DESCRIPCION_ES[c],
            desaconsejada=c in EXCLUIDAS_POR_DEFECTO,
        )
        for c in ETIQUETA_ES
    ]


@router.get("/ejemplos", response_model=list[TextoEjemplo], tags=["catalogos"])
def ejemplos() -> list[TextoEjemplo]:
    return list(EJEMPLOS)


# ------------------------------------------------------------ Análisis (motor)

_ERRORES_MOTOR = (
    "sin_sesion",
    "origen_invalido",
    "motor_encendiendo",
    "motor_apagado",
    "modelo_no_disponible",
    "motor_ocupado",
    "error_motor",
    "tiempo_agotado",
)


@router.post(
    "/nivel",
    response_model=ResultadoNivel,
    dependencies=[DepOrigen],
    responses=_errores("entrada_invalida", "cuerpo_grande", *_ERRORES_MOTOR),
    summary="Estimar el nivel de un texto (síncrono)",
    tags=["analisis"],
)
async def nivel(solicitud: SolicitudNivel, contexto: DepContexto, _sesion: DepSesion) -> ResultadoNivel:
    contexto.motor.preparar_analisis()
    datos = await contexto.motor.enviar(
        "POST", "/motor/nivel", json=solicitud.model_dump(mode="json"), timeout_s=limites.TIMEOUT_NIVEL_S
    )
    return validar_respuesta(ResultadoNivel, datos)


_OPENAPI_AUDIO = {
    "requestBody": {
        "required": True,
        "description": "Audio binario (webm, ogg, mp4, mpeg, wav), hasta 10 MB.",
        "content": {
            tipo: {"schema": {"type": "string", "format": "binary"}}
            for tipo in limites.TIPOS_AUDIO
        },
    }
}


def tipo_base(content_type: str | None) -> str:
    """`audio/webm;codecs=opus` -> `audio/webm` (solo se compara el tipo base, sin mayúsculas)."""
    return (content_type or "").split(";", 1)[0].strip().lower()


@router.post(
    "/voz",
    response_model=TrabajoCreado,
    status_code=202,
    dependencies=[DepOrigen],
    responses=_errores("trabajo_en_curso", "audio_grande", "audio_formato", "entrada_invalida", *_ERRORES_MOTOR),
    openapi_extra=_OPENAPI_AUDIO,
    summary="Analizar un audio (crea un trabajo; el audio no se conserva)",
    tags=["analisis"],
)
async def voz(
    peticion: Request,
    contexto: DepContexto,
    sesion: DepSesion,
    idioma: Annotated[CodigoIdioma | Literal["auto"], Query()] = "auto",
    modo_mixto: Annotated[bool, Query()] = False,
) -> TrabajoCreado:
    tipo = tipo_base(peticion.headers.get("content-type"))
    if tipo not in limites.TIPOS_AUDIO:
        raise ErrorApiHttp("audio_formato")
    declarado = peticion.headers.get("content-length", "")
    if declarado.isdigit() and int(declarado) > limites.AUDIO_MAX_BYTES:
        raise ErrorApiHttp("audio_grande")
    contexto.motor.preparar_analisis()

    # El audio vive solo en memoria: sin archivos temporales ni UploadFile. Se corta al pasar el tope
    # aunque Content-Length falte o mienta, y las referencias se sueltan en `finally`.
    acumulado = bytearray()
    datos: bytes | None = None
    try:
        async for trozo in peticion.stream():
            acumulado += trozo
            if len(acumulado) > limites.AUDIO_MAX_BYTES:
                raise ErrorApiHttp("audio_grande")
        if not acumulado:
            raise ErrorApiHttp("entrada_invalida", "El audio está vacío.")
        datos = bytes(acumulado)
        acumulado.clear()
        respuesta = await contexto.motor.enviar(
            "POST",
            "/motor/trabajos/voz",
            content=datos,
            headers={"Content-Type": tipo},
            params={"sesion": sesion.sesion_motor, "idioma": idioma, "modo_mixto": "true" if modo_mixto else "false"},
            timeout_s=limites.TIMEOUT_CREAR_VOZ_S,
        )
    finally:
        acumulado.clear()
        datos = None
    return validar_respuesta(TrabajoCreado, respuesta)


def armar_perfil(solicitud: SolicitudPractica) -> PerfilDebilidades:
    """El perfil lo arma la pasarela: el cliente no puede inyectar evidencias, frases ni tema en el prompt."""
    categorias = list(CATEGORIAS_GENERICAS) if solicitud.modo == "generico" else solicitud.categorias
    return PerfilDebilidades(
        id="web-" + uuid4().hex[:12],
        nivel_estimado=solicitud.nivel,
        nivel_objetivo=solicitud.nivel,
        debilidades=[Debilidad(categoria=c, conteo=0, por_100_palabras=0.0, evidencias=[]) for c in categorias],
        frases_del_usuario=[],
        tema=None,
        fuente="manual",
        num_palabras=0,
    )


@router.post(
    "/practica",
    response_model=TrabajoCreado,
    status_code=202,
    dependencies=[DepOrigen],
    responses=_errores("trabajo_en_curso", "entrada_invalida", "cuerpo_grande", *_ERRORES_MOTOR),
    summary="Generar ejercicios (crea un trabajo)",
    tags=["analisis"],
)
async def practica(solicitud: SolicitudPractica, contexto: DepContexto, sesion: DepSesion) -> TrabajoCreado:
    contexto.motor.preparar_analisis()
    cuerpo = SolicitudPracticaMotor(perfil=armar_perfil(solicitud), modo=solicitud.modo)
    datos = await contexto.motor.enviar(
        "POST",
        "/motor/trabajos/practica",
        json=cuerpo.model_dump(mode="json"),
        params={"sesion": sesion.sesion_motor},
        timeout_s=limites.TIMEOUT_CREAR_PRACTICA_S,
    )
    return validar_respuesta(TrabajoCreado, datos)


@router.get(
    "/trabajos/{id}",
    response_model=EstadoTrabajo,
    responses=_errores("entrada_invalida", "sin_sesion", "trabajo_no_encontrado", "motor_apagado", "motor_encendiendo", "error_motor", "tiempo_agotado"),
    summary="Consultar un trabajo (sondeo cada 2 s)",
    tags=["analisis"],
)
async def trabajo(id: str, contexto: DepContexto, sesion: DepSesion) -> EstadoTrabajo:
    if not _ID_TRABAJO.fullmatch(id):
        raise ErrorApiHttp("trabajo_no_encontrado")
    contexto.motor.preparar_consulta_trabajo()
    datos = await contexto.motor.enviar(
        "GET",
        "/motor/trabajos/" + quote(id, safe=""),
        params={"sesion": sesion.sesion_motor},
        timeout_s=limites.TIMEOUT_CONSULTAR_TRABAJO_S,
    )
    return validar_respuesta(EstadoTrabajo, datos)


@router.post(
    "/calificar",
    response_model=Resultado,
    dependencies=[DepOrigen],
    responses=_errores("entrada_invalida", "cuerpo_grande", *_ERRORES_MOTOR),
    summary="Calificar la respuesta a un ejercicio (síncrono)",
    tags=["analisis"],
)
async def calificar(solicitud: SolicitudCalificar, contexto: DepContexto, _sesion: DepSesion) -> Resultado:
    contexto.motor.preparar_analisis()
    datos = await contexto.motor.enviar(
        "POST", "/motor/calificar", json=solicitud.model_dump(mode="json"), timeout_s=limites.TIMEOUT_CALIFICAR_S
    )
    return validar_respuesta(Resultado, datos)
