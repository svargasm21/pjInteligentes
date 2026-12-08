import numpy as np
import pytest

from gapwise.servicios.nivel import EstimadorFijo, EstimadorTfidf, nivel_de_valor, nivel_esperado, verificar_nivel


def test_nivel_esperado():
    probs = np.array([[0, 0, 0.5, 0.5, 0, 0], [1, 0, 0, 0, 0, 0]])
    assert nivel_esperado(probs).tolist() == [2.5, 0.0]
    assert nivel_de_valor(2.4) == "B1" and nivel_de_valor(9) == "C2"


def test_verificar_nivel_pasa_dentro_de_tolerancia():
    est = EstimadorFijo([0, 0, 0, 1.0, 0, 0])  # B2
    ok, valor, indicacion = verificar_nivel(est, "texto", "B1")
    assert ok and valor == 3.0 and indicacion is None


def test_verificar_nivel_demasiado_dificil_y_facil():
    ok, _, ind = verificar_nivel(EstimadorFijo([0, 0, 0, 0, 0, 1.0]), "t", "B1")
    assert not ok and "too difficult" in ind
    ok, _, ind = verificar_nivel(EstimadorFijo([0, 0, 0, 0, 0, 1.0]), "t", "A1", tolerancia=1)
    assert not ok
    ok, _, ind = verificar_nivel(EstimadorFijo([1.0, 0, 0, 0, 0, 0]), "t", "B2")
    assert not ok and "too easy" in ind


def test_tfidf_entrena_guarda_y_carga(tmp_path):
    textos = ["I like my cat. It is big."] * 5 + ["Notwithstanding the ramifications, the committee deliberated extensively."] * 5
    niveles = ["A1"] * 5 + ["C2"] * 5
    est = EstimadorTfidf()
    est.pipeline = EstimadorTfidf._nuevo_pipeline().set_params(tfidf__min_df=1)
    est.pipeline.fit(textos, niveles)
    p = est.probabilidades(["My cat is big."])
    assert p.shape == (1, 6) and p[0, 0] > p[0, 5]
    ruta = tmp_path / "m.joblib"
    est.guardar(ruta)
    otra = EstimadorTfidf.cargar(ruta)
    assert np.allclose(otra.probabilidades(["My cat is big."]), p)
