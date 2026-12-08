"""Configuración de la pasarela: solo variables de entorno (docs/web/arquitectura.md §5).

`Config.desde_entorno()` falla con `ConfigError` si falta el secreto, si es débil, si el código de
acceso tiene menos de 12 caracteres o si la URL del motor no es https fuera de desarrollo. Los
valores secretos no aparecen en `repr`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from gapwise.api.comun import limites

# Orígenes que acepta la comprobación de Origin solo en desarrollo (el proxy de Vite reescribe el
# Origin al destino, http://127.0.0.1:8000; si no, el navegador manda el de Vite).
ORIGENES_DESARROLLO: tuple[str, ...] = (
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
)


class ConfigError(RuntimeError):
    """La configuración no permite arrancar. El mensaje nunca incluye valores secretos."""


@dataclass(frozen=True)
class Config:
    secreto: str = field(repr=False)
    codigo_acceso: str = field(repr=False)
    motor_url: str | None = None
    entorno: str = "produccion"
    reposo_s: float = limites.REPOSO_MOTOR_S
    origenes_extra: tuple[str, ...] = ()
    saltos_proxy: int = 1

    @property
    def desarrollo(self) -> bool:
        return self.entorno == "desarrollo"

    @property
    def origenes_permitidos(self) -> tuple[str, ...]:
        base = ORIGENES_DESARROLLO if self.desarrollo else ()
        return tuple(dict.fromkeys((*base, *self.origenes_extra)))

    @classmethod
    def desde_entorno(cls, entorno: dict[str, str] | None = None) -> Config:
        env = os.environ if entorno is None else entorno

        def leer(nombre: str) -> str:
            return env.get(nombre, "").strip()

        modo = leer("GAPWISE_ENTORNO") or "produccion"
        if modo not in ("produccion", "desarrollo"):
            raise ConfigError("GAPWISE_ENTORNO debe ser «produccion» o «desarrollo».")

        secreto = leer("GAPWISE_MOTOR_SECRETO")
        if not secreto:
            raise ConfigError("Falta la variable GAPWISE_MOTOR_SECRETO.")
        if len(secreto) < limites.SECRETO_MIN_CONFIG:
            raise ConfigError(f"GAPWISE_MOTOR_SECRETO debe tener al menos {limites.SECRETO_MIN_CONFIG} caracteres.")

        codigo = leer("GAPWISE_CODIGO_ACCESO")
        if not codigo:
            raise ConfigError("Falta la variable GAPWISE_CODIGO_ACCESO.")
        if len(codigo) < limites.CODIGO_ACCESO_MIN_CONFIG:
            raise ConfigError(
                f"GAPWISE_CODIGO_ACCESO debe tener al menos {limites.CODIGO_ACCESO_MIN_CONFIG} caracteres."
            )

        return cls(
            secreto=secreto,
            codigo_acceso=codigo,
            motor_url=_validar_url(leer("GAPWISE_MOTOR_URL"), desarrollo=modo == "desarrollo"),
            entorno=modo,
            reposo_s=_positivo(leer("GAPWISE_MOTOR_REPOSO_S"), limites.REPOSO_MOTOR_S, "GAPWISE_MOTOR_REPOSO_S"),
            origenes_extra=tuple(o.strip().rstrip("/") for o in leer("GAPWISE_ORIGENES").split(",") if o.strip()),
            saltos_proxy=int(_positivo(leer("GAPWISE_SALTOS_PROXY"), 1, "GAPWISE_SALTOS_PROXY")),
        )


def _positivo(texto: str, por_defecto: float, nombre: str) -> float:
    if not texto:
        return por_defecto
    try:
        valor = float(texto)
    except ValueError:
        raise ConfigError(f"{nombre} debe ser un número.") from None
    if valor <= 0:
        raise ConfigError(f"{nombre} debe ser positivo.")
    return valor


def _validar_url(url: str, *, desarrollo: bool) -> str | None:
    """Devuelve la URL sin barra final, o None si no hay (modo degradado)."""
    if not url:
        return None
    partes = urlsplit(url)
    if partes.scheme not in ("http", "https") or not partes.hostname:
        raise ConfigError("GAPWISE_MOTOR_URL no es una URL válida.")
    if partes.username or partes.password or partes.query or partes.fragment:
        raise ConfigError("GAPWISE_MOTOR_URL no debe llevar credenciales, parámetros ni fragmento.")
    if partes.scheme == "http" and not (desarrollo and partes.hostname in ("127.0.0.1", "localhost")):
        raise ConfigError("GAPWISE_MOTOR_URL debe ser https (http solo en desarrollo con 127.0.0.1).")
    return url.rstrip("/")
