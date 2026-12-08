"""Carga de los modelos del motor y estado de cada uno (degradación honesta).

`cargar_servicios(config)` carga todo una vez (en el `lifespan` o en `@modal.enter`). Si un modelo no se
puede cargar, el motor arranca igual: esa función queda en `false` en `GET /motor/salud` y su ruta
responde `503 modelo_no_disponible` (nunca un 500). Los imports pesados (torch, transformers,
faster-whisper) están dentro de las funciones.
"""

from __future__ import annotations

import importlib.util
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from gapwise.dominio.idiomas import IDIOMAS
from gapwise.api.esquemas import EstadoModelo, EstadoMotor
from gapwise.api.motor import audio as modulo_audio
from gapwise.api.motor.cola import ColaTrabajos
from gapwise.api.motor.config import ConfigMotor

log = logging.getLogger("gapwise.api.motor")

ETIQUETA_XLMR = "xlm-r"
ETIQUETA_ROBERTA = "roberta (solo inglés)"
ETIQUETA_FALSO = "falso"


@dataclass
class Servicios:
    """Todo lo que usan las rutas del motor. Las pruebas lo arman a mano con modelos falsos."""

    clasificador: Any | None = None
    etiqueta_clasificador: str = ETIQUETA_FALSO
    idiomas_clasificador: list[str] = field(default_factory=list)
    detalle_clasificador: str | None = None
    transcriptor: Any | None = None
    nombre_voz: str | None = None
    detalle_voz: str | None = None
    llm: Any | None = None  # un LLM (Qwen o falso); el Generador lo usa
    practica_ejemplos: bool = False  # True: práctica de `ejemplos.py` (solo desarrollo)
    nombre_practica: str | None = None
    detalle_practica: str | None = None
    calificacion: bool = True
    detalle_calificacion: str | None = None
    cola: ColaTrabajos = field(default_factory=ColaTrabajos)
    decodificar: Callable[[bytes], Any] = modulo_audio.decodificar
    opciones_generador: dict = field(default_factory=dict)  # kwargs extra de `Generador` (pruebas)
    cerrojo_clasificador: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def hay_clasificador(self) -> bool:
        return self.clasificador is not None

    @property
    def hay_voz(self) -> bool:
        return self.transcriptor is not None

    @property
    def hay_practica(self) -> bool:
        return self.practica_ejemplos or self.llm is not None

    def estado(self, version: str) -> EstadoMotor:
        return EstadoMotor(
            clasificador=EstadoModelo(
                cargado=self.hay_clasificador,
                nombre=self.etiqueta_clasificador if self.hay_clasificador else None,
                detalle=self.detalle_clasificador,
            ),
            idiomas_clasificador=list(self.idiomas_clasificador) if self.hay_clasificador else [],  # type: ignore[arg-type]
            voz=EstadoModelo(cargado=self.hay_voz, nombre=self.nombre_voz, detalle=self.detalle_voz),
            practica=EstadoModelo(cargado=self.hay_practica, nombre=self.nombre_practica, detalle=self.detalle_practica),
            calificacion=EstadoModelo(
                cargado=self.calificacion, nombre="errant" if self.calificacion else None, detalle=self.detalle_calificacion
            ),
            en_cola=self.cola.en_cola,
            procesando=self.cola.procesando,  # type: ignore[arg-type]
            version=version,
        )


# ---------------------------------------------------------------- piezas


def _motivo(e: Exception) -> str:
    """Solo el tipo y la primera línea del mensaje (nunca rutas completas ni contenido)."""
    primera = (str(e).splitlines() or [""])[0][:120]
    return f"{type(e).__name__}: {primera}" if primera else type(e).__name__


def _cargar_clasificador(config: ConfigMotor) -> tuple[Any | None, str, list[str], str | None]:
    """(estimador, etiqueta, idiomas, detalle). Principal XLM-R; RoBERTa de respaldo solo si falta."""
    motivos = []
    for ruta, etiqueta in ((config.modelo_nivel, ETIQUETA_XLMR), (config.modelo_nivel_respaldo, ETIQUETA_ROBERTA)):
        carpeta = Path(ruta)
        if not carpeta.is_dir():
            motivos.append(f"{etiqueta}: no existe la carpeta del modelo")
            continue
        try:
            from gapwise.servicios.nivel.transformer import EstimadorTransformer

            inicio = time.time()
            est = EstimadorTransformer.cargar(carpeta)
        except Exception as e:  # noqa: BLE001
            motivos.append(f"{etiqueta}: {_motivo(e)}")
            log.warning("No se pudo cargar el clasificador %s (%s).", etiqueta, type(e).__name__)
            continue
        # Un modelo sin `idiomas` declarados: el multilingüe se asume completo; RoBERTa, solo inglés (RF-09).
        if etiqueta == ETIQUETA_ROBERTA:
            est.idiomas = list(est.idiomas or ["en"])
        else:
            est.idiomas = list(est.idiomas or IDIOMAS)
        log.info("Clasificador %s cargado en %.1f s (idiomas: %s).", etiqueta, time.time() - inicio, ",".join(est.idiomas))
        return est, etiqueta, list(est.idiomas), None
    return None, ETIQUETA_FALSO, [], "; ".join(motivos)


def _cargar_voz(config: ConfigMotor) -> tuple[Any | None, str | None, str | None]:
    if importlib.util.find_spec("faster_whisper") is None:
        return None, None, "faster-whisper no está instalado en este entorno."
    from gapwise.servicios.voz.transcribir import TranscriptorWhisper

    dispositivo = None if config.whisper_dispositivo == "auto" else config.whisper_dispositivo
    t = TranscriptorWhisper(modelo=config.whisper_modelo, device=dispositivo)
    nombre = f"faster-whisper {config.whisper_modelo}"
    if config.whisper_precargar:
        try:
            t.cargar()
        except Exception as e:  # noqa: BLE001
            log.warning("No se pudo cargar Whisper (%s).", type(e).__name__)
            return None, nombre, f"No se pudo cargar Whisper: {_motivo(e)}"
        nombre += f" ({t.device})"
    return t, nombre, None


def _cargar_llm(config: ConfigMotor) -> tuple[Any | None, bool, str | None, str | None]:
    """(llm, ejemplos, nombre, detalle)."""
    if config.llm == "ejemplos":
        from gapwise.api.motor.ejemplos import NOMBRE

        return None, True, NOMBRE, "Ejercicios de ejemplo escritos a mano (solo desarrollo); no es el LLM."
    if config.llm == "ninguno":
        return None, False, None, "El generador de ejercicios está desactivado (GAPWISE_LLM=ninguno)."
    try:
        import torch

        if not torch.cuda.is_available():
            return None, False, config.llm_modelo, "Qwen necesita GPU (CUDA) y no hay ninguna en este equipo."
        from gapwise.infraestructura.llm import QwenLocal

        llm = QwenLocal(config.llm_modelo)
        llm.cargar()
        return llm, False, config.llm_modelo, None
    except Exception as e:  # noqa: BLE001
        log.warning("No se pudo cargar el LLM (%s).", type(e).__name__)
        return None, False, config.llm_modelo, f"No se pudo cargar el modelo de lenguaje: {_motivo(e)}"


def _cargar_calificacion() -> tuple[bool, str | None]:
    try:
        from gapwise.infraestructura.nlp import anotador_errant

        anotador_errant()
        return True, None
    except Exception as e:  # noqa: BLE001
        log.warning("No se pudo cargar spaCy/ERRANT (%s).", type(e).__name__)
        return False, f"No se pudo cargar spaCy/ERRANT: {_motivo(e)}"


def servicios_falsos() -> Servicios:
    """`GAPWISE_MOTOR_FALSO=1`: estimador fijo, transcriptor falso y práctica de ejemplos."""
    from gapwise.api.motor.ejemplos import NOMBRE
    from gapwise.api.motor.falsos import IDIOMAS_FALSOS, TranscriptorFalso, estimador_falso

    return Servicios(
        clasificador=estimador_falso(),
        etiqueta_clasificador=ETIQUETA_FALSO,
        idiomas_clasificador=list(IDIOMAS_FALSOS),
        transcriptor=TranscriptorFalso(),
        nombre_voz="transcriptor-falso",
        practica_ejemplos=True,
        nombre_practica=NOMBRE,
        calificacion=_cargar_calificacion()[0],
    )


def cargar_servicios(config: ConfigMotor | None = None) -> Servicios:
    """Carga los modelos reales según `config` (o el entorno). No falla si un modelo no está."""
    config = config or ConfigMotor.desde_entorno()
    if config.falso:
        return servicios_falsos()
    inicio = time.time()
    clasificador, etiqueta, idiomas, det_clasificador = _cargar_clasificador(config)
    transcriptor, nombre_voz, det_voz = _cargar_voz(config)
    llm, ejemplos, nombre_practica, det_practica = _cargar_llm(config)
    calificacion, det_calificacion = _cargar_calificacion()
    servicios = Servicios(
        clasificador=clasificador,
        etiqueta_clasificador=etiqueta,
        idiomas_clasificador=idiomas,
        detalle_clasificador=det_clasificador,
        transcriptor=transcriptor,
        nombre_voz=nombre_voz,
        detalle_voz=det_voz,
        llm=llm,
        practica_ejemplos=ejemplos,
        nombre_practica=nombre_practica,
        detalle_practica=det_practica,
        calificacion=calificacion,
        detalle_calificacion=det_calificacion,
    )
    log.info("Motor listo en %.1f s.", time.time() - inicio)
    return servicios
