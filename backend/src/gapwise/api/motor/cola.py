"""Cola de trabajos en memoria (voz y práctica): un hilo trabajador, FIFO con prioridad para la voz.

Reglas (docs/web/arquitectura.md D3):
- Un trabajo activo (en cola o procesando) por sesión: el segundo da `trabajo_en_curso` (409).
- Como máximo `cola_max` esperando: el siguiente da `motor_ocupado` (503).
- Si un trabajo esperó más de `espera_max_s`, termina en `error` con `motor_ocupado`.
- Cada trabajo tiene un plazo de proceso (`limite_s`); `Trabajo.comprobar_plazo()` lanza `TiempoAgotado`.
- Los resultados se guardan en RAM `retencion_s` segundos.
- La entrada (por ejemplo, los bytes del audio) vive solo en `Trabajo.entrada` y se pone en `None` en
  `finally`, termine como termine el trabajo (RF-04). Nada se escribe a disco.
- Los logs llevan solo el id del trabajo y el tipo de la excepción: nunca contenido.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from gapwise.api.comun import limites
from gapwise.api.comun.errores import ErrorApiHttp

log = logging.getLogger("gapwise.api.motor")

PRIORIDAD = {"voz": 0, "practica": 1}


class ErrorTrabajo(Exception):
    """Fallo esperado de un trabajo; `codigo` es uno de `comun.errores.ERRORES`."""

    def __init__(self, codigo: str) -> None:
        self.codigo = codigo
        super().__init__(codigo)


class TiempoAgotado(ErrorTrabajo):
    def __init__(self) -> None:
        super().__init__("tiempo_agotado")


@dataclass
class Trabajo:
    id: str
    tipo: str
    sesion: str
    limite_s: float
    creado: float
    reloj: Callable[[], float] = field(repr=False, default=time.monotonic)
    estado: str = "en_cola"
    entrada: Any = field(default=None, repr=False)
    progreso: str | None = None
    resultado: Any = None
    error: str | None = None
    inicio: float | None = None
    fin: float | None = None

    def comprobar_plazo(self) -> None:
        """Lanza `TiempoAgotado` si el trabajo ya pasó su plazo de proceso."""
        if self.inicio is not None and self.reloj() - self.inicio > self.limite_s:
            raise TiempoAgotado

    @property
    def segundos(self) -> float:
        return round((self.fin if self.fin is not None else self.reloj()) - self.creado, 2)


class ColaTrabajos:
    def __init__(
        self,
        *,
        cola_max: int = limites.COLA_MAX,
        espera_max_s: float = limites.ESPERA_MAX_S,
        retencion_s: float = limites.RETENCION_RESULTADO_S,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cola_max = cola_max
        self.espera_max_s = espera_max_s
        self.retencion_s = retencion_s
        self.reloj = reloj
        self._cond = threading.Condition()
        self._trabajos: dict[str, tuple[Trabajo, Callable[[Trabajo], Any]]] = {}
        self._hilo: threading.Thread | None = None
        self._parar = False
        self._activo: Trabajo | None = None

    # ------------------------------------------------------------ ciclo de vida
    def iniciar(self) -> None:
        if self._hilo is not None and self._hilo.is_alive():
            return
        self._parar = False
        self._hilo = threading.Thread(target=self._bucle, name="gapwise-cola", daemon=True)
        self._hilo.start()

    def detener(self, espera_s: float = 5.0) -> None:
        with self._cond:
            self._parar = True
            self._cond.notify_all()
        if self._hilo is not None:
            self._hilo.join(espera_s)

    # ------------------------------------------------------------------ estado
    @property
    def en_cola(self) -> int:
        with self._cond:
            return sum(1 for t, _ in self._trabajos.values() if t.estado == "en_cola")

    @property
    def procesando(self) -> str | None:
        with self._cond:
            return self._activo.tipo if self._activo is not None else None

    def _pendientes_ordenados(self) -> list[Trabajo]:
        pendientes = [t for t, _ in self._trabajos.values() if t.estado == "en_cola"]
        return sorted(pendientes, key=lambda t: (PRIORIDAD[t.tipo], t.creado))

    def posicion(self, trabajo: Trabajo) -> int:
        """Trabajos por delante (el que se está procesando cuenta como uno)."""
        with self._cond:
            if trabajo.estado != "en_cola":
                return 0
            delante = self._pendientes_ordenados().index(trabajo)
            return delante + (1 if self._activo is not None else 0)

    # ------------------------------------------------------------------ acceso
    def crear(self, tipo: str, sesion: str, entrada: Any, funcion: Callable[[Trabajo], Any], limite_s: float) -> Trabajo:
        with self._cond:
            self._purgar()
            if any(t.sesion == sesion and t.estado in ("en_cola", "procesando") for t, _ in self._trabajos.values()):
                raise ErrorApiHttp("trabajo_en_curso")
            if sum(1 for t, _ in self._trabajos.values() if t.estado == "en_cola") >= self.cola_max:
                raise ErrorApiHttp("motor_ocupado")
            trabajo = Trabajo(
                id=uuid.uuid4().hex + uuid.uuid4().hex[:16],  # 48 caracteres hex; el id es opaco
                tipo=tipo,
                sesion=sesion,
                limite_s=limite_s,
                creado=self.reloj(),
                reloj=self.reloj,
                entrada=entrada,
            )
            self._trabajos[trabajo.id] = (trabajo, funcion)
            self._cond.notify_all()
        self.iniciar()  # idempotente: el hilo arranca con el primer trabajo si nadie lo inició
        return trabajo

    def obtener(self, id_: str, sesion: str) -> Trabajo | None:
        """El trabajo, o None si no existe o pertenece a otra sesión (nunca se distingue)."""
        with self._cond:
            self._purgar()
            par = self._trabajos.get(id_)
            if par is None or par[0].sesion != sesion:
                return None
            return par[0]

    def _purgar(self) -> None:
        ahora = self.reloj()
        viejos = [
            i for i, (t, _) in self._trabajos.items() if t.fin is not None and ahora - t.fin > self.retencion_s
        ]
        for i in viejos:
            del self._trabajos[i]

    # ----------------------------------------------------------------- trabajador
    def _siguiente(self) -> tuple[Trabajo, Callable[[Trabajo], Any]] | None:
        with self._cond:
            while not self._parar:
                pendientes = self._pendientes_ordenados()
                if pendientes:
                    t = pendientes[0]
                    t.estado = "procesando"
                    t.inicio = self.reloj()
                    self._activo = t
                    return t, self._trabajos[t.id][1]
                self._cond.wait(timeout=1.0)
        return None

    def _bucle(self) -> None:
        while True:
            par = self._siguiente()
            if par is None:
                return
            trabajo, funcion = par
            try:
                if trabajo.inicio - trabajo.creado > self.espera_max_s:  # type: ignore[operator]
                    raise ErrorTrabajo("motor_ocupado")
                trabajo.resultado = funcion(trabajo)
                estado, trabajo.error = "listo", None
            except ErrorTrabajo as e:
                estado, trabajo.error = "error", e.codigo
            except Exception as e:  # noqa: BLE001 - nada debe tumbar al hilo; solo se registra el tipo
                log.error("Trabajo %s (%s) falló: %s", trabajo.id, trabajo.tipo, type(e).__name__)
                estado, trabajo.error = "error", "error_interno"
            finally:
                trabajo.entrada = None  # RF-04: los bytes del audio no sobreviven al trabajo
            with self._cond:
                trabajo.fin = self.reloj()
                trabajo.estado = estado
                trabajo.progreso = None
                self._activo = None
                self._cond.notify_all()
