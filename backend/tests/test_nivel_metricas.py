import math

import numpy as np
import pytest

from gapwise.servicios.nivel import metricas as m


def test_metricas_basicas():
    y = [0, 1, 2, 3, 4, 5]
    p = [0, 2, 2, 5, 4, 4]
    r = m.calcular(y, p)
    assert r["exactitud"] == pytest.approx(3 / 6)
    assert r["exactitud_adyacente"] == pytest.approx(5 / 6)  # solo 3->5 está a 2 niveles
    assert r["n"] == 6
    assert m.qwk(y, y) == pytest.approx(1.0)


def test_qwk_castiga_mas_los_errores_lejanos():
    y = [0, 1, 2, 3, 4, 5] * 10
    cerca = [min(v + 1, 5) for v in y]
    lejos = [min(v + 3, 5) for v in y]
    assert m.qwk(y, cerca) > m.qwk(y, lejos)


def test_qwk_una_sola_clase_es_nan():
    assert math.isnan(m.qwk([2, 2, 2], [2, 2, 2]))


def test_intervalo_bootstrap_contiene_el_valor():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 6, 300)
    p = np.clip(y + rng.integers(-1, 2, 300), 0, 5)
    lo, hi = m.intervalo_bootstrap(y, p, "exactitud", n_remuestras=300)
    assert lo <= m.exactitud(y, p) <= hi and hi - lo < 0.2


def test_tablas_en_porcentaje():
    res = {
        ("modelo", "train"): m.calcular([0, 1, 2], [0, 1, 2]),
        ("modelo", "test"): m.calcular([0, 1, 2], [0, 1, 1]),
    }
    resumen = m.tabla_resumen(res, "exactitud", splits=["train", "test"])
    assert list(resumen.columns) == ["train", "test"]
    assert resumen.loc["modelo", "train"] == 100.0
    assert resumen.loc["modelo", "test"] == pytest.approx(66.7)


def test_por_grupo_y_confusion():
    t = m.por_grupo([0, 1, 2, 3], [0, 1, 0, 3], ["a", "a", "b", "b"])
    assert t.loc["a", "Exactitud %"] == 100.0 and t.loc["b", "Exactitud %"] == 50.0
    c = m.matriz_confusion([0, 1, 1], [0, 1, 2])
    assert c.shape == (6, 6) and c.loc["real A2", "pred B1"] == 1


def test_diferencia_bootstrap():
    rng = np.random.default_rng(3)
    y = rng.integers(0, 6, 400)
    bueno = np.where(rng.random(400) < 0.8, y, rng.integers(0, 6, 400))
    malo = rng.integers(0, 6, 400)
    d = m.diferencia_bootstrap(y, bueno, malo, "qwk", n_remuestras=300)
    assert d["diferencia"] > 0 and d["ic_bajo"] > 0 and d["p_valor"] < 0.05
    igual = m.diferencia_bootstrap(y, bueno, bueno, "exactitud", n_remuestras=100)
    assert igual["diferencia"] == 0 and igual["ic_bajo"] <= 0 <= igual["ic_alto"]
