"""Calificacion inmediata de las respuestas del usuario.

- Se normalizan mayusculas, espacios, apostrofos y la puntuacion final, y se aceptan
  contracciones equivalentes ("don't" = "do not").
- completar: coincide con alguna respuesta valida (o el usuario escribio la oracion
  completa con el hueco bien lleno).
- corregir: coincide con alguna clave; si no, ERRANT compara con la clave mas cercana y
  la respuesta es correcta si solo quedan diferencias de puntuacion o mayusculas.
"""

from __future__ import annotations

import difflib
import re

from gapwise.dominio.contratos import HUECO, Ejercicio, Resultado
from gapwise.dominio.categorias import ETIQUETA_ES, categoria_errant
from gapwise.servicios.ejercicios.verificar import sin_puntuacion, tipos_errant

_CONTRACCIONES = [
    (r"\bcan't\b", "cannot"),
    (r"\bcan not\b", "cannot"),
    (r"\bwon't\b", "will not"),
    (r"\bshan't\b", "shall not"),
    (r"\bain't\b", "is not"),
    (r"n't\b", " not"),
    (r"\bi'm\b", "i am"),
    (r"'re\b", " are"),
    (r"'ve\b", " have"),
    (r"'ll\b", " will"),
    (r"'d\b", " would"),
    (r"\b(it|he|she|that|there|what|who|where)'s\b", r"\1 is"),
]

_SIN_ARTICULO = {"-", "", "nothing", "ninguno", "nada", "x", "none", "no article", "0"}
_PARENTESIS = re.compile(r"\s*\([^)]*\)")


def normalizar_respuesta(texto: str) -> str:
    texto = texto.lower().replace("’", "'").replace("‘", "'").replace("`", "'")
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"[.!?,;:]+$", "", texto).strip()
    texto = texto.strip("\"'«» ")
    return texto


def expandir(texto: str) -> str:
    t = normalizar_respuesta(texto)
    for patron, reemplazo in _CONTRACCIONES:
        t = re.sub(patron, reemplazo, t)
    return re.sub(r"\s+", " ", t).strip()


def equivalentes(a: str, b: str) -> bool:
    return normalizar_respuesta(a) == normalizar_respuesta(b) or expandir(a) == expandir(b)


def _oracion_llena(enunciado: str, respuesta: str) -> str:
    return _PARENTESIS.sub("", enunciado).replace(HUECO, respuesta, 1)


def _correcto(ej: Ejercicio, esperada: str) -> Resultado:
    return Resultado(correcta=True, retroalimentacion_es=f"¡Correcto! {ej.explicacion_es}", respuesta_esperada=esperada)


def _calificar_completar(ej: Ejercicio, respuesta: str) -> Resultado:
    esperada = ej.respuestas_validas[0]
    for valida in ej.respuestas_validas:
        if equivalentes(respuesta, valida):
            return _correcto(ej, valida)
        if valida.strip() == "-" and normalizar_respuesta(respuesta) in _SIN_ARTICULO:
            return _correcto(ej, valida)
        # El usuario escribio toda la oracion con el hueco lleno.
        if equivalentes(respuesta, _oracion_llena(ej.enunciado, valida)):
            return _correcto(ej, valida)
    if not respuesta.strip():
        msg = "No escribiste ninguna respuesta."
    else:
        msg = f"No es correcto. La respuesta es «{esperada}»."
    return Resultado(correcta=False, retroalimentacion_es=f"{msg} {ej.explicacion_es}", respuesta_esperada=esperada)


def _mas_cercana(respuesta: str, claves: list[str]) -> str:
    return max(claves, key=lambda c: difflib.SequenceMatcher(None, expandir(respuesta), expandir(c)).ratio())


def _describir_edits(respuesta: str, clave: str) -> list[str]:
    from gapwise.infraestructura.nlp import anotador_errant

    a = anotador_errant()
    descripciones = []
    for e in a.annotate(a.parse(respuesta), a.parse(clave)):
        if e.type.endswith(":PUNCT") or e.type.endswith(":ORTH"):
            continue
        cat = categoria_errant(e.type)
        etiqueta = f" ({ETIQUETA_ES[cat]})" if cat else ""
        if e.o_str and e.c_str:
            descripciones.append(f"«{e.o_str}» debería ser «{e.c_str}»{etiqueta}")
        elif e.o_str:
            descripciones.append(f"sobra «{e.o_str}»{etiqueta}")
        else:
            descripciones.append(f"falta «{e.c_str}»{etiqueta}")
    return descripciones


def _calificar_corregir(ej: Ejercicio, respuesta: str) -> Resultado:
    for clave in ej.respuestas_validas:
        if equivalentes(respuesta, clave):
            return _correcto(ej, clave)
    clave = _mas_cercana(respuesta, ej.respuestas_validas)
    if not respuesta.strip():
        return Resultado(
            correcta=False,
            retroalimentacion_es=f"No escribiste ninguna respuesta. La frase correcta es: «{clave}». {ej.explicacion_es}",
            respuesta_esperada=clave,
        )
    if sin_puntuacion(expandir(respuesta)) == sin_puntuacion(expandir(clave)):
        return _correcto(ej, clave)
    if equivalentes(respuesta, ej.enunciado):
        msg = f"No cambiaste la frase: todavía tiene el error de {ETIQUETA_ES[ej.debilidad]}."
    else:
        pendientes = _describir_edits(respuesta, clave)
        if not pendientes:
            return _correcto(ej, clave)
        msg = "Casi. Todavía hay que corregir: " + "; ".join(pendientes[:3]) + "."
    return Resultado(
        correcta=False,
        retroalimentacion_es=f"{msg} La frase correcta es: «{clave}». {ej.explicacion_es}",
        respuesta_esperada=clave,
    )


def calificar(ejercicio: Ejercicio, respuesta: str) -> Resultado:
    if ejercicio.tipo == "completar":
        return _calificar_completar(ejercicio, respuesta or "")
    return _calificar_corregir(ejercicio, respuesta or "")


__all__ = ["calificar", "equivalentes", "expandir", "normalizar_respuesta", "tipos_errant"]
