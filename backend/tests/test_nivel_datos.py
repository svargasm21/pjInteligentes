import pandas as pd
import pytest

from gapwise.servicios.nivel import datos


def _df(filas):
    base = {c: 0.0 for c in datos.COLUMNAS_RASGOS}
    return pd.DataFrame([{**base, "source_name": s, "text": t, "cefr_level_clean": n} for s, t, n in filas])


def test_limpiar_duplicados_y_conflictos():
    df = _df([
        ("a", "Hello  world", "A1"),
        ("b", "hello world", "A1"),      # duplicado del primero
        ("a", "Same text", "B1"),
        ("b", "same   TEXT", "B2"),       # conflicto: se van las dos copias
        ("a", "Other", "C1"),
        ("a", "Bad level", "B3"),         # nivel inválido
    ])
    limpio, inf = datos.limpiar(df)
    assert inf["textos_en_conflicto"] == 1 and inf["filas_en_conflicto"] == 2
    assert inf["filas_duplicadas_eliminadas"] == 1
    assert sorted(limpio["text"]) == ["Hello  world", "Other"]
    assert limpio.loc[limpio.text == "Hello  world", "source_name"].item() == "a"  # se queda la primera


def test_particion_fce_oficial_externa_y_estratificada():
    filas = [(datos.FUENTE_FCE, f"fce texto {i}", "B1") for i in range(4)]
    filas += [(datos.FUENTE_EXTERNA, f"icle {i}", "B2") for i in range(3)]
    filas += [("otra", f"otra {n} {i}", n) for n in ("A1", "C1") for i in range(20)]
    df, _ = datos.limpiar(_df(filas))
    mapa = {
        "fce texto 0": ("train", "TR1"), "fce texto 1": ("train", "TR1"),
        "fce texto 2": ("dev", "TR9"), "fce texto 3": ("test", "TE1"),
    }
    p = datos.particionar(df, mapa_fce_=mapa)
    datos.verificar_sin_fugas(p)
    fce = p[p.source_name == datos.FUENTE_FCE].set_index("text")
    assert fce.loc["fce texto 0", "split"] == fce.loc["fce texto 1", "split"] == "train"
    assert fce.loc["fce texto 0", "grupo"] == "fce-TR1"
    assert fce.loc["fce texto 2", "split"] == "validation" and fce.loc["fce texto 3", "split"] == "test"
    assert (p[p.source_name == datos.FUENTE_EXTERNA].split == "test_externo").all()
    otra = p[p.source_name == "otra"]
    for nivel in ("A1", "C1"):
        conteo = otra[otra.cefr_level_clean == nivel].split.value_counts().to_dict()
        assert conteo == {"train": 14, "validation": 3, "test": 3}


def test_particion_es_reproducible():
    df, _ = datos.limpiar(_df([("otra", f"t {i}", "B1") for i in range(40)]))
    a = datos.particionar(df, semilla=7, mapa_fce_={})
    b = datos.particionar(df, semilla=7, mapa_fce_={})
    assert a.split.tolist() == b.split.tolist()


def test_verificar_sin_fugas_detecta_autor_repartido():
    df = pd.DataFrame({"clave": ["x", "y"], "grupo": ["fce-1", "fce-1"], "split": ["train", "test"]})
    with pytest.raises(AssertionError, match="autores"):
        datos.verificar_sin_fugas(df)


def test_fce_sin_mapa_avisa():
    df, _ = datos.limpiar(_df([(datos.FUENTE_FCE, f"t {i}", "B1") for i in range(5)]))
    with pytest.warns(UserWarning, match="fuga por autor"):
        p = datos.particionar(df, mapa_fce_={})
    assert p.split.notna().all()


@pytest.mark.datos
def test_csv_real_sin_fugas():
    try:
        df, inf = datos.preparar()
    except FileNotFoundError:
        pytest.skip("CSV no disponible")
    assert inf["textos_en_conflicto"] == 2
    assert set(df.split) == set(datos.SPLITS)
    fce = df[df.source_name == datos.FUENTE_FCE]
    assert fce.grupo.str.startswith("fce-").all()
