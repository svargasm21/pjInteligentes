"""Segunda revisión de los ejercicios con el LLM: juicio a ciegas de oraciones sueltas.

Las reglas de `verificar.py` comprueban la forma del ejercicio, no que el inglés sea correcto. Aquí se
arman las oraciones que cada ejercicio da por buenas o por malas, se mezclan y se le pide al modelo que
diga cuáles son correctas, sin saber cuál es la clave:

- completar: la oración con cada respuesta válida puesta en el hueco debe ser correcta;
- corregir: el enunciado debe ser incorrecto y cada corrección, correcta.

Si el juicio contradice lo que el ejercicio supone, el ejercicio se descarta. No garantiza cero errores:
el mismo modelo puede equivocarse dos veces.
"""

from __future__ import annotations

import json
import random
import re

from gapwise.dominio.contratos import HUECO, EjercicioLLM
from gapwise.infraestructura.llm import LLM

_PARENTESIS = re.compile(r"\s*\([^)]*\)")
_MAX_RESPUESTAS = 3

SISTEMA_REVISION = (
    "You are a strict English proofreader. You always answer with one valid JSON object and nothing else: "
    "no markdown, no comments."
)

INSTRUCCION = """For each numbered sentence decide whether it is grammatically correct, natural English. \
Judge each sentence on its own. Check carefully: verb tense against time expressions (since, for, ago, \
yesterday, last week, already, yet), subject-verb agreement, articles, prepositions, word choice and word order.

Answer with {"juicios": [{"n": 1, "problema": "none, or the mistake in a few words", "correcta": true}, ...]} \
with exactly one entry per sentence."""


def oraciones_del_ejercicio(ej: EjercicioLLM) -> list[tuple[str, bool]]:
    """[(oración, debe_ser_correcta)] según lo que el ejercicio da por hecho."""
    if ej.tipo == "completar":
        base = _PARENTESIS.sub("", ej.enunciado)
        salida = []
        for r in ej.respuestas_validas[:_MAX_RESPUESTAS]:
            oracion = base.replace(HUECO, "" if r.strip() == "-" else r.strip(), 1)
            salida.append((re.sub(r"\s+", " ", oracion).strip(), True))
        return salida
    return [(ej.enunciado.strip(), False)] + [(r.strip(), True) for r in ej.respuestas_validas[:_MAX_RESPUESTAS]]


def _leer_juicios(texto: str) -> dict[int, bool]:
    ini, fin = texto.find("{"), texto.rfind("}")
    if ini == -1 or fin <= ini:
        raise ValueError("sin objeto JSON")
    datos = json.loads(texto[ini : fin + 1])
    juicios = {}
    for j in datos["juicios"]:
        if isinstance(j, dict) and isinstance(j.get("correcta"), bool):
            juicios[int(j["n"])] = j["correcta"]
    if not juicios:
        raise ValueError("sin juicios")
    return juicios


def revisar_lote(llm: LLM, ejercicios: list[EjercicioLLM], max_intentos: int = 2) -> tuple[dict[int, str], int, bool]:
    """Devuelve ({índice: motivo del rechazo}, llamadas_usadas, revisión_completa).

    Si el modelo no entrega un JSON utilizable no se rechaza nada y `revisión_completa` es False.
    Una oración sin juicio tampoco rechaza el ejercicio, pero deja la revisión como incompleta.
    """
    items = [(i, o, esperada) for i, ej in enumerate(ejercicios) for o, esperada in oraciones_del_ejercicio(ej)]
    if not items:
        return {}, 0, True
    random.Random(0).shuffle(items)  # que la frase con error y su corrección no queden juntas
    lista = "\n".join(f"{n}. {o}" for n, (_i, o, _e) in enumerate(items, 1))
    mensajes = [
        {"role": "system", "content": SISTEMA_REVISION},
        {"role": "user", "content": f"{INSTRUCCION}\n\nSentences:\n{lista}"},
    ]
    juicios, llamadas = None, 0
    while juicios is None and llamadas < max_intentos:
        llamadas += 1
        try:
            juicios = _leer_juicios(llm.generar(mensajes, max_tokens=900, temperatura=0.0))
        except (ValueError, KeyError, TypeError):
            continue
    if juicios is None:
        return {}, llamadas, False

    rechazos: dict[int, str] = {}
    completa = True
    for n, (i, oracion, esperada) in enumerate(items, 1):
        if n not in juicios:
            completa = False
            continue
        if juicios[n] == esperada:
            continue
        rechazos[i] = (
            f'the sentence "{oracion}" was given as correct but it has a mistake'
            if esperada
            else f'the sentence "{oracion}" was given as wrong but it is already correct'
        )
    return rechazos, llamadas, completa
