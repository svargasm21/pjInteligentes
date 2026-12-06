"""Evidencias y ediciones compartidas por FCE y el diagnóstico gramatical.

Este módulo concentra la lógica de `Edit`, `aplicar_edits` y la construcción de
perfiles de debilidad para que tanto el código FCE como el futuro diagnóstico
puedan reutilizarla sin duplicidad.
"""

from __future__ import annotations

import unicodedata
import re
from dataclasses import dataclass
from typing import Iterable, Sequence, List, Tuple, Optional

from gapwise.debilidades.categorias import CATEGORIAS, EXCLUIDAS_POR_DEFECTO


@dataclass(frozen=True)
class Edit:
    """Un error anotado: rango [inicio, fin) sobre el texto y la corrección.

    - `correccion` puede ser cadena vacía (significa borrar el fragmento) o
      None (error anotado pero sin propuesta de corrección; se deja el original).
    """
    inicio: int
    fin: int
    correccion: Optional[str] = None
    tipo: str = ""

    @property
    def categoria(self) -> Optional[str]:
        """Mapeo FCE: 'TV', 'FV', 'RT', etc. -> categoría de CATEGORIAS."""
        if not self.tipo:
            return None
        return CATEGORIAS.__class__._value2member_map_.get(  # type: ignore
            re.split(r"[\(]", self.tipo)[0].strip()
        )  # fallback simple; fce.py sobrescribe con su propio mapeo


def aplicar_edits(texto: str, edits: Iterable[Edit]) -> str:
    """Aplica una lista de `Edit` sobre `texto` de izquierda a derecha.

    - Se ignoran los edits cuya posición es anterior al cursor (solapamiento).
    - Si `correccion` es None o cadena vacía, se borra el fragmento.
    """
    orden = sorted(
        (e for e in edits if e.inicio < e.fin),  # básica validación
        key=lambda e: e.inicio,
    )
    partes: List[str] = []
    cursor = 0
    for e in orden:
        if e.inicio < cursor:
            continue
        # borrar fragmento si corrección está vacía o None
        corr = (e.correccion or "").strip()
        partes.append(texto[cursor : e.inicio])
        if corr:
            partes.append(corr)
        cursor = e.fin
    partes.append(texto[cursor:])
    return "".join(partes)


# ----------------------------------------------------------------- Evidencias

_NO_LETRA = re.compile(r"[^\w']", re.UNICODE)


def _limpiar(texto: str) -> str:
    texto = unicodedata.normalize("NFKC", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _contiene_palabra(texto: str, frase: str) -> bool:
    patron = r"(?<![A-Za-z'])" + re.escape(frase.lower()) + r"(?![A-Za-z'])"
    return re.search(patron, texto.lower()) is not None


def evidencias_por_categoria(
    texto: str,
    edits: List[Edit],
    rangos: List[Tuple[int, int]] | None = None,
) -> dict[str, List[Tuple[Tuple, Optional[object]]]]:
    """Estructura genérica de evidencias por categoría.

    Versión esqueleto: devuelve un diccionario por categoría con listas de tuplas
    (clave_de_orden, evidencia). Los sub-modulos (fce.py, diagnostico.py) deben
    llenar el detalle real usando el mapeo de categorías y la alineación ERRANT/
    humana correspondiente.
    """
    from collections import defaultdict

    if rangos is None:
        # segmentación simple por oraciones (punto seguido de espacio)
        import re as _re
        lineas = [(m.start(), m.end()) for m in _re.finditer(r"[^\n]+", texto) if m.group().strip()]
        # Usar spaCy en inglés para rangos de oración (compat con FCE)
        import spacy
        nlp = spacy.blank("en")
        rangos: List[Tuple[int, int]] = []
        for (ini, _fin), doc in zip(lineas, nlp.pipe(texto[a:b] for a, b in lineas)):  # type: ignore
            for s in doc.sents:
                if s.text.strip():
                    rangos.append((ini + s.start_char, ini + s.end_char))

    por_oracion: dict[int, List[Edit]] = defaultdict(list)
    for e in edits:
        # encontrar la oración que contiene el edit
        elegido = None
        for idx, (ini, fin) in enumerate(rangos):
            if ini <= e.inicio and e.fin <= fin:
                elegido = idx
                break
        if elegido is not None:
            por_oracion[elegido].append(e)

    salida: dict[str, List[Tuple[Tuple, Optional[object]]]] = defaultdict(list)
    for i, eds in por_oracion.items():
        ini, fin = rangos[i]
        original = texto[ini:fin]
        # placeholder: la evidencia real requiere alineación con ERRANT o FCE
        salida["__placeholder__"].append((i, None))  # type: ignore
    return salida  # type: ignore