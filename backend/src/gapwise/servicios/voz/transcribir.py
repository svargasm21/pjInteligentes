"""Transcripción con Whisper (faster-whisper) y detección del idioma hablado.

Flujo:
1. El audio se decodifica a 16 kHz mono (Whisper trabaja así).
2. Se detecta el idioma con el encoder de Whisper, pero **solo entre los idiomas que Gapwise soporta**
   (por defecto en, es, de, fr, pt, it). Whisper conoce ~99 idiomas y a veces confunde español con
   gallego o catalán, o portugués con español; restringir los candidatos evita esa clase de error.
3. Se transcribe con ese idioma fijo y con tiempos por palabra (para medir pausas y velocidad).
4. Modo mixto (opcional, para quien cambia de idioma al hablar): el audio se corta por silencios,
   se detecta el idioma de cada tramo y cada grupo de tramos se transcribe con su idioma.

Whisper se usa preentrenado, sin ajustar (la propuesta lo deja fuera del temario y pide medir su error,
no suponerlo). El audio no se guarda: con `borrar_audio=True` el archivo se borra al terminar.
"""

from __future__ import annotations

import os
import pathlib
import time
import warnings
from typing import Sequence

import numpy as np

from gapwise.dominio.contratos import Palabra, Segmento, Transcripcion
from gapwise.dominio.idiomas import IDIOMAS, NOMBRES, PROMPT_MULETILLAS, validar_idioma

FRECUENCIA = 16_000


def restringir(probabilidades: Sequence[tuple[str, float]], candidatos=IDIOMAS) -> dict[str, float]:
    """Se queda con los idiomas candidatos y renormaliza para que sumen 1."""
    sub = {l: float(p) for l, p in probabilidades if l in candidatos}
    total = sum(sub.values())
    if total <= 0:
        return {}
    return dict(sorted(((l, p / total) for l, p in sub.items()), key=lambda x: -x[1]))


def _decodificar(ruta) -> np.ndarray:
    """Decodifica cualquier formato de audio (wav, mp3, m4a, webm...) a 16 kHz mono con PyAV.

    Se hace aquí y no con `faster_whisper.decode_audio` porque esa función (faster-whisper 1.2.1) pasa
    a `av.open` un argumento que PyAV quitó en sus versiones nuevas, y falla al instalar todo desde cero.
    """
    import av

    partes = []
    with av.open(str(ruta), mode="r") as contenedor:
        flujo = contenedor.streams.audio[0]
        remuestreo = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=FRECUENCIA)
        for cuadro in contenedor.decode(flujo):
            partes += [f.to_ndarray() for f in remuestreo.resample(cuadro)]
        partes += [f.to_ndarray() for f in remuestreo.resample(None)]  # vacía lo que quedó en el búfer
    if not partes:
        return np.zeros(0, dtype=np.float32)
    return (np.concatenate(partes, axis=1).reshape(-1).astype(np.float32) / 32768.0)


def cargar_audio(audio) -> np.ndarray:
    """Ruta o arreglo -> arreglo float32 a 16 kHz mono."""
    if isinstance(audio, np.ndarray):
        return audio.astype(np.float32)
    return _decodificar(audio)


class TranscriptorWhisper:
    """Envuelve un modelo de faster-whisper. Carga perezosa en el primer uso.

    En la T4: `modelo="large-v3"`, `compute_type="float16"` (~3 GB de VRAM). En CPU: "small" o
    "base" con `compute_type="int8"`. En Kaggle con 2 T4 se puede usar `device_index=1` para dejar la
    primera GPU al clasificador.
    """

    def __init__(self, modelo: str = "large-v3", device: str | None = None, compute_type: str | None = None,
                 device_index: int = 0, modelo_obj=None, segmentador=None):
        self.nombre = modelo
        self.device = device
        self.compute_type = compute_type
        self.device_index = device_index
        self.modelo = modelo_obj
        self.segmentador = segmentador  # función audio -> [(inicio, fin)] en muestras; por defecto, VAD
        self.segundos_carga: float | None = None

    def segmentar_voz(self, arr: np.ndarray, silencio_min_ms: int = 500) -> list[tuple[int, int]]:
        """Tramos de habla separados por silencios de al menos `silencio_min_ms` (VAD Silero)."""
        if self.segmentador is not None:
            return list(self.segmentador(arr))
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        opciones = VadOptions(min_silence_duration_ms=silencio_min_ms, speech_pad_ms=150)
        return [(int(t["start"]), int(t["end"])) for t in get_speech_timestamps(arr, opciones)]

    def cargar(self):
        if self.modelo is not None:
            return self.modelo
        from faster_whisper import WhisperModel

        inicio = time.time()
        device = self.device
        if device is None:
            try:
                import ctranslate2

                device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
            except Exception:
                device = "cpu"
        compute = self.compute_type or ("float16" if device == "cuda" else "int8")
        try:
            self.modelo = WhisperModel(self.nombre, device=device, compute_type=compute, device_index=self.device_index)
            if device == "cuda":
                # Las librerías de CUDA (cuBLAS, cuDNN) se cargan recién al usarlas: se prueba con 1 s de
                # silencio para que el error salga aquí y no en la primera transcripción.
                self.modelo.detect_language(audio=np.zeros(FRECUENCIA, dtype=np.float32))
        except Exception as e:  # p. ej. una PC con GPU pero sin las librerías de CUDA instaladas
            if device != "cuda":
                raise
            warnings.warn(f"No pude usar Whisper en GPU ({e}); uso CPU con int8.")
            device, compute = "cpu", "int8"
            self.modelo = WhisperModel(self.nombre, device=device, compute_type=compute)
        self.device, self.compute_type = device, compute
        self.segundos_carga = round(time.time() - inicio, 1)
        return self.modelo

    # --------------------------------------------------------------- idioma
    def detectar_idioma(self, audio, candidatos=IDIOMAS) -> tuple[str | None, float, dict[str, float]]:
        """(idioma, probabilidad, {idioma: probabilidad}) restringido a `candidatos`."""
        modelo = self.cargar()
        arr = cargar_audio(audio)
        if len(arr) < FRECUENCIA // 4:  # menos de 0,25 s
            return None, 0.0, {}
        _, _, todas = modelo.detect_language(audio=arr, vad_filter=True)
        probs = restringir(todas, candidatos)
        if not probs:
            return None, 0.0, {}
        mejor = next(iter(probs))
        return mejor, probs[mejor], probs

    # ---------------------------------------------------------- transcribir
    def _segmentos(self, arr, idioma, *, prompt_muletillas, vad, beam_size, desplazamiento=0.0):
        modelo = self.cargar()
        segmentos, _info = modelo.transcribe(
            arr,
            language=idioma,
            task="transcribe",
            word_timestamps=True,
            vad_filter=vad,
            beam_size=beam_size,
            condition_on_previous_text=False,  # menos propenso a repetir y a inventar texto
            initial_prompt=PROMPT_MULETILLAS.get(idioma) if prompt_muletillas else None,
        )
        salida = []
        for s in segmentos:  # es un generador: aquí corre la transcripción
            palabras = [
                Palabra(
                    texto=w.word.strip(),
                    inicio=max(0.0, float(w.start) + desplazamiento),
                    fin=max(0.0, float(w.end) + desplazamiento, float(w.start) + desplazamiento),
                    probabilidad=float(w.probability) if w.probability is not None else None,
                    idioma=idioma,
                )
                for w in (s.words or [])
                if w.word.strip()
            ]
            salida.append({"texto": s.text.strip(), "inicio": float(s.start) + desplazamiento,
                           "fin": float(s.end) + desplazamiento, "palabras": palabras, "idioma": idioma})
        return salida

    def transcribir(
        self,
        audio,
        idioma: str | None = "auto",
        candidatos=IDIOMAS,
        modo_mixto: bool = False,
        prompt_muletillas: bool = False,
        vad: bool = True,
        beam_size: int = 5,
        umbral_cambio: float = 0.6,
        duracion_min_tramo: float = 1.5,
        forzar_idioma: bool = False,
        umbral_desacuerdo: float = 0.8,
    ) -> Transcripcion:
        """Transcribe `audio`. Si el usuario eligió un idioma y el audio está claramente en otro
        (probabilidad >= `umbral_desacuerdo`), se transcribe en el idioma detectado: con el idioma
        equivocado Whisper TRADUCE en lugar de transcribir (comprobado: audio en español con idioma
        inglés devuelve "Yesterday I went to the market..."), y el nivel se mediría sobre la traducción
        de Whisper y no sobre lo que dijo la persona. `forzar_idioma=True` desactiva esta protección.
        """
        arr = cargar_audio(audio)
        elegido = validar_idioma(idioma)
        detectado, prob, probs = self.detectar_idioma(arr, candidatos)
        principal = elegido or detectado or candidatos[0]
        if elegido and detectado and detectado != elegido and prob >= umbral_desacuerdo and not forzar_idioma:
            principal = detectado

        if modo_mixto:
            segs = self._transcribir_mixto(arr, principal, candidatos, prompt_muletillas, beam_size,
                                           umbral_cambio, duracion_min_tramo)
        else:
            segs = self._segmentos(arr, principal, prompt_muletillas=prompt_muletillas, vad=vad, beam_size=beam_size)
        palabras = [p for s in segs for p in s["palabras"]]
        return Transcripcion(
            texto=" ".join(s["texto"] for s in segs if s["texto"]).strip(),
            palabras=palabras,
            idioma=principal,
            prob_idioma=round(prob, 4) if detectado == principal else None,
            probabilidades_idioma={k: round(v, 4) for k, v in probs.items()},
            segmentos=[
                Segmento(texto=s["texto"], inicio=max(0.0, s["inicio"]), fin=max(0.0, s["fin"]),
                         idioma=s["idioma"], prob_idioma=s.get("prob_idioma"))
                for s in segs
            ],
            duracion_audio=round(len(arr) / FRECUENCIA, 2),
            motor=f"faster-whisper-{self.nombre}",
        )

    def _transcribir_mixto(self, arr, principal, candidatos, prompt_muletillas, beam_size, umbral, duracion_min):
        """Modo mixto: el idioma se decide por tramo de habla, no para toda la grabación.

        1. El audio se corta en tramos de habla separados por silencios (VAD).
        2. Se detecta el idioma de cada tramo de al menos `duracion_min` segundos; si la probabilidad no
           llega a `umbral`, o el tramo es muy corto para detectarlo bien, hereda el idioma anterior.
        3. Los tramos seguidos del mismo idioma se unen, y cada grupo se transcribe con su idioma.

        Una primera versión transcribía todo con un idioma y después revisaba cada segmento de Whisper;
        fallaba cuando Whisper juntaba varios idiomas en un solo segmento (pasó con español, alemán y
        francés seguidos: salió un solo tramo en francés y se perdieron los otros dos).
        """
        tramos = self.segmentar_voz(arr)
        if not tramos:
            return []
        info = []
        for a, b in tramos:
            idioma, p = None, None
            if (b - a) / FRECUENCIA >= duracion_min:
                idioma, p, _ = self.detectar_idioma(arr[a:b], candidatos)
                if idioma is None or p < umbral:
                    idioma = None
            info.append([a, b, idioma, p])
        actual = principal
        for tramo in info:
            if tramo[2] is None:
                tramo[2], tramo[3] = actual, None
            else:
                actual = tramo[2]

        grupos: list[dict] = []
        for a, b, idioma, p in info:
            if grupos and grupos[-1]["idioma"] == idioma:
                grupos[-1]["fin"] = b
                grupos[-1]["probs"].append(p)
            else:
                grupos.append({"inicio": a, "fin": b, "idioma": idioma, "probs": [p]})

        segs = []
        for g in grupos:
            nuevos = self._segmentos(arr[g["inicio"]:g["fin"]], g["idioma"], prompt_muletillas=prompt_muletillas,
                                     vad=True, beam_size=beam_size, desplazamiento=g["inicio"] / FRECUENCIA)
            conocidas = [x for x in g["probs"] if x is not None]
            for n in nuevos:
                n["prob_idioma"] = round(max(conocidas), 4) if conocidas else None
            segs.extend(nuevos)
        return segs


# ------------------------------------------------------------------ Análisis


def resumen_idiomas(t: Transcripcion) -> dict[str, float]:
    """Segundos de habla por idioma (útil en modo mixto)."""
    por_idioma: dict[str, float] = {}
    for s in t.segmentos:
        clave = s.idioma or t.idioma
        por_idioma[clave] = por_idioma.get(clave, 0.0) + max(0.0, s.fin - s.inicio)
    return {k: round(v, 2) for k, v in sorted(por_idioma.items(), key=lambda x: -x[1])}


def analizar_audio(
    transcriptor: TranscriptorWhisper,
    audio,
    idioma: str | None = "auto",
    estimador=None,
    borrar_audio: bool = False,
    umbral_pausa: float = 0.5,
    **kwargs,
) -> dict:
    """Audio -> transcripción, idioma, fluidez y (si hay estimador) nivel del texto transcrito."""
    from gapwise.servicios.voz.fluidez import medir_fluidez

    inicio = time.time()
    try:
        t = transcriptor.transcribir(audio, idioma=idioma, **kwargs)
    finally:
        if borrar_audio and not isinstance(audio, np.ndarray) and os.path.exists(str(audio)):
            pathlib.Path(audio).unlink()

    avisos = []
    elegido = validar_idioma(idioma)
    if t.probabilidades_idioma:
        detectado = next(iter(t.probabilidades_idioma))
        p = t.probabilidades_idioma[detectado]
        if elegido and t.idioma != elegido:
            avisos.append(
                f"Elegiste {NOMBRES[elegido]}, pero el audio está en {NOMBRES.get(t.idioma, t.idioma)} "
                f"({100 * p:.0f} %): se transcribió en {NOMBRES.get(t.idioma, t.idioma)}, porque con el idioma "
                f"equivocado Whisper traduce en lugar de transcribir."
            )
        elif elegido and detectado != elegido and p >= 0.5:
            avisos.append(
                f"Elegiste {NOMBRES[elegido]}, pero el audio suena a {NOMBRES.get(detectado, detectado)} "
                f"({100 * p:.0f} %). Se transcribió como {NOMBRES[elegido]}; revisa la transcripción."
            )
        elif not elegido and p < 0.6:
            avisos.append(f"El idioma no está claro (lo más probable: {NOMBRES.get(detectado, detectado)}, {100 * p:.0f} %).")
    if not t.palabras:
        avisos.append("No se detectó habla en el audio.")

    resultado = {
        "transcripcion": t,
        "idioma": t.idioma,
        "idiomas_por_tiempo": resumen_idiomas(t),
        "fluidez": medir_fluidez(t, umbral=umbral_pausa),
        "nivel": None,
        "avisos": avisos,
    }
    if estimador is not None and t.texto:
        from gapwise.servicios.nivel.clasificar import clasificar_multilingue

        resultado["nivel"] = clasificar_multilingue(estimador, t.texto, idioma=t.idioma)
        resultado["avisos"] += resultado["nivel"]["avisos"]
    resultado["segundos"] = round(time.time() - inicio, 2)
    return resultado
