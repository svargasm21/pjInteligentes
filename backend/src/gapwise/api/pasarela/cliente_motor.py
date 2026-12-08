"""Cliente httpx hacia el motor (Modal) y estado deducido sin despertar la GPU (arquitectura D6).

- Cada petición lleva `X-Gapwise-Secreto`. No se siguen redirecciones: a los 150 s Modal responde
  `303 See Other` hacia la misma ruta (V-05); eso no es un corte, es "sigue en curso", y se trata como
  `tiempo_agotado` (o como "sigue despertando" en el despertar).
- `GET /api/salud` NO consulta al motor salvo que haya habido actividad de una persona en los últimos
  `reposo_s` segundos (así una pestaña abierta no mantiene la GPU encendida). La consulta se cachea 15 s.
- Los logs solo llevan el tipo de excepción y la ruta, nunca cuerpos, cabeceras ni el secreto.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from gapwise.api.comun import limites
from gapwise.api.comun.errores import ErrorApiHttp
from gapwise.api.comun.secreto import cabeceras_motor
from gapwise.api.esquemas import EstadoMotor, EstadoServicio, Funciones
from gapwise.api.pasarela.config import Config

log = logging.getLogger("gapwise.api.pasarela")
M = TypeVar("M", bound=BaseModel)

MENSAJE_NO_DISPONIBLE = "Motor de IA no disponible ahora."
MENSAJE_ENCENDIENDO = "Motor de IA encendiendo: tarda 1–2 minutos."
MENSAJE_LISTO = "Motor de IA listo."
MENSAJE_REPOSO = "Motor de IA apagado (en reposo). Pulsa «Encender» o envía un análisis: tarda 1–2 minutos."

# Códigos del motor que se reenvían tal cual (con el mensaje en español de la pasarela).
_REENVIABLES = frozenset(
    {
        "trabajo_no_encontrado",
        "trabajo_en_curso",
        "audio_grande",
        "cuerpo_grande",
        "audio_formato",
        "entrada_invalida",
        "modelo_no_disponible",
        "motor_ocupado",
        "tiempo_agotado",
    }
)

RETRY_AFTER_ENCENDIENDO = {"Retry-After": "30"}


class ClienteMotor:
    def __init__(
        self,
        config: Config,
        transporte: httpx.AsyncBaseTransport | None = None,
        reloj: Callable[[], float] = time.monotonic,
        espera_reintento_s: float = limites.DESPERTAR_ESPERA_REINTENTO_S,
    ) -> None:
        self._config = config
        self._transporte = transporte
        self.reloj = reloj
        self._espera_reintento_s = espera_reintento_s
        self._http: httpx.AsyncClient | None = None
        # Estado deducido (D6)
        self.ultima_accion: float | None = None
        self.ultimo_ok: float | None = None
        self.ultimo_fallo: float | None = None
        self.despertando_desde: float | None = None
        self._tarea: asyncio.Task | None = None
        self._sonda: tuple[float, EstadoMotor | None] | None = None

    # ------------------------------------------------------------------ httpx
    @property
    def hay_url(self) -> bool:
        return bool(self._config.motor_url)

    def _cliente(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient(
                base_url=self._config.motor_url or "http://motor.invalido",
                headers=cabeceras_motor(self._config.secreto),
                follow_redirects=False,
                transport=self._transporte,
            )
        return self._http

    async def cerrar(self) -> None:
        if self._tarea is not None and not self._tarea.done():
            self._tarea.cancel()
            try:
                await self._tarea
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - se está apagando
                pass
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    # ----------------------------------------------------------------- estado
    def marcar_accion(self) -> None:
        self.ultima_accion = self.reloj()

    def en_reposo(self) -> bool:
        return self.ultima_accion is None or self.reloj() - self.ultima_accion >= self._config.reposo_s

    @property
    def despertando(self) -> bool:
        return self.despertando_desde is not None

    def _fallo_reciente(self) -> bool:
        return self.ultimo_fallo is not None and self.reloj() - self.ultimo_fallo < limites.ENFRIAMIENTO_FALLO_S

    def _marcar_fallo(self) -> None:
        self.ultimo_fallo = self.reloj()
        self._sonda = None

    # --------------------------------------------------------------- despertar
    def iniciar_despertar(self) -> None:
        """Lanza (una sola vez) el despertar en segundo plano. Requiere un bucle de asyncio en marcha."""
        if self.despertando or not self.hay_url:
            return
        self.despertando_desde = self.reloj()
        self.ultimo_fallo = None
        self._tarea = asyncio.get_running_loop().create_task(self._despertar())

    async def _despertar(self) -> None:
        limite = self.despertando_desde + limites.DESPERTAR_MAX_S  # type: ignore[operator]
        exito = False
        try:
            while True:
                restante = limite - self.reloj()
                if restante <= 0:
                    break
                try:
                    estado = await self._sondear_una_vez(min(limites.DESPERTAR_INTENTO_S, restante), despertando=True)
                except _SecretoRechazado:
                    break  # error de configuración: reintentar no sirve
                if estado is not None:
                    self._sonda = (self.reloj(), estado)
                    exito = True
                    break
                await asyncio.sleep(self._espera_reintento_s)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            log.warning("Despertar del motor interrumpido (%s).", type(exc).__name__)
        finally:
            self.despertando_desde = None
            if exito:
                self.ultimo_ok = self.ultima_accion = self.reloj()
                self.ultimo_fallo = None
            else:
                self._marcar_fallo()

    async def _sondear_una_vez(self, timeout_s: float, *, despertando: bool = False) -> EstadoMotor | None:
        """`GET /motor/salud`. None si no responde bien (incluido el 303 de Modal = "sigue en curso")."""
        timeout = httpx.Timeout(timeout_s, connect=limites.TIMEOUT_CONEXION_MOTOR_S)
        try:
            async with asyncio.timeout(timeout_s):
                r = await self._cliente().get("/motor/salud", timeout=timeout)
        except (httpx.HTTPError, TimeoutError, OSError) as exc:
            log.info("Sondeo del motor sin respuesta (%s).", type(exc).__name__)
            return None
        if r.status_code == 401:
            log.error("El motor rechazó el secreto compartido: revisa GAPWISE_MOTOR_SECRETO en Render y en Modal.")
            if despertando:
                raise _SecretoRechazado
            return None
        if r.status_code != 200:
            return None
        try:
            estado = EstadoMotor.model_validate(r.json())
        except (ValueError, ValidationError):
            log.warning("El motor devolvió un estado de salud ilegible.")
            return None
        self.ultimo_ok = self.reloj()
        return estado

    async def _sonda_con_cache(self) -> EstadoMotor | None:
        ahora = self.reloj()
        if self._sonda is not None and ahora - self._sonda[0] < limites.CACHE_SALUD_S:
            return self._sonda[1]
        estado = await self._sondear_una_vez(limites.TIMEOUT_SALUD_MOTOR_S)
        self._sonda = (self.reloj(), estado)
        return estado

    # ------------------------------------------------------- estado para la UI
    def _servicio(self, motor: str, mensaje: str, puede: bool, **extra: Any) -> EstadoServicio:
        return EstadoServicio(
            motor=motor,  # type: ignore[arg-type]
            mensaje=mensaje,
            puede_encender=puede,
            funciones=extra.pop("funciones", Funciones(texto=False, voz=False, practica=False, calificar=False)),
            idiomas_nivel=extra.pop("idiomas_nivel", []),
            comprobado=datetime.now(timezone.utc),
            **extra,
        )

    async def estado_servicio(self) -> EstadoServicio:
        """Tabla de D6. Solo contacta al motor si hubo actividad reciente de una persona."""
        if not self.hay_url:
            return self._servicio("apagado", MENSAJE_NO_DISPONIBLE, False)
        if self.despertando:
            return self._servicio(
                "encendiendo", MENSAJE_ENCENDIENDO, False, encendiendo_desde_s=round(self.reloj() - self.despertando_desde, 1)  # type: ignore[operator]
            )
        if self._fallo_reciente():
            return self._servicio("apagado", MENSAJE_NO_DISPONIBLE, False)
        if not self.en_reposo():
            estado = await self._sonda_con_cache()
            if estado is not None:
                return self._servicio(
                    "listo",
                    MENSAJE_LISTO,
                    False,
                    funciones=Funciones(
                        texto=estado.clasificador.cargado,
                        voz=estado.voz.cargado,
                        practica=estado.practica.cargado,
                        calificar=estado.calificacion.cargado,
                    ),
                    idiomas_nivel=list(estado.idiomas_clasificador),
                )
        return self._servicio("apagado", MENSAJE_REPOSO, True)

    async def encender(self) -> tuple[EstadoServicio, bool]:
        """Devuelve (estado, ya_listo). Lanza `motor_apagado` si no hay URL o falló hace poco."""
        if not self.hay_url:
            raise ErrorApiHttp("motor_apagado")
        estado = await self.estado_servicio()
        if estado.motor == "listo":
            self.marcar_accion()
            return estado, True
        if estado.motor == "apagado":
            if not estado.puede_encender:
                raise ErrorApiHttp("motor_apagado")
            self.iniciar_despertar()
            estado = await self.estado_servicio()
        return estado, False

    # ------------------------------------------------------------- compuertas
    def preparar_analisis(self) -> None:
        """Antes de reenviar un análisis: si el motor está en reposo, lo despierta y responde 503."""
        if not self.hay_url:
            raise ErrorApiHttp("motor_apagado")
        if self.despertando:
            raise ErrorApiHttp("motor_encendiendo", cabeceras=RETRY_AFTER_ENCENDIENDO)
        if self._fallo_reciente():
            raise ErrorApiHttp("motor_apagado")
        if self.en_reposo():
            self.iniciar_despertar()
            raise ErrorApiHttp("motor_encendiendo", cabeceras=RETRY_AFTER_ENCENDIENDO)
        self.marcar_accion()

    def preparar_consulta_trabajo(self) -> None:
        """Consultar un trabajo no despierta la GPU: si el motor está en reposo, el trabajo se perdió."""
        if not self.hay_url:
            raise ErrorApiHttp("motor_apagado")
        if self.despertando:
            raise ErrorApiHttp("motor_encendiendo", cabeceras=RETRY_AFTER_ENCENDIENDO)
        if self.en_reposo():
            raise ErrorApiHttp("trabajo_no_encontrado")
        self.marcar_accion()

    # ---------------------------------------------------------------- reenvío
    async def enviar(
        self,
        metodo: str,
        ruta: str,
        *,
        timeout_s: float,
        json: Any = None,
        content: bytes | None = None,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        """Reenvía al motor y devuelve el JSON. Traduce cualquier fallo a `ErrorApiHttp`."""
        timeout = httpx.Timeout(timeout_s, connect=limites.TIMEOUT_CONEXION_MOTOR_S)
        try:
            async with asyncio.timeout(timeout_s):
                r = await self._cliente().request(
                    metodo, ruta, json=json, content=content, headers=headers, params=params, timeout=timeout
                )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            log.warning("No se pudo conectar con el motor (%s).", type(exc).__name__)
            self._marcar_fallo()
            raise ErrorApiHttp("motor_apagado") from None
        except (httpx.TimeoutException, TimeoutError):
            raise ErrorApiHttp("tiempo_agotado") from None
        except httpx.HTTPError as exc:
            log.warning("Fallo de red con el motor (%s).", type(exc).__name__)
            raise ErrorApiHttp("error_motor") from None
        return self._interpretar(r)

    def _interpretar(self, r: httpx.Response) -> Any:
        if r.is_success:
            try:
                datos = r.json()
            except ValueError:
                log.warning("El motor devolvió una respuesta que no es JSON (HTTP %s).", r.status_code)
                raise ErrorApiHttp("error_motor") from None
            self.ultimo_ok = self.reloj()
            return datos
        if r.is_redirect:  # 303 de Modal a los 150 s: sigue en curso, pero la pasarela no espera más
            raise ErrorApiHttp("tiempo_agotado")
        codigo = None
        try:
            cuerpo = r.json()
            codigo = cuerpo.get("codigo") if isinstance(cuerpo, dict) else None
        except ValueError:
            pass
        if r.status_code == 401:
            log.error("El motor rechazó el secreto compartido (revisa GAPWISE_MOTOR_SECRETO).")
        elif codigo in _REENVIABLES:
            raise ErrorApiHttp(codigo)
        else:
            log.warning("El motor respondió HTTP %s.", r.status_code)
        raise ErrorApiHttp("error_motor")


class _SecretoRechazado(Exception):
    pass


def validar_respuesta(modelo: type[M], datos: Any) -> M:
    """Valida lo que devolvió el motor; si no cumple el contrato, `error_motor` (sin registrar el contenido)."""
    try:
        return modelo.model_validate(datos)
    except ValidationError:
        log.warning("El motor devolvió datos que no cumplen %s.", modelo.__name__)
        raise ErrorApiHttp("error_motor") from None
