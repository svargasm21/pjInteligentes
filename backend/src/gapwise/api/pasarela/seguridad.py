"""Cabeceras de seguridad y tope del cuerpo (ASGI puro, sin BaseHTTPMiddleware).

El tope de 64 KB se aplica a todo lo que no sea `/api/voz` (esa ruta lee el audio por su cuenta con el
tope de 10 MB). Corta aunque `Content-Length` falte o mienta: si el cuerpo llega en trozos y se pasa del
tope, responde 413 y descarta el resto sin pasarlo a la aplicación.
"""

from __future__ import annotations

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from gapwise.api.comun import limites
from gapwise.api.comun.errores import ErrorApiHttp

RUTA_VOZ = "/api/voz"
METODOS_SIN_CUERPO = frozenset({"GET", "HEAD", "OPTIONS"})

CABECERAS = {
    "Content-Security-Policy": (
        "default-src 'self'; media-src 'self' blob:; img-src 'self' data:; object-src 'none'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
    "Permissions-Policy": "microphone=(self)",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}


class CabecerasSeguridad:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        api = scope["path"].startswith("/api/")

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                cabeceras = MutableHeaders(scope=mensaje)
                for nombre, valor in CABECERAS.items():
                    cabeceras.setdefault(nombre, valor)
                if api:  # respuestas de la API (sesión, estado, resultados) nunca se cachean
                    cabeceras.setdefault("Cache-Control", "no-store")
            await send(mensaje)

        await self.app(scope, receive, enviar)


class LimiteCuerpo:
    def __init__(self, app: ASGIApp, maximo: int = limites.CUERPO_JSON_MAX_BYTES) -> None:
        self.app = app
        self.maximo = maximo

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in METODOS_SIN_CUERPO or scope["path"] == RUTA_VOZ:
            await self.app(scope, receive, send)
            return

        declarado = dict(scope["headers"]).get(b"content-length", b"")
        if declarado.isdigit() and int(declarado) > self.maximo:
            await self._rechazar(scope, receive, send)
            return

        recibido = 0
        cortado = False

        async def recibir() -> Message:
            nonlocal recibido, cortado
            if cortado:
                return {"type": "http.disconnect"}
            mensaje = await receive()
            if mensaje["type"] == "http.request":
                recibido += len(mensaje.get("body", b""))
                if recibido > self.maximo:
                    cortado = True
                    await self._rechazar(scope, receive, send)
                    return {"type": "http.disconnect"}
            return mensaje

        async def enviar(mensaje: Message) -> None:
            if not cortado:  # tras el 413 se descarta lo que la aplicación intente responder
                await send(mensaje)

        await self.app(scope, recibir, enviar)

    @staticmethod
    async def _rechazar(scope: Scope, receive: Receive, send: Send) -> None:
        error = ErrorApiHttp("cuerpo_grande")
        await JSONResponse(error.cuerpo(), status_code=error.estado)(scope, receive, send)
