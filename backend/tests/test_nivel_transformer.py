"""Pruebas del clasificador transformer en CPU.

Las funciones puras se prueban siempre. El entrenamiento de punta a punta usa un modelo
RoBERTa diminuto y aleatorio de Hugging Face (unos MB); se salta si no hay torch,
transformers o conexión.
"""

import random

import numpy as np
import pytest

from gapwise.servicios.nivel import transformer as tr


def test_pesos_por_clase():
    y = np.array([0] * 100 + [1] * 25 + [5] * 4)
    w = tr.pesos_por_clase(y)
    assert w[2] == 0 and w[3] == 0  # clases ausentes
    assert w[5] > w[1] > w[0]
    assert np.isclose(w[w > 0].mean(), 1.0)


def test_lotes_por_longitud_cubren_todo_y_agrupan():
    longitudes = [random.Random(i).randint(5, 500) for i in range(1000)]
    lotes = tr.lotes_por_longitud(longitudes, 16, random.Random(0))
    assert sorted(i for l in lotes for i in l) == list(range(1000))
    assert all(len(l) <= 16 for l in lotes)
    rango_medio = np.mean([max(longitudes[i] for i in l) - min(longitudes[i] for i in l) for l in lotes])
    assert rango_medio < 50  # sin agrupar sería ~450


@pytest.fixture(scope="module")
def tiny():
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from transformers import AutoTokenizer

    nombre = "hf-internal-testing/tiny-random-RobertaForSequenceClassification"
    try:
        AutoTokenizer.from_pretrained(nombre)
    except Exception as e:  # sin red
        pytest.skip(f"no se pudo descargar el modelo diminuto: {e}")
    return nombre


def test_congelar_capas(tiny):
    from transformers import AutoModelForSequenceClassification

    m = AutoModelForSequenceClassification.from_pretrained(tiny, num_labels=6, ignore_mismatched_sizes=True)
    n_capas = len(tr._capas_encoder(m))
    entrenables, totales = tr.congelar(m, n_capas - 1)
    assert 0 < entrenables < totales
    assert all(not p.requires_grad for p in m.base_model.embeddings.parameters())
    assert all(p.requires_grad for p in tr._capas_encoder(m)[-1].parameters())


def test_entrenar_guardar_cargar(tiny, tmp_path):
    import pandas as pd

    textos = [f"short text number {i}" for i in range(30)] + [
        f"a considerably longer and more elaborate sentence about topic {i} with many words" for i in range(30)
    ]
    niveles = ["A1"] * 30 + ["C1"] * 30
    split = (["train"] * 20 + ["validation"] * 5 + ["test"] * 5) * 2
    df = pd.DataFrame({"text": textos, "cefr_level_clean": niveles, "split": split})
    cfg = tr.ConfigTransformer(modelo_base=tiny, max_len=32, batch=8, epocas=2, capas_congeladas=1, fp16=False)
    logs = []
    est, hist = tr.entrenar_o_cargar(df, tmp_path / "modelo", cfg, log=logs.append)
    assert len(hist.epocas) >= 1 and hist.mejor_epoca is not None
    p = est.probabilidades(["short text", "another"])
    assert p.shape == (2, 6) and np.allclose(p.sum(axis=1), 1, atol=1e-5)

    res, preds = tr.evaluar(est, df, ["train", "validation", "test"])
    assert set(res) == {"train", "validation", "test"} and len(preds["test"]) == 10

    # Segunda llamada: carga en vez de entrenar, con las mismas predicciones.
    est2, hist2 = tr.entrenar_o_cargar(df, tmp_path / "modelo", cfg, log=logs.append)
    assert any("Cargando" in l for l in logs)
    assert np.allclose(est2.probabilidades(["short text"]), est.probabilidades(["short text"]), atol=1e-5)
    assert hist2.mejor_epoca == hist.mejor_epoca

    # Sirve como EstimadorNivel para el generador de ejercicios.
    from gapwise.servicios.nivel import verificar_nivel

    ok, valor, _ = verificar_nivel(est2, "short text number 3", "A1", tolerancia=5)
    assert ok and 0 <= valor <= 5


def test_multilingue_guarda_y_recupera_idiomas(tiny, tmp_path):
    import json

    import pandas as pd

    textos = [f"texto corto {i}" for i in range(20)] + [f"ein deutscher Satz mit mehr Wörtern {i}" for i in range(20)]
    df = pd.DataFrame({
        "text": textos,
        "cefr_level_clean": ["A1"] * 20 + ["B2"] * 20,
        "lang": ["es"] * 20 + ["de"] * 20,
        "split": (["train"] * 14 + ["validation"] * 3 + ["test"] * 3) * 2,
    })
    cfg = tr.config_multilingue(modelo_base=tiny, max_len=32, batch=8, epocas=1, capas_congeladas=1, fp16=False)
    assert cfg.lr == 2e-5
    est, _ = tr.entrenar_o_cargar(df, tmp_path / "multi", cfg, log=lambda *_: None)
    assert est.idiomas == ["de", "es"]
    assert json.loads((tmp_path / "multi" / tr.ARCHIVO_CONFIG).read_text(encoding="utf-8"))["idiomas"] == ["de", "es"]
    cargado = tr.EstimadorTransformer.cargar(tmp_path / "multi")
    assert cargado.idiomas == ["de", "es"]

    from gapwise.servicios.nivel.clasificar import clasificar_multilingue

    with pytest.raises(ValueError):  # entrenado sin inglés: rechaza un texto en inglés
        clasificar_multilingue(cargado, "I went to the park with my friends and we played football.")
    r = clasificar_multilingue(cargado, "Ayer fui al parque con mis amigos y jugamos al fútbol.")
    assert r["idioma"] == "es" and r["nivel"] in ("A1", "A2", "B1", "B2", "C1", "C2")
