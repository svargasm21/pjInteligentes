"""Categorias de debilidad compartidas por FCE (codigos de Nicholls 2003) y ERRANT.

Tipos compuestos de FCE como "FV(RV)" se asignan por su codigo externo ("FV").
Los tipos de ERRANT tienen la forma OP:CAT o OP:CAT:SUB (por ejemplo R:VERB:TENSE).
"""

from __future__ import annotations

from typing import Literal

Categoria = Literal[
    "tiempos_verbales",
    "forma_verbal",
    "concordancia",
    "articulos_determinantes",
    "preposiciones",
    "eleccion_palabra",
    "orden_palabras",
    "ortografia",
    "puntuacion",
]

CATEGORIAS: tuple[str, ...] = (
    "tiempos_verbales",
    "forma_verbal",
    "concordancia",
    "articulos_determinantes",
    "preposiciones",
    "eleccion_palabra",
    "orden_palabras",
    "ortografia",
    "puntuacion",
)

# Por defecto no se generan ejercicios de estas categorias.
EXCLUIDAS_POR_DEFECTO: tuple[str, ...] = ("ortografia", "puntuacion")

DESCRIPCION_ES: dict[str, str] = {
    "tiempos_verbales": "uso del tiempo verbal correcto (pasado, presente, futuro, perfectos)",
    "forma_verbal": "forma del verbo (infinitivo, -ing, participio, verbos irregulares)",
    "concordancia": "concordancia sujeto-verbo y singular/plural",
    "articulos_determinantes": "uso de artículos y determinantes (a, an, the, this, some...)",
    "preposiciones": "elección de la preposición correcta (in, on, at, for, to...)",
    "eleccion_palabra": "elección de la palabra adecuada (verbo, sustantivo, adjetivo o adverbio) y expresiones idiomáticas",
    "orden_palabras": "orden de las palabras en la oración",
    "ortografia": "ortografía",
    "puntuacion": "puntuación",
}

DESCRIPCION_EN: dict[str, str] = {
    "tiempos_verbales": "verb tenses",
    "forma_verbal": "verb forms (infinitive, -ing, past participle, irregular verbs)",
    "concordancia": "subject-verb and singular/plural agreement",
    "articulos_determinantes": "articles and determiners",
    "preposiciones": "prepositions",
    "eleccion_palabra": "word choice and collocations",
    "orden_palabras": "word order",
    "ortografia": "spelling",
    "puntuacion": "punctuation",
}

ETIQUETA_ES: dict[str, str] = {
    "tiempos_verbales": "tiempo verbal",
    "forma_verbal": "forma del verbo",
    "concordancia": "concordancia",
    "articulos_determinantes": "artículo o determinante",
    "preposiciones": "preposición",
    "eleccion_palabra": "elección de palabra",
    "orden_palabras": "orden de las palabras",
    "ortografia": "ortografía",
    "puntuacion": "puntuación",
}

# Categorias de la practica generica (linea base): las mas frecuentes en FCE.
CATEGORIAS_GENERICAS: tuple[str, ...] = ("tiempos_verbales", "articulos_determinantes", "preposiciones")

_FCE: dict[str, str] = {
    "TV": "tiempos_verbales",
    "FV": "forma_verbal",
    "IV": "forma_verbal",
    "AGV": "concordancia",
    "AGN": "concordancia",
    "AGD": "concordancia",
    "MD": "articulos_determinantes",
    "UD": "articulos_determinantes",
    "RD": "articulos_determinantes",
    "RT": "preposiciones",
    "MT": "preposiciones",
    "UT": "preposiciones",
    "RV": "eleccion_palabra",
    "RN": "eleccion_palabra",
    "RJ": "eleccion_palabra",
    "RY": "eleccion_palabra",
    "ID": "eleccion_palabra",
    "W": "orden_palabras",
    "S": "ortografia",
    "SX": "ortografia",
    "MP": "puntuacion",
    "RP": "puntuacion",
    "UP": "puntuacion",
}


def codigo_externo_fce(tipo: str) -> str:
    """'FV(RV)' -> 'FV'; 'W(MD)' -> 'W'; 'TV' -> 'TV'."""
    return tipo.split("(", 1)[0].strip()


def categoria_fce(tipo: str | None) -> str | None:
    if not tipo:
        return None
    return _FCE.get(codigo_externo_fce(tipo))


def categoria_errant(tipo: str | None) -> str | None:
    """Mapea un tipo de ERRANT (p. ej. 'R:VERB:TENSE', 'M:DET') a una categoria."""
    if not tipo or tipo in ("noop", "UNK"):
        return None
    partes = tipo.split(":")
    if len(partes) < 2:
        return None
    op, cat = partes[0], partes[1]
    sub = partes[2] if len(partes) > 2 else None
    if cat == "VERB" and sub == "TENSE":
        return "tiempos_verbales"
    if cat == "VERB" and sub in ("FORM", "INFL"):
        return "forma_verbal"
    if cat == "VERB" and sub == "SVA":
        return "concordancia"
    if cat == "NOUN" and sub == "NUM":
        return "concordancia"
    if cat == "DET":
        return "articulos_determinantes"
    if cat == "PREP":
        return "preposiciones"
    if op == "R" and sub is None and cat in ("VERB", "NOUN", "ADJ", "ADV"):
        return "eleccion_palabra"
    if cat == "WO":
        return "orden_palabras"
    if cat in ("SPELL", "ORTH"):
        return "ortografia"
    if cat == "PUNCT":
        return "puntuacion"
    return None
