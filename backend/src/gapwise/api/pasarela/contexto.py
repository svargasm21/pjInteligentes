"""Estado de la pasarela y dependencias de FastAPI (sesión, origen, IP)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, Request

from gapwise.api.comun import limites
from gapwise.api.comun.errores import ErrorApiHttp
from gapwise.api.pasarela.cliente_motor import ClienteMotor
from gapwise.api.pasarela.config import Config
from gapwise.api.pasarela.sesion import LimiteIntentos, SesionActiva, Sesiones


@dataclass
class Contexto:
    config: Config
    sesiones: Sesiones
    intentos: LimiteIntentos
    motor: ClienteMotor

    @classmethod
    def crear(cls, config: Config, transporte: httpx.AsyncBaseTransport | None = None) -> Contexto:
        return cls(
            config=config,
            sesiones=Sesiones(config.secreto, config.codigo_acceso),
            intentos=LimiteIntentos(),
            motor=ClienteMotor(config, transporte),
        )

    @property
    def nombre_cookie(self) -> str:
        # El prefijo __Host- exige Secure; en desarrollo (http) el navegador rechazaría la cookie.
        return "gapwise-dev" if self.config.desarrollo else limites.NOMBRE_COOKIE


def obtener_contexto(peticion: Request) -> Contexto:
    contexto = getattr(peticion.app.state, "contexto", None)
    if contexto is None:  # la configuración no cargó (solo ocurre si no se ejecutó el arranque)
        raise ErrorApiHttp("motor_apagado")
    return contexto


DepContexto = Annotated[Contexto, Depends(obtener_contexto)]


def _normalizar(origen: str) -> str:
    return origen.strip().rstrip("/").lower()


def origen_propio(peticion: Request, contexto: Contexto) -> str:
    """Origen con el que el navegador sirve la app: esquema + cabecera Host."""
    host = peticion.headers.get("host", "")
    esquema = "http" if contexto.config.desarrollo and peticion.url.scheme == "http" else "https"
    return f"{esquema}://{host}"


def exigir_origen(peticion: Request, contexto: DepContexto) -> None:
    """CSRF: todo POST debe traer `Origin` igual al origen propio (o a uno permitido en `config`)."""
    origen = peticion.headers.get("origin")
    if origen and origen != "null":
        permitidos = {_normalizar(origen_propio(peticion, contexto)), *map(_normalizar, contexto.config.origenes_permitidos)}
        if _normalizar(origen) in permitidos:
            return
    raise ErrorApiHttp("origen_invalido")


def ip_cliente(peticion: Request, contexto: Contexto) -> str:
    """IP del cliente. En producción sale de `X-Forwarded-For` (el último salto de confianza)."""
    if not contexto.config.desarrollo:
        reenviadas = [p.strip() for p in peticion.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(reenviadas) >= contexto.config.saltos_proxy:
            return reenviadas[-contexto.config.saltos_proxy]
    return peticion.client.host if peticion.client else "desconocida"


def sesion_opcional(peticion: Request, contexto: DepContexto) -> SesionActiva | None:
    return contexto.sesiones.validar(peticion.cookies.get(contexto.nombre_cookie))


def requiere_sesion(sesion: Annotated[SesionActiva | None, Depends(sesion_opcional)]) -> SesionActiva:
    if sesion is None:
        raise ErrorApiHttp("sin_sesion")
    return sesion


DepSesion = Annotated[SesionActiva, Depends(requiere_sesion)]
DepOrigen = Depends(exigir_origen)
