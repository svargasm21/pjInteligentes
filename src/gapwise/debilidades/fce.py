"""Perfiles de debilidad a partir del corpus CLC FCE v1.1 (anotacion humana).

Formato de cada respuesta (JSON Lines): id, q, session, l1, age, score, score-old-scale,
text, edits = [[anotador, [[inicio, fin, correccion, tipo], ...]]].

- Los offsets son de caracteres sobre `text` (el texto original, con errores).
- correccion == ""   -> borrar el fragmento.
- correccion is None -> el anotador marco el error sin proponer correccion; se deja
  el original y no cuenta como evidencia.
- Tipos compuestos "FV(RV)" se asignan por su codigo externo.

El corpus tiene licencia no comercial: no se copia al repositorio.
"""

from __future__ import annotations

import json
import pathlib
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable, Iterator

from gapwise import NIVELES
from gapwise.contratos import Debilidad, Evidencia, PerfilDebilidades
from gapwise.debilidades.categorias import CATEGORIAS, EXCLUIDAS_POR_DEFECTO, categoria_fce
from gapwise.debilidades.evidencias import Edit as BaseEdit
from gapwise.entorno import ruta_datos

CARPETA_FCE = "_fce-released-dataset-1.1"
_PALABRA = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


@dataclass(frozen=True)
class Edit(BaseEdit):
    """Editor de ediciones que extiende la edición base y añade el mapeo FCE."""

    @property
    def categoria(self) -> str | None:
        return categoria_fce(self.tipo)


@dataclass
class RespuestaFCE:
    id: str
    q: str
    session: str
    texto: str
    edits: list[Edit]
    score_old_scale: str | None = None
    score: int | None = None
    l1: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def id_respuesta(self) -> str:
        return f"{self.id}-{self.q}"


# --------------------------------------------------------------------- Lectura


def carpeta_fce(base: pathlib.Path | None = None) -> pathlib.Path:
    base = base or ruta_datos()
    candidata = base / CARPETA_FCE
    return candidata if candidata.exists() else base


def _archivo(split: str, base: pathlib.Path | None = None) -> pathlib.Path:
    carpeta = carpeta_fce(base)
    encontrados = sorted(carpeta.glob(f"{split}*.json"))
    if not encontrados:
        raise FileNotFoundError(
            f"No encontré '{split}*.json' en {carpeta}. Define GAPWISE_DATOS o sube los datos."
        )
    return encontrados[0]


def _limpiar(texto: str) -> str:
    texto = unicodedata.normalize("NFKC", texto)
    return re.sub(r"\s+", " ", texto).strip()


def parsear_respuesta(registro: dict) -> RespuestaFCE:
    edits: list[Edit] = []
    for _anotador, lista in registro.get("edits") or []:
        for inicio, fin, correccion, tipo in lista:
            edits.append(Edit(int(inicio), int(fin), correccion, str(tipo)))
    return RespuestaFCE(
        id=registro["id"],
        q=str(registro["q"]),
        session=registro.get("session", ""),
        texto=registro["text"],
        edits=edits,
        score_old_scale=registro.get("score-old-scale"),
        score=registro.get("score"),
        l1=registro.get("l1"),
    )


def leer_split(split: str, base: pathlib.Path | None = None) -> list[RespuestaFCE]:
    """split en {'train', 'dev', 'test'} (particion oficial por candidato)."""
    ruta = _archivo(split, base)
    with open(ruta, encoding="utf-8") as f:
        return [parsear_respuesta(json.loads(linea)) for linea in f if linea.strip()]


def leer_preguntas(base: pathlib.Path | None = None) -> dict[tuple[str, str], dict]:
    ruta = _archivo("questions", base)
    preguntas: dict[tuple[str, str], dict] = {}
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                p = json.loads(linea)
                preguntas[(p["session"], str(p["q"]))] = p
    return preguntas


def tema_de_pregunta(pregunta: dict | None, max_car: int = 220) -> str | None:
    """Primera oracion de la consigna, como tema corto para el prompt."""
    if not pregunta:
        return None
    texto = _limpiar(pregunta.get("text", ""))
    primera = re.split(r"(?<=[.!?])\s", texto, maxsplit=1)[0]
    genero = pregunta.get("genre")
    tema = primera[:max_car]
    return f"{genero}: {tema}" if genero else tema


# --------------------------------------------------------------- Aplicar edits


def aplicar_edits(texto: str, edits: Iterable[Edit]) -> str:
    """Aplica los edits sobre `texto` de izquierda a derecha.

    Se ignoran los edits sin correccion (None) y los que se solapan con uno ya aplicado
    (ocurre con errores anidados que el JSON aplana).
    """
    orden = sorted(
        (e for e in edits if e.correccion is not None),
        key=lambda e: (e.inicio, e.fin),
    )
    partes: list[str] = []
    cursor = 0
    for e in orden:
        if e.inicio < cursor:
            continue
        partes.append(texto[cursor : e.inicio])
        partes.append(e.correccion or "")
        cursor = e.fin
    partes.append(texto[cursor:])
    return "".join(partes)


def contar_palabras(texto: str) -> int:
    return len(_PALABRA.findall(texto))


def nivel_por_banda(score_old_scale: str | None) -> str | None:
    """Mismo mapeo de bandas que usa el notebook del compañero (map_cefr_score).

    Advertencia: FCE es un examen B2 y la banda 3 (aprobado) queda como B1; nunca
    produce C2. Se mantiene para ser consistentes con el CSV consolidado.
    """
    if score_old_scale is None:
        return None
    limpio = re.sub(r"[A-Za-z]", "", str(score_old_scale)).strip()
    if not limpio:
        return None
    s = float(limpio)
    if s < 2.0:
        return "A1"
    if s < 3.0:
        return "A2"
    if s < 4.0:
        return "B1"
    if s < 5.0:
        return "B2"
    if s < 6.0:
        return "C1"
    return "C2"


def siguiente_nivel(nivel: str) -> str:
    i = NIVELES.index(nivel)
    return NIVELES[min(i + 1, len(NIVELES) - 1)]


# ----------------------------------------------------------------- Evidencias


def _rangos_oraciones(texto: str) -> list[tuple[int, int]]:
    from gapwise.nlp import oraciones

    return oraciones(texto)


def _oracion_de(rangos: list[tuple[int, int]], e: Edit) -> int | None:
    for i, (ini, fin) in enumerate(rangos):
        # El edit debe quedar completo dentro de la oracion (una insercion al final cuenta).
        if ini <= e.inicio and e.fin <= fin:
            return i
    return None


def _relativo(e: Edit, desplazamiento: int) -> Edit:
    return Edit(e.inicio - desplazamiento, e.fin - desplazamiento, e.correccion, e.tipo)


def evidencias_por_categoria(
    resp: RespuestaFCE, rangos: list[tuple[int, int]] | None = None
) -> dict[str, list[tuple[tuple, Evidencia]]]:
    """Para cada categoria, lista de (clave_de_orden, Evidencia)."""
    rangos = rangos if rangos is not None else _rangos_oraciones(resp.texto)
    por_oracion: dict[int, list[Edit]] = defaultdict(list)
    for e in resp.edits:
        i = _oracion_de(rangos, e)
        if i is not None:
            por_oracion[i].append(e)

    salida: dict[str, list[tuple[tuple, Evidencia]]] = defaultdict(list)
    for i, edits in por_oracion.items():
        ini, fin = rangos[i]
        original = resp.texto[ini:fin]
        rel = [_relativo(e, ini) for e in edits]
        corregida = aplicar_edits(original, rel)
        tiene_nulos = any(e.correccion is None for e in rel)
        n_palabras = contar_palabras(original)
        for e in rel:
            cat = e.categoria
            if cat is None or e.correccion is None:
                continue
            otros = [x for x in rel if x is not e]
            con_error = aplicar_edits(original, otros)
            if _limpiar(con_error) == _limpiar(corregida):
                continue  # el edit quedo tapado por un solapamiento
            ev = Evidencia(
                oracion_original=_limpiar(original),
                oracion_con_error=_limpiar(con_error),
                oracion_corregida=_limpiar(corregida),
                fragmento=original[e.inicio : e.fin],
                correccion=e.correccion,
                codigo=e.tipo,
            )
            # Preferimos oraciones sin errores sin corregir, ni muy largas ni muy cortas,
            # y con pocos errores en total.
            clave = (tiene_nulos, not (5 <= n_palabras <= 35), len(rel), n_palabras)
            salida[cat].append((clave, ev))
    return salida


# --------------------------------------------------------------------- Perfil


def perfil_desde_respuesta(
    resp: RespuestaFCE,
    preguntas: dict[tuple[str, str], dict] | None = None,
    max_debilidades: int = 3,
    min_errores: int = 2,
    max_evidencias: int = 3,
    excluir: Iterable[str] = EXCLUIDAS_POR_DEFECTO,
) -> PerfilDebilidades | None:
    """Construye el perfil de una respuesta. Devuelve None si no hay nivel."""
    nivel = nivel_por_banda(resp.score_old_scale)
    if nivel is None:
        return None
    excluir = set(excluir)
    n_palabras = contar_palabras(resp.texto)

    conteo: dict[str, int] = defaultdict(int)
    for e in resp.edits:
        cat = e.categoria
        if cat is not None and cat not in excluir:
            conteo[cat] += 1

    rangos = _rangos_oraciones(resp.texto)
    evidencias = evidencias_por_categoria(resp, rangos)

    candidatas = [c for c, n in conteo.items() if n >= min_errores]
    candidatas.sort(key=lambda c: (-conteo[c], CATEGORIAS.index(c)))

    debilidades = []
    for cat in candidatas[:max_debilidades]:
        evs = [ev for _clave, ev in sorted(evidencias.get(cat, []), key=lambda x: x[0])]
        vistas: set[str] = set()
        unicas = []
        for ev in evs:
            if ev.oracion_con_error not in vistas:
                vistas.add(ev.oracion_con_error)
                unicas.append(ev)
        debilidades.append(
            Debilidad(
                categoria=cat,
                conteo=conteo[cat],
                por_100_palabras=round(100 * conteo[cat] / max(n_palabras, 1), 2),
                evidencias=unicas[:max_evidencias],
            )
        )

    frases = [
        _limpiar(resp.texto[a:b])
        for a, b in rangos
        if 6 <= contar_palabras(resp.texto[a:b]) <= 30
    ][:5]

    pregunta = (preguntas or {}).get((resp.session, resp.q))
    return PerfilDebilidades(
        id=f"fce-{resp.id_respuesta}",
        nivel_estimado=nivel,
        nivel_objetivo=siguiente_nivel(nivel),
        debilidades=debilidades,
        frases_del_usuario=frases,
        tema=tema_de_pregunta(pregunta),
        fuente="fce",
        num_palabras=n_palabras,
    )


def perfiles_de_split(
    split: str, base: pathlib.Path | None = None, **kwargs
) -> Iterator[PerfilDebilidades]:
    preguntas = leer_preguntas(base)
    for resp in leer_split(split, base):
        perfil = perfil_desde_respuesta(resp, preguntas, **kwargs)
        if perfil is not None and perfil.debilidades:
            yield perfil


def guardar_perfiles(perfiles: Iterable[PerfilDebilidades], ruta: pathlib.Path) -> int:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(ruta, "w", encoding="utf-8") as f:
        for p in perfiles:
            f.write(p.model_dump_json() + "\n")
            n += 1
    return n


def cargar_perfiles(ruta: pathlib.Path) -> list[PerfilDebilidades]:
    with open(ruta, encoding="utf-8") as f:
        return [PerfilDebilidades.model_validate_json(l) for l in f if l.strip()]
