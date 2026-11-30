import pytest

from gapwise.nivel import EstimadorFijo
from gapwise.nivel.clasificar import clasificar_texto, formatear

TEXTO_LARGO = " ".join(["I went to the park with my friends and we played football all afternoon."] * 6)


def test_nivel_vecinos_y_probabilidades():
    est = EstimadorFijo([0, 0.05, 0.50, 0.35, 0.10, 0])
    r = clasificar_texto(est, TEXTO_LARGO)
    assert r["nivel"] == "B1" and r["vecinos"] == ["B2"]  # B2 pasa el umbral 0.15; A2 (0.05) no
    assert sum(r["probabilidades"].values()) == pytest.approx(1.0)
    assert r["nivel_esperado"] == pytest.approx(0.05 + 1.0 + 1.05 + 0.4)
    assert r["avisos"] == []


def test_avisos_texto_corto_y_poca_seguridad():
    est = EstimadorFijo([0.2, 0.2, 0.2, 0.2, 0.1, 0.1])
    r = clasificar_texto(est, "Hello, my name is Ana.")
    assert any("solo 5 palabras" in a for a in r["avisos"])
    assert any("poco seguro" in a for a in r["avisos"])


def test_aviso_texto_largo():
    est = EstimadorFijo([0, 0, 1.0, 0, 0, 0])
    assert any("primeros 512 tokens" in a for a in clasificar_texto(est, "word " * 500)["avisos"])


def test_texto_vacio():
    with pytest.raises(ValueError):
        clasificar_texto(EstimadorFijo([1, 0, 0, 0, 0, 0]), "   ")


def test_formatear():
    est = EstimadorFijo([0, 0, 0.1, 0.8, 0.1, 0])
    s = formatear(clasificar_texto(est, TEXTO_LARGO))
    assert "Nivel más probable: B2" in s and "B2   80.0%" in s and "<--" in s
    assert "no certifica" in s
