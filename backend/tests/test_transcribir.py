"""Pruebas del transcriptor con un modelo de Whisper falso (sin descargar nada ni usar GPU)."""

from dataclasses import dataclass

import numpy as np
import pytest

from gapwise.servicios.voz.transcribir import FRECUENCIA, TranscriptorWhisper, analizar_audio, restringir, resumen_idiomas


@dataclass
class W:
    start: float
    end: float
    word: str
    probability: float = 0.9


@dataclass
class S:
    start: float
    end: float
    text: str
    words: list


class WhisperFalso:
    """Imita WhisperModel: el idioma depende del volumen del tramo (para simular un audio mixto)."""

    def __init__(self):
        self.llamadas = []

    def detect_language(self, audio=None, vad_filter=False, **_):
        es_aleman = float(np.abs(audio).mean()) > 0.5
        if es_aleman:
            probs = [("de", 0.85), ("nl", 0.1), ("en", 0.05)]
        else:
            probs = [("gl", 0.30), ("es", 0.60), ("pt", 0.10)]  # gallego más probable que portugués
        return probs[0][0], probs[0][1], probs

    def transcribe(self, audio, language=None, **kwargs):
        self.llamadas.append({"language": language, "n": len(audio), **kwargs})
        dur = len(audio) / FRECUENCIA
        if language == "de":
            return [S(0.0, dur, " Äh, guten Tag.", [W(0.0, 0.3, " Äh,"), W(0.4, 0.8, " guten"), W(0.9, 1.2, " Tag.")])], None
        # En cualquier otro idioma, Whisper "oye" todo como si fuera ese idioma (solo lo que cabe en el audio).
        segs = [
            S(0.0, 1.0, " Hola, eh, buenos días.", [W(0.0, 0.3, " Hola,"), W(0.4, 0.5, " eh,"), W(0.6, 0.9, " buenos")]),
            S(2.0, 4.0, " Guten Tag.", [W(2.0, 2.5, " Guten"), W(3.2, 3.6, " Tag.")]),
        ]
        return [s for s in segs if s.start < dur], None


def audio_mixto():
    """1 s bajo (español) + 1 s silencio + 2 s alto (alemán)."""
    return np.concatenate([np.full(FRECUENCIA, 0.1), np.zeros(FRECUENCIA), np.full(2 * FRECUENCIA, 0.9)]).astype(np.float32)


def tramos_mixto(arr):
    """Lo que daría el VAD sobre audio_mixto(): dos tramos de habla separados por 1 s de silencio."""
    return [(0, FRECUENCIA), (2 * FRECUENCIA, 4 * FRECUENCIA)]


def transcriptor_falso():
    return TranscriptorWhisper(modelo_obj=WhisperFalso(), segmentador=tramos_mixto)


def test_restringir_renormaliza():
    r = restringir([("gl", 0.3), ("es", 0.6), ("pt", 0.1)])
    assert list(r) == ["es", "pt"] and r["es"] == pytest.approx(6 / 7)
    assert restringir([("ja", 1.0)]) == {}


def test_detecta_solo_entre_idiomas_soportados():
    t = TranscriptorWhisper(modelo_obj=WhisperFalso())
    idioma, p, probs = t.detectar_idioma(np.full(FRECUENCIA, 0.1, dtype=np.float32))
    assert idioma == "es" and "gl" not in probs  # el gallego queda fuera
    assert t.detectar_idioma(np.zeros(100, dtype=np.float32)) == (None, 0.0, {})  # audio demasiado corto


def test_transcribir_fija_el_idioma_y_da_palabras_con_tiempos():
    falso = WhisperFalso()
    t = TranscriptorWhisper(modelo_obj=falso).transcribir(np.full(2 * FRECUENCIA, 0.1, dtype=np.float32))
    assert t.idioma == "es" and falso.llamadas[0]["language"] == "es"
    assert falso.llamadas[0]["word_timestamps"] is True and falso.llamadas[0]["initial_prompt"] is None
    assert [p.texto for p in t.palabras][:2] == ["Hola,", "eh,"] and t.palabras[0].idioma == "es"
    assert t.duracion_audio == 2.0 and t.segmentos[0].idioma == "es"


def test_idioma_elegido_manda_si_la_deteccion_no_es_segura():
    # El falso da español con 0,6/0,7 = 0,86 tras restringir... usamos un umbral alto para simular duda.
    falso = WhisperFalso()
    t = TranscriptorWhisper(modelo_obj=falso).transcribir(
        np.full(FRECUENCIA, 0.1, dtype=np.float32), idioma="Alemán", umbral_desacuerdo=0.95
    )
    assert t.idioma == "de" and falso.llamadas[0]["language"] == "de" and t.prob_idioma is None


def test_idioma_elegido_equivocado_se_corrige_para_no_traducir():
    falso = WhisperFalso()
    t = TranscriptorWhisper(modelo_obj=falso).transcribir(np.full(FRECUENCIA, 0.9, dtype=np.float32), idioma="es")
    assert t.idioma == "de" and falso.llamadas[0]["language"] == "de"  # el audio es alemán con 85 % (> 0,8)
    forzado = TranscriptorWhisper(modelo_obj=WhisperFalso()).transcribir(
        np.full(FRECUENCIA, 0.9, dtype=np.float32), idioma="es", forzar_idioma=True
    )
    assert forzado.idioma == "es"


def test_prompt_de_muletillas_en_el_idioma():
    falso = WhisperFalso()
    TranscriptorWhisper(modelo_obj=falso).transcribir(np.full(FRECUENCIA, 0.1, dtype=np.float32), prompt_muletillas=True)
    assert falso.llamadas[0]["initial_prompt"].startswith("Eh...")


def test_modo_mixto_transcribe_cada_tramo_en_su_idioma():
    tr = transcriptor_falso()
    t = tr.transcribir(audio_mixto(), modo_mixto=True, duracion_min_tramo=0.5)
    assert [s.idioma for s in t.segmentos] == ["es", "de"]
    assert [c["language"] for c in tr.modelo.llamadas] == ["es", "de"]  # un grupo por idioma
    aleman = [p for p in t.palabras if p.idioma == "de"]
    assert aleman[0].texto == "Äh," and aleman[0].inicio == pytest.approx(2.0)  # tiempo desplazado al tramo
    assert t.segmentos[1].inicio == pytest.approx(2.0) and t.segmentos[1].fin == pytest.approx(4.0)
    assert "Guten" not in t.segmentos[0].texto  # el alemán no quedó dentro del tramo en español
    assert resumen_idiomas(t) == {"de": 2.0, "es": 1.0}


def test_modo_mixto_tramos_cortos_heredan_el_idioma_y_se_unen():
    tr = TranscriptorWhisper(modelo_obj=WhisperFalso(), segmentador=lambda arr: [(0, 8000), (12000, 16000)])
    t = tr.transcribir(np.full(FRECUENCIA, 0.1, dtype=np.float32), modo_mixto=True, duracion_min_tramo=1.5)
    # Ningún tramo llega a 1,5 s: heredan el idioma principal y se transcriben juntos en una sola llamada.
    assert len(tr.modelo.llamadas) == 1 and tr.modelo.llamadas[0]["language"] == "es"
    assert {s.idioma for s in t.segmentos} == {"es"}


def test_modo_mixto_sin_habla():
    tr = TranscriptorWhisper(modelo_obj=WhisperFalso(), segmentador=lambda arr: [])
    t = tr.transcribir(np.full(FRECUENCIA, 0.1, dtype=np.float32), modo_mixto=True)
    assert t.palabras == [] and t.texto == ""


def test_analizar_audio_mide_fluidez_con_muletillas_del_idioma():
    r = analizar_audio(transcriptor_falso(), audio_mixto(), modo_mixto=True, duracion_min_tramo=0.5)
    # "eh" (español) y "Äh" (alemán) son muletillas, cada una en su idioma.
    assert r["fluidez"].muletillas == 2
    # Única pausa larga: del fin del español (0,9 s) al inicio del alemán (2,0 s).
    assert r["fluidez"].pausas_largas == 1 and r["fluidez"].pausa_media_s == pytest.approx(1.1)
    assert r["nivel"] is None and r["idioma"] == "es"


def test_analizar_audio_avisa_si_el_idioma_elegido_no_coincide():
    r = analizar_audio(TranscriptorWhisper(modelo_obj=WhisperFalso()), np.full(FRECUENCIA, 0.9, dtype=np.float32), idioma="es")
    assert r["idioma"] == "de" and any("Whisper traduce" in a for a in r["avisos"])


def test_analizar_audio_borra_el_archivo(tmp_path):
    import wave

    ruta = tmp_path / "grabacion.wav"
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FRECUENCIA)
        w.writeframes((np.full(FRECUENCIA, 0.1) * 32767).astype(np.int16).tobytes())
    pytest.importorskip("av")
    from gapwise.servicios.voz.transcribir import cargar_audio

    arr = cargar_audio(ruta)
    assert arr.dtype == np.float32 and abs(len(arr) - FRECUENCIA) < 50 and abs(arr.mean() - 0.1) < 0.01
    analizar_audio(TranscriptorWhisper(modelo_obj=WhisperFalso()), ruta, borrar_audio=True)
    assert not ruta.exists()


def test_sin_librerias_cuda_cae_a_cpu(monkeypatch):
    """GPU visible pero sin cuBLAS: el error aparece al usar el modelo, no al crearlo."""
    fw = pytest.importorskip("faster_whisper")
    creados = []

    class ModeloFalso:
        def __init__(self, nombre, device, compute_type, **kw):
            self.device = device
            creados.append((device, compute_type))

        def detect_language(self, audio=None, **kw):
            if self.device == "cuda":
                raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
            return "es", 1.0, [("es", 1.0)]

    monkeypatch.setattr(fw, "WhisperModel", ModeloFalso)
    t = TranscriptorWhisper("small", device="cuda")
    with pytest.warns(UserWarning, match="uso CPU"):
        t.cargar()
    assert creados == [("cuda", "float16"), ("cpu", "int8")] and t.device == "cpu"
