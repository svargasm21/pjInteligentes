"""Aplicación FastAPI del motor (docs/web/api.md §4). Solo la llama la pasarela.

    uvicorn gapwise.api.motor.app:app --host 127.0.0.1 --port 8001

- Todas las rutas exigen `X-Gapwise-Secreto` (`401 firma_invalida` antes de procesar nada).
- Los modelos se cargan una vez en el `lifespan` (o los inyecta `crear_app(servicios=...)`, como hacen las
  pruebas y `modal_app.py`). Si uno falta, su ruta responde `503 modelo_no_disponible`.
- Texto y calificación son síncronos (en un hilo, con plazo); voz y práctica son trabajos de la cola.
- El audio se lee a memoria con tope de 10 MB y nunca se escribe a disco.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.concurrency import run_in_threadpool

from gapwise import __version__
from gapwise.dominio.contratos import Resultado
from gapwise.api.comun import limites
from gapwise.api.comun.errores import ErrorApiHttp, instalar_manejadores, mensaje_de
from gapwise.api.comun.secreto import exigir_secreto, leer_secreto
from gapwise.api.esquemas import (
    CodigoIdioma,
    ErrorApi,
    EstadoMotor,
    EstadoTrabajo,
    ResultadoNivel,
    SolicitudCalificar,
    SolicitudNivel,
    SolicitudPracticaMotor,
    TrabajoCreado,
)
from gapwise.api.motor import servicio
from gapwise.api.motor.cola import Trabajo
from gapwise.api.motor.config import ConfigMotor, validar_secreto
from gapwise.api.motor.modelos import Servicios, cargar_servicios

SesionId = Annotated[str, Query(pattern=r"^[0-9a-f]{32}$", description="Identificador opaco de la sesión.")]


def obtener(peticion: Request) -> Servicios:
    s = getattr(peticion.app.state, "servicios", None)
    if s is None:  # el lifespan aún no terminó de cargar
        raise ErrorApiHttp("modelo_no_disponible")
    return s


Dep = Annotated[Servicios, Depends(obtener)]


def tipo_base(content_type: str | None) -> str:
    """`audio/webm;codecs=opus` -> `audio/webm` (la pasarela reenvía solo el tipo base)."""
    return (content_type or "").split(";", 1)[0].strip().lower()


def _creado(cola, trabajo: Trabajo) -> TrabajoCreado:
    return TrabajoCreado(id=trabajo.id, tipo=trabajo.tipo, estado=trabajo.estado, posicion=cola.posicion(trabajo))  # type: ignore[arg-type]


def _estado_trabajo(cola, t: Trabajo) -> EstadoTrabajo:
    error = ErrorApi(codigo=t.error, mensaje=mensaje_de(t.error)) if t.error else None
    listo = t.estado == "listo"
    return EstadoTrabajo(
        id=t.id,
        tipo=t.tipo,  # type: ignore[arg-type]
        estado=t.estado,  # type: ignore[arg-type]
        posicion=cola.posicion(t) if t.estado == "en_cola" else None,
        progreso=t.progreso,
        segundos=t.segundos,
        error=error,
        voz=t.resultado if listo and t.tipo == "voz" else None,
        practica=t.resultado if listo and t.tipo == "practica" else None,
    )


def crear_app(servicios: Servicios | None = None, secreto: str | None = None, config: ConfigMotor | None = None) -> FastAPI:
    """`servicios` y `secreto` son para pruebas y para Modal; sin ellos se leen del entorno al arrancar."""

    @asynccontextmanager
    async def vida(app: FastAPI):
        if secreto is None:
            validar_secreto(leer_secreto())
        if getattr(app.state, "servicios", None) is None:
            app.state.servicios = await run_in_threadpool(cargar_servicios, config or ConfigMotor.desde_entorno())
        app.state.servicios.cola.iniciar()
        try:
            yield
        finally:
            app.state.servicios.cola.detener()

    app = FastAPI(
        title="Gapwise (motor)",
        version=__version__,
        description="Motor de IA: solo lo llama la pasarela, con la cabecera X-Gapwise-Secreto.",
        docs_url=None,
        redoc_url=None,
        lifespan=vida,
    )
    app.state.servicios = servicios
    instalar_manejadores(app)

    router = APIRouter(
        prefix="/motor",
        dependencies=[Depends(exigir_secreto((lambda: secreto) if secreto is not None else leer_secreto))],
    )

    @router.get("/salud", response_model=EstadoMotor, summary="Estado de cada modelo")
    def salud(s: Dep) -> EstadoMotor:
        return s.estado(__version__)

    @router.post("/nivel", response_model=ResultadoNivel, summary="Nivel de un texto (síncrono)")
    async def nivel(solicitud: SolicitudNivel, s: Dep) -> ResultadoNivel:
        if not s.hay_clasificador:
            raise ErrorApiHttp("modelo_no_disponible", "El clasificador de nivel no está cargado.")
        try:
            return await asyncio.wait_for(
                run_in_threadpool(servicio.analizar_texto, s, solicitud), limites.limite_proceso_s("texto")
            )
        except asyncio.TimeoutError:
            raise ErrorApiHttp("tiempo_agotado") from None

    @router.post("/calificar", response_model=Resultado, summary="Calificar una respuesta (síncrono)")
    async def calificar(solicitud: SolicitudCalificar, s: Dep) -> Resultado:
        if not s.calificacion:
            raise ErrorApiHttp("modelo_no_disponible", "La calificación no está disponible.")
        try:
            return await asyncio.wait_for(
                run_in_threadpool(servicio.calificar_respuesta, solicitud), limites.limite_proceso_s("calificar")
            )
        except asyncio.TimeoutError:
            raise ErrorApiHttp("tiempo_agotado") from None

    @router.post("/trabajos/voz", response_model=TrabajoCreado, status_code=202, summary="Crear un trabajo de voz")
    async def crear_voz(
        peticion: Request,
        s: Dep,
        sesion: SesionId,
        idioma: Annotated[CodigoIdioma | Literal["auto"], Query()] = "auto",
        modo_mixto: Annotated[bool, Query()] = False,
    ) -> TrabajoCreado:
        if tipo_base(peticion.headers.get("content-type")) not in limites.TIPOS_AUDIO:
            raise ErrorApiHttp("audio_formato")
        declarado = peticion.headers.get("content-length", "")
        if declarado.isdigit() and int(declarado) > limites.AUDIO_MAX_BYTES:
            raise ErrorApiHttp("audio_grande")
        if not s.hay_voz:
            raise ErrorApiHttp("modelo_no_disponible")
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
            trabajo = s.cola.crear(
                "voz", sesion, datos, lambda t: servicio.analizar_voz(s, t, idioma, modo_mixto),
                limites.limite_proceso_s("voz"),
            )
        finally:  # el trabajo guarda su propia referencia; aquí se sueltan las demás
            acumulado.clear()
            datos = None
        return _creado(s.cola, trabajo)

    @router.post("/trabajos/practica", response_model=TrabajoCreado, status_code=202, summary="Crear un trabajo de práctica")
    def crear_practica(solicitud: SolicitudPracticaMotor, s: Dep, sesion: SesionId) -> TrabajoCreado:
        if not s.hay_practica:
            raise ErrorApiHttp("modelo_no_disponible", "El generador de ejercicios no está disponible.")
        trabajo = s.cola.crear(
            "practica", sesion, None,
            lambda t: servicio.generar_practica(s, t, solicitud.perfil, solicitud.modo),
            limites.limite_proceso_s("practica"),
        )
        return _creado(s.cola, trabajo)

    @router.get("/trabajos/{id}", response_model=EstadoTrabajo, summary="Consultar un trabajo")
    def consultar(id: str, s: Dep, sesion: SesionId) -> EstadoTrabajo:
        trabajo = s.cola.obtener(id, sesion)
        if trabajo is None:
            raise ErrorApiHttp("trabajo_no_encontrado")
        return _estado_trabajo(s.cola, trabajo)

    app.include_router(router)
    return app


app = crear_app()
