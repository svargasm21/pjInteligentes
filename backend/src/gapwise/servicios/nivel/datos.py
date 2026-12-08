"""Datos del clasificador de nivel: limpieza y particion sin fugas.

Parte del CSV consolidado del compañero (`dataframe_CEFR_consolidated.csv`, 8.316 textos de
6 fuentes con 13 rasgos ya calculados) y produce una columna `split` con cuatro valores:

- train / validation / test: para entrenar, elegir el modelo y medir una sola vez al final.
- test_externo: una fuente completa de aprendices (ICLE) que nunca se ve al entrenar, como
  pide la propuesta ("una fuente completa de aprendices queda fuera del entrenamiento").

Reglas contra fugas (semana 4 del curso):
1. Textos repetidos (misma version normalizada) se dejan una sola vez; si las copias tienen
   niveles distintos se descartan todas, porque no sabemos cual es el correcto.
2. FCE se parte por candidato con la particion oficial del corpus (train / dev / test), asi
   las dos respuestas de una misma persona caen siempre en el mismo lado.
3. El resto de fuentes se parte 70/15/15 estratificado por fuente y nivel, para que cada
   fuente y cada nivel aparezcan en las tres particiones en la misma proporcion.
"""

from __future__ import annotations

import hashlib
import pathlib
import re
import warnings

import numpy as np
import pandas as pd

from gapwise import NIVELES

SPLITS = ("train", "validation", "test", "test_externo")

COLUMNAS_RASGOS = [
    "mattr",
    "avg_cefr_level",
    "avg_word_frequency",
    "avg_concreteness",
    "lexical_density",
    "mean_sentence_length",
    "parse_tree_height",
    "avg_dependency_distance",
    "pos_entropy",
    "suffix_diversity",
    "flesch_kincaid_grade",
    "flesch_reading_ease",
    "log_word_count",
]

FUENTE_FCE = "cambridge_clc_fce"
FUENTE_EXTERNA = "icle500_en"
_SPLIT_OFICIAL_FCE = {"train": "train", "dev": "validation", "test": "test"}


def clave_texto(texto: str) -> str:
    """Version normalizada para detectar duplicados: minusculas y espacios colapsados."""
    return re.sub(r"\s+", " ", str(texto).lower()).strip()


def cargar_csv(ruta: pathlib.Path | None = None) -> pd.DataFrame:
    from gapwise.infraestructura.entorno import ruta_datos

    ruta = ruta or ruta_datos() / "dataframe_CEFR_consolidated.csv"
    df = pd.read_csv(ruta)
    faltan = {"source_name", "text", "cefr_level_clean", *COLUMNAS_RASGOS} - set(df.columns)
    if faltan:
        raise ValueError(f"Al CSV le faltan columnas: {sorted(faltan)}")
    return df


def limpiar(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Quita textos vacios, niveles invalidos y duplicados. Devuelve (df, informe)."""
    informe = {"filas_iniciales": len(df)}
    df = df.copy()
    df = df[df["text"].astype(str).str.strip().ne("")]
    df = df[df["cefr_level_clean"].isin(NIVELES)]
    informe["filas_validas"] = len(df)

    df["clave"] = df["text"].map(clave_texto)
    niveles_por_clave = df.groupby("clave")["cefr_level_clean"].nunique()
    conflicto = niveles_por_clave[niveles_por_clave > 1].index
    informe["textos_en_conflicto"] = len(conflicto)
    informe["filas_en_conflicto"] = int(df["clave"].isin(conflicto).sum())
    df = df[~df["clave"].isin(conflicto)]

    antes = len(df)
    df = df.drop_duplicates("clave", keep="first")
    informe["filas_duplicadas_eliminadas"] = antes - len(df)
    informe["filas_finales"] = len(df)
    return df.reset_index(drop=True), informe


def mapa_fce(base: pathlib.Path | None = None) -> dict[str, tuple[str, str]]:
    """clave_texto -> (split oficial, id de candidato) leyendo los archivos de FCE."""
    from gapwise.servicios.debilidades import fce

    mapa: dict[str, tuple[str, str]] = {}
    for split in ("train", "dev", "test"):
        for r in fce.leer_split(split, base):
            mapa[clave_texto(r.texto)] = (split, r.id)
    return mapa


def _asignar_estratificado(
    indices: np.ndarray, proporciones: tuple[float, float, float], rng: np.random.Generator
) -> list[str]:
    n = len(indices)
    n_val = int(round(n * proporciones[1]))
    n_test = int(round(n * proporciones[2]))
    if n >= 3:  # que cada estrato aporte al menos un texto a validation y test
        n_val, n_test = max(n_val, 1), max(n_test, 1)
    n_val, n_test = min(n_val, n), min(n_test, max(n - n_val, 0))
    etiquetas = ["validation"] * n_val + ["test"] * n_test + ["train"] * (n - n_val - n_test)
    rng.shuffle(etiquetas)
    return etiquetas


def particionar(
    df: pd.DataFrame,
    *,
    fuente_externa: str | None = FUENTE_EXTERNA,
    proporciones: tuple[float, float, float] = (0.70, 0.15, 0.15),
    semilla: int = 42,
    mapa_fce_: dict[str, tuple[str, str]] | None = None,
) -> pd.DataFrame:
    """Agrega las columnas `split` y `grupo` (autor/texto) a un df ya limpio."""
    if abs(sum(proporciones) - 1) > 1e-9:
        raise ValueError("Las proporciones deben sumar 1")
    df = df.copy()
    if "clave" not in df:
        df["clave"] = df["text"].map(clave_texto)
    df["split"] = None
    df["grupo"] = df["clave"].map(lambda c: "t-" + hashlib.md5(c.encode()).hexdigest()[:12])

    # 1. Fuente externa completa.
    if fuente_externa:
        df.loc[df["source_name"] == fuente_externa, "split"] = "test_externo"

    # 2. FCE con la particion oficial por candidato.
    es_fce = df["source_name"] == FUENTE_FCE
    if es_fce.any():
        if mapa_fce_ is None:
            try:
                mapa_fce_ = mapa_fce()
            except FileNotFoundError:
                mapa_fce_ = {}
        cruces = df.loc[es_fce, "clave"].map(mapa_fce_)
        con_cruce = cruces.notna()
        if (~con_cruce).any():
            warnings.warn(
                f"{int((~con_cruce).sum())} textos de FCE no se encontraron en la partición oficial; "
                "se parten como el resto de fuentes (posible fuga por autor).",
                stacklevel=2,
            )
        idx = cruces[con_cruce].index
        df.loc[idx, "split"] = cruces[con_cruce].map(lambda x: _SPLIT_OFICIAL_FCE[x[0]])
        df.loc[idx, "grupo"] = cruces[con_cruce].map(lambda x: "fce-" + x[1])

    # 3. Resto: estratificado por fuente y nivel.
    rng = np.random.default_rng(semilla)
    pendientes = df[df["split"].isna()]
    for _clave, bloque in pendientes.groupby(["source_name", "cefr_level_clean"], sort=True):
        df.loc[bloque.index, "split"] = _asignar_estratificado(bloque.index.to_numpy(), proporciones, rng)
    return df


def verificar_sin_fugas(df: pd.DataFrame) -> None:
    """Lanza AssertionError si un texto o un autor aparece en mas de una particion."""
    por_clave = df.groupby("clave")["split"].nunique()
    assert (por_clave <= 1).all(), f"{int((por_clave > 1).sum())} textos aparecen en más de una partición"
    por_grupo = df.groupby("grupo")["split"].nunique()
    assert (por_grupo <= 1).all(), f"{int((por_grupo > 1).sum())} autores aparecen en más de una partición"
    assert df["split"].isin(SPLITS).all(), "hay filas sin partición"


def preparar(
    ruta_csv: pathlib.Path | None = None, **kwargs
) -> tuple[pd.DataFrame, dict]:
    """Carga, limpia, parte y verifica. Devuelve (df, informe de limpieza)."""
    df, informe = limpiar(cargar_csv(ruta_csv))
    df = particionar(df, **kwargs)
    verificar_sin_fugas(df)
    return df, informe


def resumen_particion(df: pd.DataFrame) -> pd.DataFrame:
    """Conteo por particion y nivel, con el total y el % de cada particion."""
    tabla = pd.crosstab(df["split"], df["cefr_level_clean"]).reindex(index=list(SPLITS), columns=list(NIVELES), fill_value=0)
    tabla["total"] = tabla.sum(axis=1)
    tabla["% del total"] = (100 * tabla["total"] / tabla["total"].sum()).round(1)
    return tabla


def niveles_a_indices(niveles) -> np.ndarray:
    return np.array([NIVELES.index(n) for n in niveles])
