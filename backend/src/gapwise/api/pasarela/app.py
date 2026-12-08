"""Aplicación FastAPI de la pasarela. Sin modelos ni imports pesados (corre en Render, 512 MB).

    uvicorn gapwise.api.pasarela.app:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers

La configuración (`Config.desde_entorno`) se carga al arrancar el servidor (lifespan): si falta el
secreto, el código de acceso es corto o la URL del motor no es https (fuera de desarrollo), el
servidor no arranca. Importar el módulo no exige variables (así se puede exportar el OpenAPI).
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as HTTPExceptionStarlette

from gapwise import __version__
from gapwise.api.comun.errores import instalar_manejadores
from gapwise.api.pasarela.config import Config
from gapwise.api.pasarela.contexto import Contexto
from gapwise.api.pasarela.rutas import router
from gapwise.api.pasarela.seguridad import CabecerasSeguridad, LimiteCuerpo


def _montar_web(app: FastAPI, ruta: Path) -> None:
    """Sirve el frontend compilado en `/` (con vuelta a `index.html` para rutas del cliente)."""
    indice = ruta / "index.html"
    if not indice.is_file():
        return
    raiz = ruta.resolve()

    @app.get("/{ruta_estatica:path}", include_in_schema=False)
    def estatico(ruta_estatica: str):
        if ruta_estatica == "api" or ruta_estatica.startswith("api/"):
            # Una ruta de la API con otro método es 405; una que no existe, 404 (nunca el index.html).
            existe = any(
                getattr(r, "path_regex", None) is not None and r.path_regex.fullmatch("/" + ruta_estatica) is not None
                for r in router.routes
            )
            raise HTTPExceptionStarlette(405 if existe else 404)
        try:
            candidato = (raiz / ruta_estatica).resolve()
            if candidato.is_file() and raiz in candidato.parents:
                return FileResponse(candidato)
        except (OSError, ValueError):
            pass
        return FileResponse(indice)


def crear_app(
    config: Config | None = None,
    transporte: httpx.AsyncBaseTransport | None = None,
    ruta_web: str | Path | None = None,
) -> FastAPI:
    """`config` y `transporte` (motor simulado) son para las pruebas; sin ellos se lee el entorno al arrancar."""

    @asynccontextmanager
    async def vida(app: FastAPI):
        if getattr(app.state, "contexto", None) is None:
            app.state.contexto = Contexto.crear(Config.desde_entorno(), transporte)
        try:
            yield
        finally:
            await app.state.contexto.motor.cerrar()

    app = FastAPI(
        title="Gapwise (pasarela)",
        version=__version__,
        description="API que ve el navegador. Valida y reenvía al motor de IA.",
        docs_url=None,  # sin Swagger en producción; el contrato es frontend/openapi.json
        redoc_url=None,
        lifespan=vida,
    )
    if config is not None:
        app.state.contexto = Contexto.crear(config, transporte)
    instalar_manejadores(app)
    app.include_router(router)
    _montar_web(app, Path(ruta_web) if ruta_web is not None else Path(os.environ.get("GAPWISE_WEB_DIST") or "frontend/dist"))
    app.add_middleware(LimiteCuerpo)
    app.add_middleware(CabecerasSeguridad)  # la más externa: también cubre los 413 y los errores
    return app


app = crear_app()
