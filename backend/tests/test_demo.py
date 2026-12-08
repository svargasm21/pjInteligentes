import numpy as np

from gapwise.api.demo import procesar
from gapwise.servicios.nivel import EstimadorFijo
from gapwise.servicios.voz.transcribir import FRECUENCIA, TranscriptorWhisper

from test_transcribir import audio_mixto, transcriptor_falso

EST = EstimadorFijo([0, 0.1, 0.6, 0.3, 0, 0])
TEXTO_ES = "Ayer fui al parque con mis amigos y jugamos al fútbol toda la tarde. Después comimos juntos."


def test_texto_con_idioma_automatico():
    r = procesar(EST, None, texto=TEXTO_ES)
    assert r["idioma"] == "Español" and "Nivel más probable: B1" in r["nivel"] and r["palabras"] == []


def test_selector_por_nombre():
    r = procesar(EST, None, texto=TEXTO_ES, idioma="Alemán")
    assert any("parece estar en Español" in a for a in r["avisos"])


def test_audio_da_palabras_fluidez_y_nivel():
    r = procesar(EST, transcriptor_falso(), audio=audio_mixto(), modo_mixto=True, borrar_audio=False)
    assert r["transcripcion"].startswith("Hola") and "habla por idioma" in r["idioma"]
    assert r["palabras"][0][0] == "Hola," and any(fila[4] == "sí" for fila in r["palabras"])
    assert r["fluidez"]["Muletillas"] == 2 and r["nivel"]


def test_sin_entrada_y_sin_modelos():
    assert procesar(EST, None)["avisos"] == ["Escribe un texto o graba un audio."]
    assert "No hay modelo de voz" in procesar(EST, None, audio=np.zeros(FRECUENCIA, dtype=np.float32))["avisos"][0]
    assert "No hay clasificador" in procesar(None, None, texto=TEXTO_ES)["avisos"][0]


def test_idioma_no_entrenado_se_explica():
    est = EstimadorFijo([0, 0, 1, 0, 0, 0])
    est.idiomas = ["en"]
    r = procesar(est, None, texto=TEXTO_ES)
    assert r["nivel"] == "" and "no puede estimar" in r["avisos"][0]
