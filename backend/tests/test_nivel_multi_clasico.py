import numpy as np
import pandas as pd
import pytest

from gapwise import NIVELES
from gapwise.servicios.nivel import metricas, multi_clasico as mc


def test_extraer_rasgos_en_varios_idiomas():
    en = mc.extraer_rasgos("I like my cat. It is big, and it is very friendly!")
    es = mc.extraer_rasgos("Me gusta mi gato. Es grande, y es muy cariñoso.")
    de = mc.extraer_rasgos("Ich mag meine Katze. Sie ist sehr freundlich und groß.")
    for r in (en, es, de):
        assert set(r) == set(mc.RASGOS_MULTI) and r["long_media_palabra"] > 2 and r["log_palabras"] > 1.5
    assert es["long_media_oracion"] == pytest.approx(5.0)  # 10 palabras / 2 oraciones
    assert en["comas_por_palabra"] > 0 and en["signos_por_palabra"] > en["comas_por_palabra"]


def test_texto_vacio_y_mattr():
    assert all(v == 0.0 for v in mc.extraer_rasgos("123 ... !!!").values())
    assert mc.extraer_rasgos("a b c d")["mattr"] == 1.0
    repetido = " ".join(["casa"] * 200)
    assert mc.extraer_rasgos(repetido)["mattr"] < 0.05


def test_palabras_largas_y_mayusculas():
    r = mc.extraer_rasgos("Internationalisierung ist schwierig")
    # 2 de 3 palabras tienen 7 letras o más ("ist" no); 1 mayúscula entre 33 letras.
    assert r["prop_palabras_largas"] == pytest.approx(2 / 3) and r["prop_mayusculas"] == pytest.approx(1 / 33)


def _df():
    rng = np.random.default_rng(0)
    filas = []
    for lang, base in (("es", "casa perro gato sol luna"), ("de", "haus hund katze sonne mond")):
        for i, nivel in enumerate(NIVELES):
            for j in range(40):
                n = 5 + 6 * i + rng.integers(0, 3)
                texto = " ".join(rng.choice(base.split(), size=n)) + "."
                filas.append({"text": texto, "cefr_level_clean": nivel, "lang": lang,
                              "split": ("train", "train", "train", "validation", "test")[j % 5]})
    return pd.DataFrame(filas)


def test_lineas_base_multi_entrenan_y_miden_todo():
    df = mc.agregar_rasgos(_df())
    mods = mc.entrenar_lineas_base_multi(df, ["mayoritaria", "rasgos_logreg", "rasgos_gboost", "caracteres_logreg"], verbose=False)
    for nombre, r in mods.items():
        assert set(r.metricas) == {"train", "validation", "test"}
    assert mods["rasgos_logreg"].metricas["test"]["exactitud"] > mods["mayoritaria"].metricas["test"]["exactitud"] + 0.2
    assert mods["rasgos_gboost"].metricas["test"]["qwk"] > 0.8
    tabla = metricas.tabla_resumen(
        {(n, s): m for n, r in mods.items() for s, m in r.metricas.items()}, "qwk", ["train", "validation", "test"]
    )
    assert tabla.shape == (4, 3)


def test_no_rompe_el_entrenador_del_ingles():
    from gapwise.servicios.nivel import clasico

    assert "mayoritaria" in clasico.MODELOS and clasico.COLUMNAS_X[0] == "text"


def test_knn_y_naive_bayes_entrenan():
    df = mc.agregar_rasgos(_df())
    mods = mc.entrenar_lineas_base_multi(df, ["mayoritaria", "rasgos_knn", "caracteres_nb"], verbose=False)
    base = mods["mayoritaria"].metricas["test"]["exactitud"]
    assert mods["rasgos_knn"].metricas["test"]["exactitud"] > base + 0.2
    assert set(mods["caracteres_nb"].metricas) == {"train", "validation", "test"}


def test_validacion_cruzada_por_grupos():
    df = mc.agregar_rasgos(_df())
    df["grupo"] = [f"g{i // 2}" for i in range(len(df))]  # pares de textos del mismo "autor"
    r = mc.validacion_cruzada(df, "rasgos_logreg", {"C": 1.0}, k=3)
    assert len(r["qwk_pliegues"]) == 3 and 0.5 < r["qwk_media"] <= 1.0 and r["qwk_desv"] >= 0
