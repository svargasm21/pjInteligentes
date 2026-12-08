"""Carga perezosa y compartida de spaCy y ERRANT (se cargan una sola vez)."""

from __future__ import annotations

from functools import lru_cache

MODELO_SPACY = "en_core_web_sm"


@lru_cache(maxsize=1)
def spacy_en():
    import importlib

    import spacy

    try:
        return spacy.load(MODELO_SPACY)
    except OSError:
        # Recién instalado en este mismo kernel (Kaggle/Colab) o sin instalar: se descarga
        # y se refrescan las cachés de importación para no tener que reiniciar el kernel.
        import subprocess
        import sys

        subprocess.run([sys.executable, "-m", "spacy", "download", MODELO_SPACY, "-q"], check=True)
        importlib.invalidate_caches()
        return spacy.load(MODELO_SPACY)


@lru_cache(maxsize=1)
def anotador_errant():
    import errant

    return errant.load("en", nlp=spacy_en())


def oraciones(texto: str) -> list[tuple[int, int]]:
    """Rangos de caracteres [inicio, fin) de cada oración.

    Primero corta por saltos de línea (saludos, títulos y párrafos de las cartas) y
    después segmenta cada línea con spaCy.
    """
    import re

    lineas = [(m.start(), m.end()) for m in re.finditer(r"[^\n]+", texto) if m.group().strip()]
    rangos: list[tuple[int, int]] = []
    nlp = spacy_en()
    for (ini, _fin), doc in zip(lineas, nlp.pipe(texto[a:b] for a, b in lineas)):
        for s in doc.sents:
            if s.text.strip():
                rangos.append((ini + s.start_char, ini + s.end_char))
    return rangos
