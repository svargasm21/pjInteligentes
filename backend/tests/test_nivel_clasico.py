import numpy as np
import pandas as pd

from gapwise import NIVELES
from gapwise.servicios.nivel import clasico, metricas
from gapwise.servicios.nivel.datos import COLUMNAS_RASGOS


def _df_sintetico(n_por_nivel=30, semilla=0):
    rng = np.random.default_rng(semilla)
    filas = []
    vocab = ["cat", "dog", "house", "analysis", "notwithstanding", "paradigm", "ubiquitous", "school"]
    for i, nivel in enumerate(NIVELES):
        for j in range(n_por_nivel):
            palabras = rng.choice(vocab[: 3 + i], size=5 + 3 * i)
            fila = {"text": " ".join(palabras), "cefr_level_clean": nivel, "source_name": "s"}
            for k, c in enumerate(COLUMNAS_RASGOS):
                fila[c] = i + rng.normal(0, 0.3) + k * 0.01
            fila["split"] = ("train", "train", "train", "validation", "test")[j % 5]
            filas.append(fila)
    return pd.DataFrame(filas)


def test_rasgos_logreg_aprende_y_reporta_todas_las_particiones():
    df = _df_sintetico()
    r = clasico.entrenar_modelo(df, "rasgos_logreg")
    assert set(r.metricas) == {"train", "validation", "test"}  # sin test_externo en estos datos
    assert r.metricas["test"]["exactitud"] > 0.8
    assert len(r.busqueda) == len(clasico.MODELOS["rasgos_logreg"][1])


def test_mayoritaria_y_tabla():
    df = _df_sintetico()
    mods = clasico.entrenar_lineas_base(df, ["mayoritaria", "rasgos_logreg"], verbose=False)
    tabla = metricas.tabla_resumen(clasico.a_resultados(mods), "exactitud", ["train", "validation", "test"])
    assert list(tabla.columns) == ["train", "validation", "test"]
    assert tabla.loc["mayoritaria", "test"] < tabla.loc["rasgos_logreg", "test"]
