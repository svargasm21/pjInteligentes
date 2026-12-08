"""Audio en memoria: bytes -> arreglo float32 mono a 16 kHz. Nunca toca el disco (RF-04).

Con PyAV (`av`) se decodifica cualquier formato desde `io.BytesIO`. Sin PyAV (por ejemplo, Python
3.15 local, donde no hay paquete) solo se acepta WAV PCM de 16 bits, con la biblioteca estándar.
"""

from __future__ import annotations

import io
import wave

import numpy as np

from gapwise.api.comun import limites
from gapwise.api.motor.cola import ErrorTrabajo

FRECUENCIA = 16_000


def _remuestrear(arr: np.ndarray, origen: int) -> np.ndarray:
    if origen == FRECUENCIA or arr.size == 0:
        return arr
    n = int(round(arr.size * FRECUENCIA / origen))
    return np.interp(np.linspace(0, arr.size - 1, n), np.arange(arr.size), arr).astype(np.float32)


def _decodificar_wav(datos: bytes) -> np.ndarray:
    try:
        with wave.open(io.BytesIO(datos), "rb") as w:
            if w.getsampwidth() != 2:
                raise ErrorTrabajo("audio_ilegible")
            canales, frecuencia = w.getnchannels(), w.getframerate()
            crudo = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        raise ErrorTrabajo("audio_ilegible") from None
    arr = np.frombuffer(crudo, dtype="<i2").astype(np.float32) / 32768.0
    if canales > 1:
        arr = arr[: arr.size - arr.size % canales].reshape(-1, canales).mean(axis=1)
    return _remuestrear(arr, frecuencia)


def _decodificar_av(datos: bytes) -> np.ndarray:
    import av

    partes = []
    try:
        with av.open(io.BytesIO(datos), mode="r") as contenedor:
            flujo = contenedor.streams.audio[0]
            remuestreo = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=FRECUENCIA)
            for cuadro in contenedor.decode(flujo):
                partes += [f.to_ndarray() for f in remuestreo.resample(cuadro)]
            partes += [f.to_ndarray() for f in remuestreo.resample(None)]
    except Exception:  # noqa: BLE001 - PyAV lanza muchos tipos; para la persona todo es "ilegible"
        raise ErrorTrabajo("audio_ilegible") from None
    if not partes:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(partes, axis=1).reshape(-1).astype(np.float32) / 32768.0


def decodificar(datos: bytes) -> np.ndarray:
    """Decodifica y valida la duración (0,5–150 s). Lanza `ErrorTrabajo` con el código del contrato."""
    try:
        import av  # noqa: F401
    except ImportError:
        arr = _decodificar_wav(datos)
    else:
        arr = _decodificar_av(datos)
    segundos = arr.size / FRECUENCIA
    if segundos < limites.AUDIO_MIN_S:
        raise ErrorTrabajo("audio_corto")
    if segundos > limites.AUDIO_MAX_S:
        raise ErrorTrabajo("audio_largo")
    return arr
