"""Verificaciones automaticas de los ejercicios generados.

Reglas:
- completar: exactamente un hueco; la respuesta no aparece ya en el enunciado; la
  categoria gramatical de la respuesta (spaCy sobre la oracion completada) es
  compatible con la debilidad.
- corregir: enunciado y clave distintos; ERRANT encuentra entre 1 y 3 edits; al menos
  uno cae en la categoria objetivo.
- general: no hay enunciados duplicados.
Los ejercicios armados con frases del usuario tienen clave humana y no se verifican.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from gapwise.dominio.contratos import HUECO, EjercicioLLM
from gapwise.dominio.categorias import categoria_errant

_HUECOS = re.compile(r"_{3,}")
_PARENTESIS = re.compile(r"\([^)]*\)")

# Categorias gramaticales (spaCy) aceptadas para la respuesta de un "completar".
POS_PERMITIDAS: dict[str, set[str]] = {
    "tiempos_verbales": {"VERB", "AUX"},
    "forma_verbal": {"VERB", "AUX", "PART"},
    "concordancia": {"VERB", "AUX", "NOUN", "PROPN", "PRON", "DET"},
    "articulos_determinantes": {"DET", "PRON"},
    "preposiciones": {"ADP", "PART", "SCONJ"},
}

# Tipos ERRANT extra que se aceptan como compatibles con una categoria.
COMPATIBLES_ERRANT: dict[str, set[str]] = {
    "eleccion_palabra": {"R:OTHER", "R:PART", "R:PRON", "R:CONJ"},
    "forma_verbal": {"R:VERB", "M:VERB", "U:VERB", "M:PART", "U:PART", "R:PART"},
    "tiempos_verbales": {"M:VERB", "R:VERB:FORM"},
    "orden_palabras": {"R:OTHER"},
}


@dataclass(frozen=True)
class Fallo:
    indice: int
    regla: str
    detalle: str

    def para_prompt(self, enunciado: str) -> str:
        return f'"{enunciado}": {self.detalle}'


def normalizar_huecos(texto: str) -> str:
    return _HUECOS.sub(HUECO, texto)


def normalizar(texto: str) -> str:
    texto = texto.lower().replace("’", "'").replace("‘", "'")
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto.rstrip(".!?").strip()


def sin_puntuacion(texto: str) -> str:
    """Minusculas, sin signos de puntuacion y con espacios normalizados."""
    texto = texto.lower().replace("’", "'").replace("‘", "'")
    texto = re.sub(r"[^\w\s']", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _contiene_palabras(texto: str, frase: str) -> bool:
    patron = r"(?<![A-Za-z'])" + re.escape(frase.lower()) + r"(?![A-Za-z'])"
    return re.search(patron, texto.lower()) is not None


def _pos_de_respuesta(enunciado: str, respuesta: str) -> list[str]:
    from gapwise.infraestructura.nlp import spacy_en

    sin_pista = _PARENTESIS.sub("", enunciado)
    sin_pista = re.sub(r"\s+", " ", sin_pista)
    i = sin_pista.find(HUECO)
    completa = sin_pista[:i] + respuesta + sin_pista[i + len(HUECO) :]
    ini, fin = i, i + len(respuesta)
    doc = spacy_en()(completa)
    return [t.pos_ for t in doc if t.idx < fin and t.idx + len(t.text) > ini]


def _verificar_completar(i: int, ej: EjercicioLLM, categoria: str) -> list[Fallo]:
    fallos: list[Fallo] = []
    n = ej.enunciado.count(HUECO)
    if n != 1:
        return [Fallo(i, "un_hueco", f"must contain exactly one blank {HUECO}, found {n}")]
    sin_pista = _PARENTESIS.sub("", ej.enunciado)
    for r in ej.respuestas_validas:
        if len(r.split()) > 4:
            fallos.append(Fallo(i, "respuesta_corta", f'the answer "{r}" must be only the missing word(s)'))
            break
        if _contiene_palabras(sin_pista.replace(HUECO, " "), r) and r.lower() not in ("-",):
            fallos.append(Fallo(i, "respuesta_visible", f'the answer "{r}" already appears in the sentence'))
            break
    permitidas = POS_PERMITIDAS.get(categoria)
    respuesta = ej.respuestas_validas[0]
    if permitidas and respuesta != "-" and not fallos:
        pos = _pos_de_respuesta(ej.enunciado, respuesta)
        if pos and not (set(pos) & permitidas):
            fallos.append(
                Fallo(i, "pos_debilidad", f'the answer "{respuesta}" ({"/".join(pos)}) does not practise the target weakness')
            )
    return fallos


def tipos_errant(original: str, corregida: str) -> list[str]:
    from gapwise.infraestructura.nlp import anotador_errant

    a = anotador_errant()
    return [e.type for e in a.annotate(a.parse(original), a.parse(corregida))]


def _verificar_corregir(i: int, ej: EjercicioLLM, categoria: str, max_edits: int = 3) -> list[Fallo]:
    clave = ej.respuestas_validas[0]
    if normalizar(ej.enunciado) == normalizar(clave):
        return [Fallo(i, "clave_distinta", "the sentence and the corrected answer are identical: there is no mistake")]
    if sin_puntuacion(ej.enunciado) == sin_puntuacion(clave):
        return [Fallo(i, "edits", "the correction only changes punctuation or capitals")]
    if categoria == "orden_palabras":
        a, b = sin_puntuacion(ej.enunciado).split(), sin_puntuacion(clave).split()
        if sorted(a) == sorted(b) and a != b:
            return []  # mismas palabras en otro orden: es un error de orden
    tipos = [t for t in tipos_errant(ej.enunciado, clave) if not t.endswith(":PUNCT") and not t.endswith(":ORTH")]
    if not tipos:
        return [Fallo(i, "edits", "the correction only changes punctuation or capitals")]
    if len(tipos) > max_edits:
        return [Fallo(i, "edits", f"the sentence has {len(tipos)} changes; it must contain exactly one mistake")]
    extra = COMPATIBLES_ERRANT.get(categoria, set())
    if not any(categoria_errant(t) == categoria or t in extra for t in tipos):
        return [Fallo(i, "categoria_error", f"the mistake ({', '.join(tipos)}) is not about the target weakness")]
    return []


def verificar_ejercicio(i: int, ej: EjercicioLLM, categoria: str) -> list[Fallo]:
    if ej.tipo == "completar":
        return _verificar_completar(i, ej, categoria)
    if ej.tipo == "corregir":
        return _verificar_corregir(i, ej, categoria)
    return []


def verificar_lote(
    ejercicios: list[EjercicioLLM], categoria: str, ya_vistos: Iterable[str] = ()
) -> dict[int, list[Fallo]]:
    """Devuelve {indice: fallos} solo para los ejercicios que fallan."""
    vistos = {normalizar(s) for s in ya_vistos}
    fallos: dict[int, list[Fallo]] = {}
    for i, ej in enumerate(ejercicios):
        clave = normalizar(ej.enunciado)
        if clave in vistos:
            fallos[i] = [Fallo(i, "duplicado", "this exercise is a duplicate")]
            continue
        vistos.add(clave)
        f = verificar_ejercicio(i, ej, categoria)
        if f:
            fallos[i] = f
    return fallos
