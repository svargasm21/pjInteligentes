"""Secreto compartido pasarela -> motor (cabecera `X-Gapwise-Secreto`, docs/web/arquitectura.md D2).

El secreto solo viene de la variable de entorno `GAPWISE_MOTOR_SECRETO`. Nunca se registra en logs
ni se devuelve en una respuesta.
"""

from __future__ import annotations

import hmac
import os
from collections.abc import Callable

CABECERA = "X-Gapwise-Secreto"
VARIABLE = "GAPWISE_MOTOR_SECRETO"


def leer_secreto(entorno: dict[str, str] | None = None) -> str | None:
    """Devuelve el secreto configurado, o None si falta o está vacío."""
    env = os.environ if entorno is None else entorno
    valor = env.get(VARIABLE, "").strip()
    return valor or None


def secretos_coinciden(recibido: str | None, esperado: str | None) -> bool:
    """Compara en tiempo constante. Falso si falta alguno de los dos (nunca acepta un vacío)."""
    if not recibido or not esperado:
        return False
    # Se compara en bytes: compare_digest con `str` falla si hay caracteres no ASCII.
    return hmac.compare_digest(recibido.encode("utf-8"), esperado.encode("utf-8"))


def cabeceras_motor(secreto: str) -> dict[str, str]:
    """Cabeceras que la pasarela añade a cada petición al motor."""
    return {CABECERA: secreto}


def exigir_secreto(obtener_secreto: Callable[[], str | None] = leer_secreto):
    """Fabrica la dependencia de FastAPI para las rutas `/motor/*`.

    Sin cabecera, con una incorrecta o sin secreto configurado: `401 firma_invalida` antes de
    procesar nada. `obtener_secreto` se llama en cada petición (así las pruebas pueden cambiarlo).
    """
    from fastapi import Header

    from gapwise.api.comun.errores import ErrorApiHttp

    def dependencia(x_gapwise_secreto: str | None = Header(default=None, alias=CABECERA)) -> None:
        if not secretos_coinciden(x_gapwise_secreto, obtener_secreto()):
            raise ErrorApiHttp("firma_invalida")

    return dependencia
