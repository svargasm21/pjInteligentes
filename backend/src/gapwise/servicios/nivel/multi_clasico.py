"""Líneas base clásicas multilingües (semana 5 del curso).

Los 13 rasgos del compañero dependen del inglés (lista de vocabulario por nivel de `cefrpy`, frecuencias
de `wordfreq` en inglés, spaCy en inglés). Aquí se usan rasgos que no dependen del idioma, calculados con
expresiones regulares, y el idioma como variable categórica:

- log_palabras: largo del texto (logaritmo del número de palabras)
- long_media_palabra, prop_palabras_largas (7 letras o más)
- long_media_oracion
- mattr: diversidad léxica (type-token ratio con ventana móvil de 50 palabras)
- comas_por_palabra, signos_por_palabra, prop_mayusculas

Modelos (todos los de la semana 5): mayoritaria, rasgos_knn (k vecinos), caracteres_nb (Naïve Bayes),
rasgos_logreg (regresión logística), rasgos_gboost (árboles con gradient boosting) y caracteres_logreg.
Los de "caracteres" usan n-gramas de caracteres de 2 a 4, que funcionan en cualquier idioma sin
tokenizador. Se entrenan con train, los
hiperparámetros se eligen por QWK en validation y test se mide una sola vez (ver `clasico.py`).
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import ComplementNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from gapwise.servicios.nivel import clasico

RASGOS_MULTI = [
    "log_palabras",
    "long_media_palabra",
    "prop_palabras_largas",
    "long_media_oracion",
    "mattr",
    "comas_por_palabra",
    "signos_por_palabra",
    "prop_mayusculas",
]
COLUMNAS_MULTI = ["text", "lang", *RASGOS_MULTI]

_PALABRA = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
_ORACION = re.compile(r"[.!?…]+")
_SIGNOS = set(".,;:!?¿¡()\"'-–—«»")


def _mattr(minusculas: list[str], ventana: int = 50) -> float:
    n = len(minusculas)
    if n == 0:
        return 0.0
    if n <= ventana:
        return len(set(minusculas)) / n
    paso = max(1, (n - ventana) // 30)  # ~30 ventanas por texto: misma idea, mucho más rápido
    ttrs = [len(set(minusculas[i : i + ventana])) / ventana for i in range(0, n - ventana + 1, paso)]
    return float(np.mean(ttrs))


def extraer_rasgos(texto: str) -> dict[str, float]:
    palabras = _PALABRA.findall(texto)
    n = len(palabras)
    if n == 0:
        return {k: 0.0 for k in RASGOS_MULTI}
    longitudes = np.fromiter((len(p) for p in palabras), dtype=float, count=n)
    oraciones = [o for o in _ORACION.split(texto) if _PALABRA.search(o)]
    letras = [c for c in texto if c.isalpha()]
    return {
        "log_palabras": float(np.log(n)),
        "long_media_palabra": float(longitudes.mean()),
        "prop_palabras_largas": float((longitudes >= 7).mean()),
        "long_media_oracion": n / max(len(oraciones), 1),
        "mattr": _mattr([p.lower() for p in palabras]),
        "comas_por_palabra": texto.count(",") / n,
        "signos_por_palabra": sum(1 for c in texto if c in _SIGNOS) / n,
        "prop_mayusculas": sum(1 for c in letras if c.isupper()) / max(len(letras), 1),
    }


def agregar_rasgos(df: pd.DataFrame) -> pd.DataFrame:
    """Devuelve una copia de `df` con las columnas de RASGOS_MULTI."""
    rasgos = pd.DataFrame([extraer_rasgos(t) for t in df["text"]], index=df.index)
    return pd.concat([df.drop(columns=[c for c in RASGOS_MULTI if c in df], errors="ignore"), rasgos], axis=1)


# ------------------------------------------------------------------ Modelos


def _idioma():
    return OneHotEncoder(handle_unknown="ignore", sparse_output=False)


def _mayoritaria(**_):
    return Pipeline([
        ("sel", ColumnTransformer([("r", "passthrough", RASGOS_MULTI)])),
        ("clf", DummyClassifier(strategy="most_frequent")),
    ])


def _rasgos_logreg(C: float):
    pre = ColumnTransformer([("r", StandardScaler(), RASGOS_MULTI), ("l", _idioma(), ["lang"])])
    return Pipeline([("sel", pre), ("clf", LogisticRegression(C=C, max_iter=3000, class_weight="balanced"))])


def _rasgos_gboost(learning_rate: float, max_leaf_nodes: int, semilla: int = 42):
    pre = ColumnTransformer([("r", "passthrough", RASGOS_MULTI), ("l", _idioma(), ["lang"])])
    clf = HistGradientBoostingClassifier(
        learning_rate=learning_rate, max_leaf_nodes=max_leaf_nodes, max_iter=300, l2_regularization=1.0,
        class_weight="balanced", random_state=semilla,
    )
    return Pipeline([("sel", pre), ("clf", clf)])


def _caracteres_logreg(C: float):
    tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=3, max_features=80_000, sublinear_tf=True)
    pre = ColumnTransformer([("t", tfidf, "text")])
    return Pipeline([("sel", pre), ("clf", LogisticRegression(C=C, max_iter=3000, class_weight="balanced"))])


def _rasgos_knn(n_neighbors: int):
    pre = ColumnTransformer([("r", StandardScaler(), RASGOS_MULTI), ("l", _idioma(), ["lang"])])
    return Pipeline([("sel", pre), ("clf", KNeighborsClassifier(n_neighbors=n_neighbors, weights="distance"))])


def _caracteres_nb(alpha: float):
    # Naïve Bayes multinomial sobre conteos de n-gramas de caracteres (Complement NB tolera mejor
    # el desbalance de clases que el multinomial clásico).
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=3, max_features=80_000,
                          sublinear_tf=True, use_idf=False, norm=None)
    return Pipeline([("sel", ColumnTransformer([("t", vec, "text")])), ("clf", ComplementNB(alpha=alpha))])


MODELOS_MULTI = {
    "mayoritaria": (_mayoritaria, [{}]),
    "rasgos_knn": (_rasgos_knn, [{"n_neighbors": k} for k in (5, 15, 45)]),
    "caracteres_nb": (_caracteres_nb, [{"alpha": a} for a in (0.1, 0.5, 1.0)]),
    "rasgos_logreg": (_rasgos_logreg, [{"C": c} for c in (0.1, 1.0, 10.0)]),
    "rasgos_gboost": (_rasgos_gboost, [{"learning_rate": lr, "max_leaf_nodes": h} for lr in (0.05, 0.1) for h in (15, 31)]),
    "caracteres_logreg": (_caracteres_logreg, [{"C": c} for c in (1.0, 4.0)]),
}


def entrenar_lineas_base_multi(df: pd.DataFrame, nombres=None, verbose: bool = True):
    """df debe tener los rasgos (usar `agregar_rasgos` antes) y la columna `lang`."""
    return clasico.entrenar_lineas_base(
        df, nombres=nombres, verbose=verbose, modelos=MODELOS_MULTI, columnas=COLUMNAS_MULTI
    )


def validacion_cruzada(df: pd.DataFrame, nombre: str, params: dict, k: int = 5, semilla: int = 42) -> dict:
    """QWK con validación cruzada de k pliegues sobre train (semana 6).

    Los pliegues se arman por grupo (`grupo`: el candidato en FCE, el texto en el resto) y estratificados
    por nivel, para que la misma persona no quede a ambos lados de un pliegue. Sirve para ver cuánto varía
    la métrica entre particiones; la selección del modelo se sigue haciendo con validation.
    """
    from gapwise.servicios.nivel import metricas
    from gapwise.servicios.nivel.datos import niveles_a_indices

    tr = df[df["split"] == "train"].reset_index(drop=True)
    X, y, g = tr[COLUMNAS_MULTI], niveles_a_indices(tr["cefr_level_clean"]), tr["grupo"].to_numpy()
    constructor, _ = MODELOS_MULTI[nombre]
    qwks = []
    for idx_tr, idx_va in StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=semilla).split(X, y, g):
        modelo = constructor(**params).fit(X.iloc[idx_tr], y[idx_tr])
        qwks.append(metricas.qwk(y[idx_va], modelo.predict(X.iloc[idx_va])))
    qwks = np.asarray(qwks)
    return {"modelo": nombre, "params": params, "k": k, "qwk_pliegues": qwks.round(4).tolist(),
            "qwk_media": float(qwks.mean()), "qwk_desv": float(qwks.std(ddof=1))}
