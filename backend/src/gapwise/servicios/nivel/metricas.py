"""Metricas del clasificador de nivel (semana 6 del curso), reportadas en %.

- exactitud: % de textos con el nivel exacto.
- exactitud_adyacente: % con el nivel exacto o el vecino (A2 por B1 cuenta; A2 por B2 no).
- f1_macro: promedio del F1 de los 6 niveles, sin ponderar; castiga ignorar A1 o C2.
- qwk: kappa cuadratico ponderado. Equivocarse por dos niveles cuesta 4 veces mas que por
  uno. Es la metrica principal de la propuesta. Se reporta x100 para leerlo junto al resto.

Las niveles se manejan como enteros 0..5 (A1..C2).
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix, f1_score

from gapwise import NIVELES

_ETIQUETAS = list(range(len(NIVELES)))
NOMBRES = {
    "exactitud": "Exactitud %",
    "exactitud_adyacente": "Exactitud ±1 %",
    "f1_macro": "F1 macro %",
    "qwk": "QWK ×100",
}


def exactitud(y, p) -> float:
    return float(np.mean(np.asarray(y) == np.asarray(p)))


def exactitud_adyacente(y, p) -> float:
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(p)) <= 1))


def f1_macro(y, p) -> float:
    # Solo sobre los niveles presentes en y o p, para no inventar ceros de clases ausentes.
    presentes = sorted(set(np.asarray(y).tolist()) | set(np.asarray(p).tolist()))
    return float(f1_score(y, p, labels=presentes, average="macro", zero_division=0))


def qwk(y, p) -> float:
    y, p = np.asarray(y), np.asarray(p)
    if len(set(y.tolist()) | set(p.tolist())) < 2:
        return float("nan")
    return float(cohen_kappa_score(y, p, labels=_ETIQUETAS, weights="quadratic"))


FUNCIONES: dict[str, Callable] = {
    "exactitud": exactitud,
    "exactitud_adyacente": exactitud_adyacente,
    "f1_macro": f1_macro,
    "qwk": qwk,
}


def calcular(y, p) -> dict[str, float]:
    """Todas las metricas como fraccion (0-1) mas el tamaño de la muestra."""
    salida = {nombre: f(y, p) for nombre, f in FUNCIONES.items()}
    salida["n"] = int(len(y))
    return salida


def intervalo_bootstrap(
    y, p, metrica: str = "qwk", n_remuestras: int = 1000, alfa: float = 0.05, semilla: int = 0
) -> tuple[float, float]:
    """Intervalo de confianza por remuestreo de textos (percentiles)."""
    y, p = np.asarray(y), np.asarray(p)
    f = FUNCIONES[metrica]
    rng = np.random.default_rng(semilla)
    valores = []
    for _ in range(n_remuestras):
        idx = rng.integers(0, len(y), len(y))
        v = f(y[idx], p[idx])
        if not np.isnan(v):
            valores.append(v)
    lo, hi = np.percentile(valores, [100 * alfa / 2, 100 * (1 - alfa / 2)])
    return float(lo), float(hi)


def diferencia_bootstrap(
    y, p_a, p_b, metrica: str = "qwk", n_remuestras: int = 2000, alfa: float = 0.05, semilla: int = 0
) -> dict[str, float]:
    """Diferencia pareada metrica(A) - metrica(B) sobre los mismos textos, con su intervalo.

    Si el intervalo no incluye 0, la diferencia no se explica por el azar del muestreo de
    textos (al nivel 1 - alfa). `p_valor` es la fraccion de remuestras donde A no supera a B.
    """
    y, p_a, p_b = np.asarray(y), np.asarray(p_a), np.asarray(p_b)
    f = FUNCIONES[metrica]
    rng = np.random.default_rng(semilla)
    difs = []
    for _ in range(n_remuestras):
        idx = rng.integers(0, len(y), len(y))
        d = f(y[idx], p_a[idx]) - f(y[idx], p_b[idx])
        if not np.isnan(d):
            difs.append(d)
    difs = np.asarray(difs)
    lo, hi = np.percentile(difs, [100 * alfa / 2, 100 * (1 - alfa / 2)])
    return {
        "diferencia": float(f(y, p_a) - f(y, p_b)),
        "ic_bajo": float(lo),
        "ic_alto": float(hi),
        "p_valor": float(np.mean(difs <= 0)),
    }


def tabla_porcentajes(resultados: dict[tuple[str, str], dict], splits=None) -> pd.DataFrame:
    """resultados[(modelo, split)] = calcular(...). Devuelve una tabla en % (modelo x metrica/split)."""
    filas = []
    for (modelo, split), m in resultados.items():
        fila = {"modelo": modelo, "split": split, "n": m["n"]}
        fila.update({NOMBRES[k]: round(100 * m[k], 1) for k in FUNCIONES})
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    if splits:
        tabla["split"] = pd.Categorical(tabla["split"], categories=list(splits), ordered=True)
    return tabla.sort_values(["modelo", "split"]).reset_index(drop=True)


def tabla_resumen(resultados: dict[tuple[str, str], dict], metrica: str = "exactitud", splits=None) -> pd.DataFrame:
    """Una metrica en %, con modelos en filas y particiones en columnas (Train / Validation / Test)."""
    t = tabla_porcentajes(resultados, splits)
    pivote = t.pivot(index="modelo", columns="split", values=NOMBRES[metrica])
    if splits:
        pivote = pivote[[s for s in splits if s in pivote.columns]]
    return pivote


def por_grupo(y, p, grupos) -> pd.DataFrame:
    """Metricas en % separadas por un grupo (por ejemplo la fuente de cada texto)."""
    y, p, grupos = np.asarray(y), np.asarray(p), np.asarray(grupos)
    filas = []
    for g in sorted(set(grupos.tolist())):
        m = grupos == g
        r = calcular(y[m], p[m])
        filas.append({"grupo": g, "n": r["n"], **{NOMBRES[k]: round(100 * r[k], 1) for k in FUNCIONES}})
    return pd.DataFrame(filas).set_index("grupo")


def matriz_confusion(y, p) -> pd.DataFrame:
    m = confusion_matrix(y, p, labels=_ETIQUETAS)
    return pd.DataFrame(m, index=[f"real {n}" for n in NIVELES], columns=[f"pred {n}" for n in NIVELES])
