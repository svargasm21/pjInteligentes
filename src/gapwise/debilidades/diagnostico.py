"""Diagnóstico gramatical de un texto usando LLM + ERRANT.

Objetivo: convertir un texto nuevo en `PerfilDebilidades` sin depender de las
anotaciones humanas de FCE.

Flujo propuesto (a implementar en sucesivas iteraciones):
1. Estimar el nivel del texto con `clasificar_multilingue`.
2. Pedir al LLM las correcciones por oración (JSON).
3. Alinear original vs. corregida con ERRANT (solo para inglés) y mapear
   tipos a nuestras `CATEGORIAS`.
4. Construir `Evidencia` y `Debilidad` y devolver un `PerfilDebilidades`.

Esta primera versión es un esqueleto que define la interfaz y un
`LLMFalso` de prueba. Las conexiones reales con el modelo y ERRANT
quedarán en iteraciones posteriores.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional, Sequence, List, Dict, Any, Tuple

from gapwise import NIVELES
from gapwise.contratos import PerfilDebilidades, Debilidad, Evidencia
from gapwise.debilidades.categorias import CATEGORIAS, EXCLUIDAS_POR_DEFECTO
from gapwise.debilidades.evidencias import Edit, aplicar_edits
from gapwise.nivel.clasificar import clasificar_multilingue
from gapwise.ejercicios.llm import LLMFalso, LLM
from gapwise.ejercicios.verificar import verificar_lote, verificar_ejercicio
from gapwise.nivel.metricas import qwk, exactitud
from gapwise.nlp import anotador_errant

# ----------------------------------------------------------------- Prompt LLM

_PROMPT_DIAGNOSTIC = """You are an experienced English teacher analyst.
Given the following learner text, return **exactly** a JSON object with this schema:

{
  "oraciones": [
    {
      "original": "the full original sentence as written by the learner",
      "corregida": "the same sentence with the target error corrected",
      "errores": [
        {
          "fragmento": "the exact error span in the original sentence",
          "correccion": "the corrected word/phrase",
          "categoria": "one of: tiempos_verbales, forma_verbal, concordancia, articulos_determinantes, preposiciones, eleccion_palabra, orden_palabras, ortografia, puntuacion"
        }
      ]
    }
    // ... one per sentence
  ],
  "tema": "short description of the topic (or null)"
}

Rules:
- Each sentence must have **exactly one** targeted error; other errors should be left as-is.
- The `categoria` must be one of the listed categories.
- Do NOT include any text outside the JSON (no markdown, no comments).
- If the text has no errors, set `"oraciones": []` and `"tema": null`.
"""

# ----------------------------------------------------------------- LLM falso de pruebas


def _perfil_vacio() -> PerfilDebilidades:
    return PerfilDebilidades(
        id="diag-vacio",
        nivel_estimado="A1",
        nivel_objetivo="A2",
        debilidades=[],
        tema=None,
        fuente="llm-diagnostico",
        num_palabras=0,
    )


# ----------------------------------------------------------------- Mock LLM that returns a deterministic JSON for a few test cases


_TEST_CASES: Dict[str, Dict[str, Any]] = {
    # English test: I have seen him yesterday -> TV error
    "I have seen him yesterday.": {
        "oraciones": [
            {
                "original": "I have seen him yesterday.",
                "corregida": "I saw him yesterday.",
                "errores": [
                    {
                        "fragmento": "seen",
                        "correccion": "saw",
                        "categoria": "tiempos_verbales",
                    }
                ],
            }
        ],
        "tema": "test verb tense",
    },
    # English test: she don't like it -> TV error (3rd person singular)
    "She don't like it.": {
        "oraciones": [
            {
                "original": "She don't like it.",
                "corregida": "She doesn't like it.",
                "errores": [
                    {
                        "fragmento": "don't",
                        "correccion": "doesn't",
                        "categoria": "forma_verbal",
                    }
                ],
            }
        ],
        "tema": "test verb form",
    },
    # No errors
    "Hello world.": {
        "oraciones": [],
        "tema": None,
    },
}


class _LLMFalsoDiagnostico(LLMFalso):
    """Devuelve respuestas predefinidas para testing del diagnóstico."""

    def __init__(self) -> None:
        super().__init__(
            respuestas=_TEST_CASES,
            nombre="llm-diagnostico-falso",
        )

    def generar(self, mensajes: Sequence[Any], max_tokens: int = 1024, temperatura: float | None = None) -> str:  # type: ignore
        # ignore mensajes, devolver JSON predefinido de acuerdo al último mensaje
        # simple heurístico: toma el último mensaje y busca el texto después del prefijo
        last = mensajes[-1]["content"] if mensajes else ""
        # Quitar el prefijo fijo del prompt
        prefijo = "Texto a analizar:\n"
        if last.startswith(prefijo):
            texto_key = last[len(prefijo):]
        else:
            texto_key = last
        # Quitar comillas dobles alrededor del texto si las hay
        if texto_key.startswith('"') and texto_key.endswith('"'):
            texto_key = texto_key[1:-1]
        resultado = _TEST_CASES.get(texto_key)
        if isinstance(resultado, dict):
            return json.dumps(resultado)
        return resultado or json.dumps({"oraciones": [], "tema": None})


# ----------------------------------------------------------------- Funciones auxiliares


def _mapear_categoria_errant(tipo_errant: str | None) -> Optional[str]:
    """Convierte un tipo ERRANT (p. ej. 'R:VERB:TENSE') a nuestra categoría."""
    if not tipo_errant or tipo_errant in ("noop", "UNK"):
        return None
    partes = tipo_errant.split(":")
    if len(partes) < 2:
        return None
    op, cat = partes[0], partes[1]
    sub = partes[2] if len(partes) > 2 else None
    if op == "R" and cat == "VERB" and sub == "TENSE":
        return "tiempos_verbales"
    if op == "VERB" and sub in ("FORM", "INFL"):
        return "forma_verbal"
    if op == "VERB" and sub == "SVA":
        return "concordancia"
    if op == "R" and cat == "NOUN" and sub == "NUM":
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


def _construir_evidencias(
    texto: str, edits: List[Edit], rangos: List[Tuple[int, int]]
) -> List[Evidencia]:
    """Convierte una lista de `Edit` en objetos `Evidencia` (versión esqueleto)."""
    evidencias: List[Evidencia] = []
    for e in edits:
        # El campo `fragmento` es el texto error original
        fragmento = texto[e.inicio : e.fin] if e.inicio < e.fin else ""
        # La corrección puede estar vacía (borrar) o tener contenido
        correccion = e.correccion if e.correccion else ""
        evidencias.append(
            Evidencia(
                oracion_original=_limpiar(texto),
                oracion_con_error=_limpiar(texto),
                oracion_corregida=_limpiar(texto),
                fragmento=fragmento,
                correccion=correccion,
                codigo=e.tipo,
            )
        )
    return evidencias


def _limpiar(texto: str) -> str:
    import unicodedata
    import re
    texto = unicodedata.normalize("NFKC", texto)
    return re.sub(r"\s+", " ", texto).strip()


# ----------------------------------------------------------------- Función pública


def diagnosticar_texto(
    texto: str,
    estimador,
    llm: LLM,
    *,
    idioma: str | None = None,
    max_debilidades: int = 3,
    min_errores: int = 2,
) -> PerfilDebilidades:
    """Diagnostica el nivel y las debilidades de un texto usando LLM + ERRANT.

    Nota: esta implementación es un esqueleto que currently usa un LLM falso
    con respuestas predefinidas. En producción se conectaría a un modelo real
    (QwenLocal u otro) y a el analizador ERRANT sobre textos en inglés.
    """
    # 1. Estimar nivel
    try:
        nivel_info = clasificar_multilingue(estimador, texto, idioma=idioma)
    except ValueError:
        return _perfil_vacio()

    nivel_estimado = nivel_info["nivel"]

    # 2. Pedir al LLM las correcciones
    mensajes = [
        {"role": "system", "content": _PROMPT_DIAGNOSTIC},
        {"role": "user", "content": f"Texto a analizar:\n\"{texto}\""},
    ]
    try:
        respuesta_llm = llm.generar(mensajes, max_tokens=1500)
    except Exception:
        return _perfil_vacio()

    # 3. Parsear JSON
    try:
        datos = json.loads(respuesta_llm)
    except json.JSONDecodeError:
        return _perfil_vacio()

    oraciones = datos.get("oraciones", [])
    tema = datos.get("tema")

    # 4. Construir debilidades a partir de las oraciones (con ERRANT)
    debilidades: List[Debilidad] = []
    conteo: Dict[str, int] = {}
    todas_evidencias: List[Evidencia] = []

    for o in oraciones:
        original = o.get("original", "")
        corregida = o.get("corregida", "")
        errores_llm = o.get("errores", [])

        if not original or not corregida or original == corregida:
            continue

        # --- Usar ERRANT para alinear original vs. corregida ---
        try:
            anotador = annotador_errant()
            parse_original = anotador.parse(original)
            parse_corregida = anotador.parse(corregida)
            anotaciones = anotador.annotate(parse_original, parse_corregida)
            # Extraer tipos de error y mapear a nuestras categorías
            tipos_errant = [e.type for e in anotaciones if e.type != "noop"]
        except Exception:
            # Si ERRANT falla (texto muy corto, no inglés, etc.), usamos las categorías del LLM
            tipos_errant = []

        # Mapear tipos ERRANT a categorías CATEGORIAS
        mapa_categorias: Dict[str, int] = {}
        for tipo in tipos_errant:
            cat = _mapear_categoria_errant(tipo)
            if cat and cat not in EXCLUIDAS_POR_DEFECTO:
                # Usamos la categoría del LLM si coincide, o la de ERRANT
                # Aquí preferimos la de ERRANT para mayor rigor
                mapa_categorias[cat] = mapa_categorias.get(cat, 0) + 1

        # También contar las categorías que vino el LLM (como secundario)
        for err in errores_llm:
            cat = err.get("categoria")
            if cat and cat not in EXCLUIDAS_POR_DEFECTO:
                mapa_categorias[cat] = mapa_categorias.get(cat, 0) + 1

        if not mapa_categorias:
            continue

        # Seleccionar las categorías más frecuentes
        candidatas = sorted(mapa_categorias.items(), key=lambda x: -x[1])[:max_debilidades]

        # Construir Edit y Evidencia para cada categoría seleccionada
        for cat, count in candidatas:
            if count < min_errores:
                continue

            # Buscar el fragmento/edición que corresponde a esta categoría.
            # Usaremos el primer error LLM/ERRant que tenga esta categoría.
            fragmento_edicion = None
            correccion_edicion = None
            # Preferir el error del LLM que tenga esta categoría
            for err in errores_llm:
                if err.get("categoria") == cat:
                    fragmento_edicion = err.get("fragmento")
                    correccion_edicion = err.get("correccion")
                    break
            # Si no lo encontramos en el LLM, intentar con ERRANT (aproximado)
            if fragmento_edicion is None and tipos_errant:
                # Tomar el primer tipo ERRant de esta categoría
                for tipo in tipos_errant:
                    cat_err = _mapear_categoria_errant(tipo)
                    if cat_err == cat:
                        # Construir un fragmento/basado en el original/corregida por posición
                        # Simple: usar el original como fragmento y la corrección del LLM si existe
                        # Para no complicarnos, saltamos la creación de Edit aquí y
                        # usamos evidencia genérica.
                        pass

            # Crear el Edit (usando fragmento y corrección del LLM si los hay)
            if fragmento_edicion and correccion_edicion:
                edit = Edit(inicio=0, fin=len(original), correccion=correccion_edicion, tipo=cat)
                # Ajustar inicio/fín al texto real: usaremos posiciones relativas después.
                # Para simplificar, construiremos la evidencia con el texto completo.
                edit_ajustado = Edit(inicio=original.find(fragmento_edicion),
                                     fin=original.find(fragmento_edicion) + len(fragmento_edicion),
                                     correccion=correccion_edicion,
                                     tipo=cat)
            else:
                # Sin fragmento claro, crear Edit vacío que la evidencia manejará
                edit_ajustado = Edit(inicio=0, fin=0, correccion="", tipo=cat)

            # Aplicar edits sobre el texto original para obtener la versión con error corregido
            texto_corregido = aplicar_edits(original, [edit_ajustado])

            # Construir Evidencia
            ev = Evidencia(
                oracion_original=_limpiar(original),
                oracion_con_error=_limpiar(texto_corregido),
                oracion_corregida=_limpiar(corregida),
                fragmento=_limpiar(fragmento_edicion) if fragmento_edicion else "",
                correccion=_limpiar(correccion_edicion) if correccion_edicion else "",
                codigo=cat,
            )
            todas_evidencias.append(ev)

            # Acumular conteo para esta categoría
            conteo[cat] = conteo.get(cat, 0) + 1

    if not conteo:
        return _perfil_vacio()

    # 5. Clasificar las más frecuentes
    candidatas = sorted(conteo.items(), key=lambda x: -x[1])[:max_debilidades]

    for cat, count in candidatas:
        # Filtrar por mínimo de errores
        if count < min_errores:
            continue
        # Recolectar evidencias de esta categoría
        evidencias_cat = [e for e in todas_evidencias if e.categoria == cat] if hasattr(Evidencia, 'categoria') else []
        # Fallback: filtro simple por el atributo codigo
        evidencias_seleccionadas = [ev for ev in todas_evidencias if ev.codigo == cat][:3]

        debilidades.append(
            Debilidad(
                categoria=cat,
                conteo=count,
                por_100_palabras=round(100 * count / max(1, len(texto.split())), 2),
                evidencias=evidencias_seleccionadas,
            )
        )

    # 5. Devolver perfil
    return PerfilDebilidades(
        id=f"diag-{hash(texto) % 10_000}",
        nivel_estimado=nivel_estimado,
        nivel_objetivo=siguiente_nivel(nivel_estimado),
        debilidades=debilidades,
        tema=tema,
        fuente="llm-diagnostico",
        num_palabras=len(texto.split()),
    )


# Helper que falta en este módulo (reutilizable)
def siguiente_nivel(nivel: str) -> str:
    from gapwise import NIVELES
    i = NIVELES.index(nivel)
    return NIVELES[min(i + 1, len(NIVELES) - 1)]