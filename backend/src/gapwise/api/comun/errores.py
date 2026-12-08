"""Códigos de error y mensajes en español (docs/web/api.md §1) y manejadores de FastAPI.

Toda respuesta de error tiene la forma `esquemas.ErrorApi {codigo, mensaje}`. Los 422 de FastAPI
se traducen a ese formato sin el campo `input`, para no devolver (ni registrar) lo que escribió
la persona.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import FastAPI

# codigo -> (HTTP por defecto, mensaje por defecto)
ERRORES: dict[str, tuple[int, str]] = {
    "sin_sesion": (401, "Tu sesión no es válida o caducó. Escribe el código de acceso."),
    "codigo_invalido": (401, "El código de acceso no es correcto."),
    "firma_invalida": (401, "Petición no autorizada."),
    "origen_invalido": (403, "Petición rechazada por seguridad."),
    "no_encontrado": (404, "No encontré lo que buscas."),
    "trabajo_no_encontrado": (
        404,
        "No encontré ese análisis; puede que el motor se haya reiniciado. Vuelve a enviarlo.",
    ),
    "metodo_no_permitido": (405, "Método no permitido."),
    "trabajo_en_curso": (409, "Ya tienes un análisis en curso. Espera a que termine."),
    "audio_grande": (413, "El audio pasa de 10 MB. Graba como máximo 2 minutos."),
    "cuerpo_grande": (413, "La petición es demasiado grande."),
    "audio_formato": (415, "Formato de audio no admitido. Usa webm, ogg, mp4, mp3 o wav."),
    "entrada_invalida": (422, "Los datos enviados no son válidos."),
    "demasiados_intentos": (429, "Demasiados intentos. Prueba de nuevo en 10 minutos."),
    "motor_apagado": (503, "El motor de IA no está disponible ahora."),
    "motor_encendiendo": (
        503,
        "El motor de IA se está encendiendo (1–2 minutos). Lo verás como «listo» en Inicio.",
    ),
    "modelo_no_disponible": (503, "El modelo de voz no está cargado."),
    "motor_ocupado": (503, "El motor está atendiendo a otras personas. Prueba en un momento."),
    "error_motor": (502, "El motor de IA respondió con un error. Prueba de nuevo."),
    "tiempo_agotado": (504, "El motor tardó demasiado en responder."),
    # Solo dentro de EstadoTrabajo.error
    "audio_largo": (422, "El audio es demasiado largo. Graba como máximo 2 minutos."),
    "audio_corto": (422, "El audio es demasiado corto. Graba al menos un segundo."),
    "audio_ilegible": (422, "No pude leer el audio. Prueba con otra grabación."),
    "error_generacion": (422, "No pude generar ejercicios. Prueba con otras debilidades."),
    "error_interno": (500, "Ocurrió un error inesperado. Prueba de nuevo."),
}


class ErrorApiHttp(Exception):
    """Error de la API con código estable y mensaje en español.

    Si no se da `estado` ni `mensaje`, se toman de `ERRORES`.
    """

    def __init__(
        self,
        codigo: str,
        mensaje: str | None = None,
        *,
        estado: int | None = None,
        cabeceras: dict[str, str] | None = None,
    ) -> None:
        if codigo not in ERRORES:
            raise ValueError(f"Código de error desconocido: {codigo!r}")
        estado_base, mensaje_base = ERRORES[codigo]
        self.codigo = codigo
        self.mensaje = mensaje or mensaje_base
        self.estado = estado or estado_base
        self.cabeceras = cabeceras or {}
        super().__init__(f"{self.estado} {codigo}")

    def cuerpo(self) -> dict[str, str]:
        return {"codigo": self.codigo, "mensaje": self.mensaje}


def mensaje_de(codigo: str) -> str:
    return ERRORES[codigo][1]


def _respuesta(error: ErrorApiHttp):
    from fastapi.responses import JSONResponse

    return JSONResponse(error.cuerpo(), status_code=error.estado, headers=error.cabeceras or None)


def _campo(error_pydantic: dict) -> str:
    loc = [str(p) for p in error_pydantic.get("loc", ()) if p not in ("body", "query", "path")]
    return ".".join(loc) if loc else "la petición"


def instalar_manejadores(app: FastAPI) -> None:
    """Registra los manejadores que convierten cualquier error en `ErrorApi`."""
    from fastapi.exceptions import RequestValidationError
    from starlette.exceptions import HTTPException as HTTPExceptionStarlette

    @app.exception_handler(ErrorApiHttp)
    async def _error_api(_peticion, exc: ErrorApiHttp):
        return _respuesta(exc)

    @app.exception_handler(RequestValidationError)
    async def _validacion(_peticion, exc: RequestValidationError):
        # Solo se usa la ubicación del error; nunca `input` ni `ctx` (pueden contener lo escrito).
        campos = sorted({_campo(e) for e in exc.errors()})
        mensaje = "Revisa los datos enviados (" + ", ".join(campos) + ")." if campos else None
        # Mensaje propio de la regla de categorías (api.md): no se refleja nada de lo enviado.
        if any("Elige entre" in str(e.get("msg", "")) for e in exc.errors()):
            mensaje = "Elige entre 1 y 3 debilidades."
        return _respuesta(ErrorApiHttp("entrada_invalida", mensaje))

    @app.exception_handler(HTTPExceptionStarlette)
    async def _http(_peticion, exc: HTTPExceptionStarlette):
        codigo = {404: "no_encontrado", 405: "metodo_no_permitido"}.get(exc.status_code)
        if codigo is None:
            return _respuesta(ErrorApiHttp("error_interno", "La petición no se pudo atender.", estado=exc.status_code))
        return _respuesta(ErrorApiHttp(codigo, cabeceras=dict(exc.headers or {})))
