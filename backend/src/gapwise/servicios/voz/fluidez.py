"""Medidas de fluidez a partir de una transcripción con tiempos por palabra.

- Tiempo de habla: del inicio de la primera palabra al final de la última.
- Pausa larga: hueco > umbral (0,5 s por defecto) entre dos palabras seguidas. No se
  cuentan los silencios antes de la primera palabra ni después de la última.
- Palabras por minuto: sin contar muletillas.
- Muletilla: la marca el motor o es un sonido de duda del idioma de esa palabra (ver
  `gapwise.dominio.idiomas.MULETILLAS`: um/uh en inglés, eh/ehm en español, äh/ähm en alemán, euh en
  francés, hum/ahn en portugués, ehm en italiano). Palabras ambiguas como "like" o "este" no
  se cuentan.
"""

from __future__ import annotations

from gapwise.dominio.contratos import MedidasFluidez, Palabra, Transcripcion
from gapwise.dominio.idiomas import MULETILLAS as MULETILLAS_POR_IDIOMA
from gapwise.dominio.idiomas import es_muletilla_texto, normalizar_palabra

# Compatibilidad con el código anterior, que solo manejaba inglés.
MULETILLAS = set(MULETILLAS_POR_IDIOMA["en"])

__all__ = ["MULETILLAS", "es_muletilla", "huecos", "medir_fluidez", "normalizar_palabra"]


def es_muletilla(p: Palabra, idioma: str | None = None) -> bool:
    return p.es_muletilla or es_muletilla_texto(p.texto, p.idioma or idioma)


def huecos(palabras: list[Palabra]) -> list[float]:
    return [max(0.0, b.inicio - a.fin) for a, b in zip(palabras, palabras[1:])]


def medir_fluidez(transcripcion: Transcripcion, umbral: float = 0.5) -> MedidasFluidez:
    palabras = sorted(
        (p for p in transcripcion.palabras if p.texto.strip()), key=lambda p: (p.inicio, p.fin)
    )
    if not palabras:
        return MedidasFluidez(
            tiempo_habla_s=0.0, palabras=0, muletillas=0, pausas_largas=0,
            pausas_largas_por_minuto=0.0, pausa_media_s=0.0, palabras_por_minuto=0.0, umbral_pausa_s=umbral,
        )
    tiempo = max(palabras[-1].fin - palabras[0].inicio, 0.0)
    n_muletillas = sum(es_muletilla(p, transcripcion.idioma) for p in palabras)
    n_palabras = len(palabras) - n_muletillas
    largas = [h for h in huecos(palabras) if h > umbral]
    minutos = tiempo / 60 if tiempo > 0 else 0.0
    return MedidasFluidez(
        tiempo_habla_s=round(tiempo, 2),
        palabras=n_palabras,
        muletillas=n_muletillas,
        pausas_largas=len(largas),
        pausas_largas_por_minuto=round(len(largas) / minutos, 2) if minutos else 0.0,
        pausa_media_s=round(sum(largas) / len(largas), 2) if largas else 0.0,
        palabras_por_minuto=round(n_palabras / minutos, 1) if minutos else 0.0,
        umbral_pausa_s=umbral,
    )
