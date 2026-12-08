"""Modelos falsos para `GAPWISE_MOTOR_FALSO=1` y las pruebas: sin GPU, sin descargas."""

from __future__ import annotations

import numpy as np

from gapwise.dominio.contratos import Palabra, Segmento, Transcripcion
from gapwise.servicios.nivel.estimador import EstimadorFijo

IDIOMAS_FALSOS = ["de", "en", "es", "fr", "it", "pt"]


def estimador_falso(idiomas: list[str] | None = None) -> EstimadorFijo:
    est = EstimadorFijo([0.02, 0.08, 0.60, 0.20, 0.08, 0.02], nombre="estimador-falso")
    est.idiomas = list(idiomas) if idiomas is not None else list(IDIOMAS_FALSOS)  # type: ignore[attr-defined]
    return est


class TranscriptorFalso:
    """Devuelve una transcripción fija de `duracion` s; guarda los argumentos con que se llamó."""

    def __init__(self, texto: str = "I went to the market and I bought some fresh vegetables yesterday",
                 idioma: str = "en", duracion: float = 5.0, demora_s: float = 0.0):
        self.nombre = "transcriptor-falso"
        self.texto, self.idioma, self.duracion, self.demora_s = texto, idioma, duracion, demora_s
        self.llamadas: list[dict] = []

    def cargar(self):
        return self

    def transcribir(self, audio, idioma="auto", **kwargs) -> Transcripcion:
        import time

        assert isinstance(audio, np.ndarray), "el motor debe pasar el audio como arreglo en memoria"
        self.llamadas.append({"idioma": idioma, **kwargs})
        if self.demora_s:
            time.sleep(self.demora_s)
        palabras = self.texto.split()
        paso = self.duracion / max(len(palabras), 1)
        ps = [Palabra(texto=w, inicio=i * paso, fin=i * paso + paso * 0.8, idioma=self.idioma)
              for i, w in enumerate(palabras)]
        return Transcripcion(
            texto=self.texto, palabras=ps, idioma=self.idioma, prob_idioma=0.99,
            probabilidades_idioma={self.idioma: 0.99},
            segmentos=[Segmento(texto=self.texto, inicio=0.0, fin=self.duracion, idioma=self.idioma)],
            duracion_audio=self.duracion, motor="transcriptor-falso",
        )
