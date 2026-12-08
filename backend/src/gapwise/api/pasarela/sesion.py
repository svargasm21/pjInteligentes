"""Cookie de sesión firmada y límite de intentos del código de acceso (arquitectura D4).

La cookie no tiene estado en el servidor:
`base64url({"sid", "exp"}) + "." + base64url(HMAC-SHA256(clave_sesion, carga))`.
`clave_sesion = HMAC(secreto, "sesion\\n" + codigo)`, así que cambiar el código (o el secreto)
invalida todas las sesiones anteriores. Solo biblioteca estándar.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from gapwise.api.comun import limites


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _desb64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


@dataclass(frozen=True)
class SesionActiva:
    sid: str
    sesion_motor: str  # identificador opaco (32 hex) que se envía al motor
    expira: datetime


class Sesiones:
    def __init__(self, secreto: str, codigo: str, reloj: Callable[[], float] = time.time) -> None:
        self._clave = hmac.new(secreto.encode(), b"sesion\n" + codigo.encode(), hashlib.sha256).digest()
        self._reloj = reloj

    def _firmar(self, carga: str) -> str:
        return _b64(hmac.new(self._clave, carga.encode("ascii"), hashlib.sha256).digest())

    def sesion_motor(self, sid: str) -> str:
        return hmac.new(self._clave, sid.encode(), hashlib.sha256).hexdigest()[:32]

    def emitir(self) -> tuple[str, datetime]:
        """Crea una sesión nueva. Devuelve (valor de la cookie, expiración)."""
        exp = int(self._reloj()) + limites.SESION_HORAS * 3600
        carga = _b64(json.dumps({"sid": secrets.token_hex(16), "exp": exp}, separators=(",", ":")).encode())
        return f"{carga}.{self._firmar(carga)}", datetime.fromtimestamp(exp, timezone.utc)

    def validar(self, valor: str | None) -> SesionActiva | None:
        """Devuelve la sesión si la firma es correcta y no caducó; si no, None."""
        if not valor or valor.count(".") != 1 or len(valor) > 512:
            return None
        carga, firma = valor.split(".")
        try:
            if not hmac.compare_digest(firma.encode("ascii"), self._firmar(carga).encode("ascii")):
                return None
            datos = json.loads(_desb64(carga))
            sid, exp = datos["sid"], datos["exp"]
        except (ValueError, KeyError, TypeError, UnicodeError):
            return None
        if not isinstance(sid, str) or not isinstance(exp, int) or isinstance(exp, bool) or not sid:
            return None
        if exp <= self._reloj():
            return None
        return SesionActiva(sid=sid, sesion_motor=self.sesion_motor(sid), expira=datetime.fromtimestamp(exp, timezone.utc))


class LimiteIntentos:
    """5 fallos por IP cada 10 min, en memoria (se reinicia si Render duerme)."""

    def __init__(
        self,
        maximo: int = limites.INTENTOS_MAX,
        ventana_s: float = limites.VENTANA_INTENTOS_S,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._maximo, self._ventana, self._reloj = maximo, ventana_s, reloj
        self._fallos: dict[str, deque[float]] = {}

    def _depurar(self, ip: str) -> deque[float]:
        fallos = self._fallos.setdefault(ip, deque())
        limite = self._reloj() - self._ventana
        while fallos and fallos[0] <= limite:
            fallos.popleft()
        if not fallos:
            self._fallos.pop(ip, None)
        return fallos

    def segundos_de_espera(self, ip: str) -> int:
        """0 si puede intentar; si no, segundos hasta que caduque el fallo más antiguo."""
        fallos = self._depurar(ip)
        if len(fallos) < self._maximo:
            return 0
        return max(1, int(fallos[0] + self._ventana - self._reloj()) + 1)

    def registrar_fallo(self, ip: str) -> None:
        self._fallos.setdefault(ip, deque()).append(self._reloj())
        if len(self._fallos) > 10_000:  # defensa de memoria
            for otra in list(self._fallos):
                self._depurar(otra)
