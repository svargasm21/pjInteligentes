"""Lineas base clasicas del clasificador de nivel (semana 5 del curso).

Modelos:
- mayoritaria: predice siempre el nivel mas frecuente en train.
- rasgos_logreg: regresion logistica sobre los 13 rasgos escritos a mano del compañero.
  Es "la linea base importante" de la propuesta: si el transformer no le gana, los rasgos
  simples bastan.
- rasgos_gboost: gradient boosting (HistGradientBoosting) sobre los mismos rasgos.
- tfidf_logreg: TF-IDF de palabras (1-2 gramas) + regresion logistica.
- hibrido_logreg: TF-IDF + rasgos estandarizados + regresion logistica.

Cada modelo se entrena SOLO con train. Sus hiperparametros se eligen por QWK en validation
(una rejilla pequeña). Test y test_externo se miden una sola vez con el modelo elegido.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from gapwise.servicios.nivel import metricas
from gapwise.servicios.nivel.datos import COLUMNAS_RASGOS, SPLITS, niveles_a_indices

COLUMNAS_X = ["text", *COLUMNAS_RASGOS]


def _tfidf() -> TfidfVectorizer:
    return TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_features=50_000)


def _rasgos() -> Pipeline:
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler())


def _logreg(C: float) -> LogisticRegression:
    return LogisticRegression(C=C, max_iter=3000, class_weight="balanced")


def _mayoritaria(**_):
    return Pipeline([("sel", ColumnTransformer([("r", "passthrough", COLUMNAS_RASGOS)])),
                     ("clf", DummyClassifier(strategy="most_frequent"))])


def _rasgos_logreg(C: float):
    return Pipeline([("sel", ColumnTransformer([("r", _rasgos(), COLUMNAS_RASGOS)])), ("clf", _logreg(C))])


def _rasgos_gboost(learning_rate: float, max_leaf_nodes: int, semilla: int = 42):
    clf = HistGradientBoostingClassifier(
        learning_rate=learning_rate, max_leaf_nodes=max_leaf_nodes, max_iter=300, l2_regularization=1.0,
        class_weight="balanced", random_state=semilla,
    )
    return Pipeline([("sel", ColumnTransformer([("r", "passthrough", COLUMNAS_RASGOS)])), ("clf", clf)])


def _tfidf_logreg(C: float):
    return Pipeline([("sel", ColumnTransformer([("t", _tfidf(), "text")])), ("clf", _logreg(C))])


def _hibrido_logreg(C: float):
    return Pipeline([
        ("sel", ColumnTransformer([("t", _tfidf(), "text"), ("r", _rasgos(), COLUMNAS_RASGOS)])),
        ("clf", _logreg(C)),
    ])


# nombre -> (constructor, rejilla de hiperparametros)
MODELOS: dict[str, tuple[Callable, list[dict]]] = {
    "mayoritaria": (_mayoritaria, [{}]),
    "rasgos_logreg": (_rasgos_logreg, [{"C": c} for c in (0.1, 1.0, 10.0)]),
    "rasgos_gboost": (_rasgos_gboost, [{"learning_rate": lr, "max_leaf_nodes": h} for lr in (0.05, 0.1) for h in (15, 31)]),
    "tfidf_logreg": (_tfidf_logreg, [{"C": c} for c in (1.0, 4.0, 16.0)]),
    "hibrido_logreg": (_hibrido_logreg, [{"C": c} for c in (1.0, 4.0, 16.0)]),
}


@dataclass
class ResultadoModelo:
    nombre: str
    params: dict
    modelo: object
    predicciones: dict[str, np.ndarray] = field(default_factory=dict)
    metricas: dict[str, dict] = field(default_factory=dict)
    busqueda: list[dict] = field(default_factory=list)
    segundos: float = 0.0


def _xy(df: pd.DataFrame, split: str, columnas=None):
    parte = df[df["split"] == split]
    return parte[columnas or COLUMNAS_X], niveles_a_indices(parte["cefr_level_clean"])


def entrenar_modelo(
    df: pd.DataFrame, nombre: str, splits=SPLITS, modelos=None, columnas=None
) -> ResultadoModelo:
    """Entrena un modelo con train, elige hiperparámetros por QWK en validation y mide todas las particiones.

    `modelos` y `columnas` permiten reutilizar el mismo procedimiento con otro catálogo (el multilingüe);
    por defecto se usan los del inglés.
    """
    constructor, rejilla = (modelos or MODELOS)[nombre]
    X_tr, y_tr = _xy(df, "train", columnas)
    X_va, y_va = _xy(df, "validation", columnas)
    inicio = time.time()
    mejor, mejor_qwk, busqueda = None, -np.inf, []
    for params in rejilla:
        modelo = constructor(**params).fit(X_tr, y_tr)
        q = metricas.qwk(y_va, modelo.predict(X_va))
        q = -1.0 if np.isnan(q) else q
        busqueda.append({**params, "qwk_validation": round(q, 4)})
        if q > mejor_qwk:
            mejor, mejor_qwk, mejor_params = modelo, q, params
    res = ResultadoModelo(nombre, mejor_params, mejor, busqueda=busqueda)
    for split in splits:
        X, y = _xy(df, split, columnas)
        if len(y) == 0:
            continue
        p = mejor.predict(X)
        res.predicciones[split] = p
        res.metricas[split] = metricas.calcular(y, p)
    res.segundos = round(time.time() - inicio, 1)
    return res


def entrenar_lineas_base(
    df: pd.DataFrame, nombres=None, verbose: bool = True, modelos=None, columnas=None
) -> dict[str, ResultadoModelo]:
    resultados = {}
    for nombre in nombres or (modelos or MODELOS):
        r = entrenar_modelo(df, nombre, modelos=modelos, columnas=columnas)
        resultados[nombre] = r
        if verbose:
            print(f"{nombre:16s} {r.segundos:6.1f} s  params={r.params}  "
                  f"QWK val={100 * r.metricas['validation']['qwk']:.1f}")
    return resultados


def a_resultados(modelos: dict[str, ResultadoModelo]) -> dict[tuple[str, str], dict]:
    """Formato que esperan metricas.tabla_porcentajes / tabla_resumen."""
    return {(n, s): m for n, r in modelos.items() for s, m in r.metricas.items()}
