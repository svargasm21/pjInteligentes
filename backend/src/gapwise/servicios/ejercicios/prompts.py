"""Construccion de los prompts del generador de ejercicios.

Las reglas van en ingles (el modelo las sigue mejor); los campos instruccion_es y
explicacion_es se piden en espanol y el contenido de los ejercicios en ingles.
"""

from __future__ import annotations

import json

from gapwise.dominio.contratos import HUECO, Evidencia, PerfilDebilidades
from gapwise.dominio.categorias import DESCRIPCION_EN, DESCRIPCION_ES

SISTEMA = (
    "You are an experienced English teacher who writes short, accurate practice exercises "
    "for Spanish-speaking learners of English. You always answer with one valid JSON object "
    "and nothing else: no markdown, no comments."
)

PAUTA_NIVEL = {
    "A1": "very simple everyday words and very short sentences (6-10 words), present tenses mostly",
    "A2": "common everyday vocabulary and short sentences (8-12 words)",
    "B1": "common vocabulary about familiar topics and sentences of 10-16 words",
    "B2": "a wider vocabulary and sentences of 12-20 words, some complex clauses",
    "C1": "precise, varied vocabulary and complex sentences of 15-25 words",
    "C2": "sophisticated, idiomatic language and complex sentences",
}

# Ejemplos de referencia (few-shot), uno de cada tipo por categoria.
EJEMPLOS: dict[str, list[dict]] = {
    "tiempos_verbales": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con el verbo en el tiempo correcto.",
            "enunciado": f"Last summer we {HUECO} (visit) my grandparents in the country.",
            "respuestas_validas": ["visited"],
            "explicacion_es": "«Last summer» indica una acción terminada en el pasado: se usa el pasado simple.",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige el error de tiempo verbal.",
            "enunciado": "I have seen that film yesterday.",
            "respuestas_validas": ["I saw that film yesterday."],
            "explicacion_es": "Con «yesterday» se usa el pasado simple, no el presente perfecto.",
        },
    ],
    "forma_verbal": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con la forma correcta del verbo.",
            "enunciado": f"I am looking forward to {HUECO} (hear) from you.",
            "respuestas_validas": ["hearing"],
            "explicacion_es": "Después de «look forward to» el verbo va en forma -ing.",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige la forma del verbo.",
            "enunciado": "She wants that I help her with the project.",
            "respuestas_validas": ["She wants me to help her with the project."],
            "explicacion_es": "«Want» va con objeto + infinitivo con «to»: want someone to do something.",
        },
    ],
    "concordancia": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con la forma del verbo que concuerda con el sujeto.",
            "enunciado": f"My brother {HUECO} (work) in a hospital.",
            "respuestas_validas": ["works"],
            "explicacion_es": "Con un sujeto en tercera persona del singular, el presente simple lleva -s.",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige el error de concordancia.",
            "enunciado": "There is many people in the park today.",
            "respuestas_validas": ["There are many people in the park today."],
            "explicacion_es": "«People» es plural, así que se usa «there are».",
        },
    ],
    "articulos_determinantes": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con el artículo correcto (a, an, the) o escribe «-» si no va ninguno.",
            "enunciado": f"She is {HUECO} engineer at a big company.",
            "respuestas_validas": ["an"],
            "explicacion_es": "Las profesiones llevan «a/an»; antes de sonido vocálico se usa «an».",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige el error con el artículo.",
            "enunciado": "I usually go to the work by bus.",
            "respuestas_validas": ["I usually go to work by bus."],
            "explicacion_es": "«Go to work» no lleva artículo.",
        },
    ],
    "preposiciones": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con la preposición correcta.",
            "enunciado": f"We arrived {HUECO} the airport two hours early.",
            "respuestas_validas": ["at"],
            "explicacion_es": "Se dice «arrive at» un lugar concreto como un aeropuerto o una estación.",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige el error de preposición.",
            "enunciado": "I am interested on learning to play the guitar.",
            "respuestas_validas": ["I am interested in learning to play the guitar."],
            "explicacion_es": "El adjetivo «interested» va con la preposición «in».",
        },
    ],
    "eleccion_palabra": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con la palabra adecuada: make o do.",
            "enunciado": f"Can you help me {HUECO} a decision about the trip?",
            "respuestas_validas": ["make"],
            "explicacion_es": "En inglés se dice «make a decision», no «do a decision».",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige la palabra mal elegida.",
            "enunciado": "My teacher gave us a lot of homeworks to realize.",
            "respuestas_validas": ["My teacher gave us a lot of homework to do."],
            "explicacion_es": "«Realize» significa darse cuenta; para tareas se usa «do». Además, «homework» no tiene plural.",
        },
    ],
    "orden_palabras": [
        {
            "tipo": "completar",
            "instruccion_es": "Completa con las palabras entre paréntesis en el orden correcto.",
            "enunciado": f"I {HUECO} (late / always / am) for my first class.",
            "respuestas_validas": ["am always late"],
            "explicacion_es": "Los adverbios de frecuencia van después del verbo «to be».",
        },
        {
            "tipo": "corregir",
            "instruccion_es": "Corrige el orden de las palabras.",
            "enunciado": "Can you tell me where is the station?",
            "respuestas_validas": ["Can you tell me where the station is?"],
            "explicacion_es": "En una pregunta indirecta el verbo va después del sujeto.",
        },
    ],
}

REGLAS = f"""Rules:
- "completar": "enunciado" is ONE English sentence with exactly one blank written as {HUECO}. \
The blank must be the place where the target structure goes. If the answer is a verb, put its base \
form in brackets right after the blank, e.g. "{HUECO} (go)". "respuestas_validas" lists ONLY the \
word(s) that fill the blank, never the full sentence; list every acceptable answer.
- "corregir": "enunciado" is ONE English sentence that contains exactly ONE mistake of the target \
type and no other mistakes. "respuestas_validas" lists the full corrected sentence(s).
- "instruccion_es": a short instruction in Spanish.
- "explicacion_es": one or two sentences in Spanish that explain the rule.
- Every sentence must be new: do not copy the learner's sentences and do not repeat sentences.
- Answers must be unambiguous: one clear correct answer (or a short list of equivalent ones). The sentence \
must give enough context (for example a time expression) so that no other answer is also correct.
- Before answering, check every "corregir" exercise: the original sentence must be clearly wrong, and the \
corrected sentence must be completely correct and natural English that a native speaker would say. If you \
are not sure, write a different, simpler exercise."""

# Avisos sobre errores que el modelo ha cometido en una categoría concreta.
NOTAS: dict[str, str] = {
    "tiempos_verbales": (
        "Tense facts you must respect: with 'since' or 'for' and a period that continues now, use the present "
        "perfect, never the past simple ('She has lived here since 2015' is correct; 'She lived here since 2015' "
        "is wrong). With a finished time ('yesterday', 'ago', 'last week') use the past simple. If the sentence says "
        "the situation has ended ('but she moved last year', 'but he left'), it does not continue now: use the past "
        "simple, never the present perfect ('She lived there for five years, but she moved' is correct)."
    ),
}


def _linea_evidencia(ev: Evidencia) -> str:
    return f'- "{ev.oracion_con_error}" -> "{ev.oracion_corregida}"'


def construir_mensajes(
    perfil: PerfilDebilidades,
    categoria: str,
    n_completar: int,
    n_corregir: int,
    *,
    evidencias: list[Evidencia] | None = None,
    usar_tema: bool = True,
    guia_egp: str | None = None,
    indicacion_nivel: str | None = None,
    evitar: list[str] | None = None,
    problemas: list[str] | None = None,
) -> list[dict[str, str]]:
    nivel = perfil.nivel_estimado
    n_total = n_completar + n_corregir
    partes = [
        f"Learner level (CEFR): {nivel}. Write all English text at {nivel} level: {PAUTA_NIVEL[nivel]}.",
        f"Target weakness: {DESCRIPCION_EN[categoria]} (en español: {DESCRIPCION_ES[categoria]}).",
    ]
    if evidencias:
        partes.append(
            "Real mistakes made by this learner (use them to understand the problem; "
            "write NEW sentences about similar situations):\n" + "\n".join(_linea_evidencia(e) for e in evidencias)
        )
    if usar_tema and perfil.tema:
        partes.append(f"Context the learner was writing about (you may use related situations): {perfil.tema}")
    if guia_egp:
        partes.append(guia_egp)
    if indicacion_nivel:
        partes.append(indicacion_nivel)
    partes.append(
        f'Write exactly {n_total} exercises: {n_completar} of type "completar" and {n_corregir} of type "corregir", '
        "all about the target weakness."
    )
    partes.append(REGLAS)
    if categoria in NOTAS:
        partes.append(NOTAS[categoria])
    if evitar:
        partes.append("Do not reuse these sentences:\n" + "\n".join(f"- {s}" for s in evitar))
    if problemas:
        partes.append(
            "Some previous exercises were rejected for these reasons; avoid the same problems:\n"
            + "\n".join(f"- {p}" for p in problemas)
        )
    ejemplo = {"ejercicios": EJEMPLOS.get(categoria, EJEMPLOS["tiempos_verbales"])}
    partes.append(
        "Example of the exact JSON format (different topic; follow the format, not the content):\n"
        + json.dumps(ejemplo, ensure_ascii=False, indent=1)
    )
    partes.append('Answer with a JSON object with the key "ejercicios".')
    return [
        {"role": "system", "content": SISTEMA},
        {"role": "user", "content": "\n\n".join(partes)},
    ]
