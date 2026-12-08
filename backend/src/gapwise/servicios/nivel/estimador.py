"""Estimador de nivel MCER detras de una interfaz, para verificar el nivel de los ejercicios.

`EstimadorTfidf` es provisional (TF-IDF + regresion logistica sobre el CSV consolidado
del compañero). Para enchufar el modelo final basta con implementar `probabilidades`.
"""

from __future__ import annotations

import pathlib
from typing import Protocol, Sequence

import numpy as np

from gapwise import NIVELES


class EstimadorNivel(Protocol):
    nombre: str

    def probabilidades(self, textos: Sequence[str]) -> np.ndarray:
        """Matriz (n_textos, 6) con columnas en el orden de NIVELES (A1..C2)."""
        ...


def nivel_esperado(probs: np.ndarray) -> np.ndarray:
    """Suma de probabilidad por posicion del nivel: 0=A1 ... 5=C2."""
    probs = np.atleast_2d(probs)
    return probs @ np.arange(len(NIVELES))


def nivel_de_valor(valor: float) -> str:
    return NIVELES[int(np.clip(round(valor), 0, len(NIVELES) - 1))]


def verificar_nivel(
    estimador: EstimadorNivel, texto: str, nivel_objetivo: str, tolerancia: float = 1.0
) -> tuple[bool, float, str | None]:
    """(pasa, nivel_esperado, indicacion_para_el_prompt)."""
    valor = float(nivel_esperado(estimador.probabilidades([texto]))[0])
    objetivo = NIVELES.index(nivel_objetivo)
    diferencia = valor - objetivo
    if abs(diferencia) <= tolerancia:
        return True, valor, None
    if diferencia > 0:
        indicacion = (
            f"The previous exercises were too difficult (estimated {nivel_de_valor(valor)}). "
            f"Use simpler vocabulary and shorter sentences suitable for {nivel_objetivo}."
        )
    else:
        indicacion = (
            f"The previous exercises were too easy (estimated {nivel_de_valor(valor)}). "
            f"Use richer vocabulary and longer sentences suitable for {nivel_objetivo}."
        )
    return False, valor, indicacion


class EstimadorFijo:
    """Para pruebas: devuelve siempre las mismas probabilidades (o las de una funcion)."""

    def __init__(self, probs, nombre: str = "estimador-fijo"):
        self.nombre = nombre
        self._probs = probs

    def probabilidades(self, textos: Sequence[str]) -> np.ndarray:
        if callable(self._probs):
            return np.vstack([self._probs(t) for t in textos])
        return np.tile(np.asarray(self._probs, dtype=float), (len(textos), 1))


class EstimadorTfidf:
    nombre = "tfidf-logreg-provisional"

    def __init__(self, pipeline=None):
        self.pipeline = pipeline

    @staticmethod
    def _nuevo_pipeline():
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline

        return Pipeline(
            [
                ("tfidf", TfidfVectorizer(max_features=20000, ngram_range=(1, 2), sublinear_tf=True, min_df=2)),
                ("lr", LogisticRegression(max_iter=2000, class_weight="balanced", C=2.0)),
            ]
        )

    def entrenar(self, textos: Sequence[str], niveles: Sequence[str]) -> "EstimadorTfidf":
        self.pipeline = self._nuevo_pipeline()
        self.pipeline.fit(list(textos), list(niveles))
        return self

    def probabilidades(self, textos: Sequence[str]) -> np.ndarray:
        crudas = self.pipeline.predict_proba(list(textos))
        clases = list(self.pipeline.classes_)
        salida = np.zeros((len(textos), len(NIVELES)))
        for j, c in enumerate(clases):
            salida[:, NIVELES.index(c)] = crudas[:, j]
        return salida

    def guardar(self, ruta: pathlib.Path) -> None:
        import joblib

        ruta.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.pipeline, ruta)

    @classmethod
    def cargar(cls, ruta: pathlib.Path) -> "EstimadorTfidf":
        import joblib

        return cls(joblib.load(ruta))

    @classmethod
    def entrenar_o_cargar(cls, ruta_csv: pathlib.Path | None = None, ruta_modelo: pathlib.Path | None = None):
        """Entrena con el CSV consolidado solo si no existe el modelo guardado."""
        from gapwise.infraestructura.entorno import ruta_cache, ruta_datos

        ruta_modelo = ruta_modelo or ruta_cache() / "estimador_tfidf.joblib"
        if ruta_modelo.exists():
            return cls.cargar(ruta_modelo)
        import pandas as pd

        ruta_csv = ruta_csv or ruta_datos() / "dataframe_CEFR_consolidated.csv"
        df = pd.read_csv(ruta_csv, usecols=["text", "cefr_level_clean"]).dropna()
        df = df[df["cefr_level_clean"].isin(NIVELES)].drop_duplicates("text")
        est = cls().entrenar(df["text"].tolist(), df["cefr_level_clean"].tolist())
        est.guardar(ruta_modelo)
        return est
