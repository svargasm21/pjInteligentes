import pytest

from gapwise.servicios.nivel import EstimadorFijo
from gapwise.servicios.nivel.clasificar import clasificar_texto, formatear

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


# ------------------------------------------------------------- multilingüe

from gapwise.servicios.nivel.clasificar import clasificar_multilingue

ES = "Ayer fui al parque con mis amigos y jugamos al fútbol toda la tarde. Después comimos en un restaurante."
IT = "Ieri sono andato al parco con i miei amici e abbiamo giocato a calcio tutto il pomeriggio."


def test_multilingue_detecta_y_normaliza():
    est = EstimadorFijo([0, 0.1, 0.7, 0.2, 0, 0])
    r = clasificar_multilingue(est, "Ayer fui al parque ! Jugamos al fútbol con mis amigos toda la tarde ?")
    assert r["idioma"] == "es" and r["idioma_detectado"] == "es" and r["nivel"] == "B1"
    assert any("nivel C2" in a for a in r["avisos"])  # español no tuvo C2 al entrenar
    assert "Idioma: Español" in formatear(r)


def test_multilingue_avisa_si_el_idioma_elegido_no_coincide():
    r = clasificar_multilingue(EstimadorFijo([0, 0, 1.0, 0, 0, 0]), ES, idioma="de")
    assert r["idioma"] == "de" and r["idioma_detectado"] == "es"
    assert any("parece estar en Español" in a for a in r["avisos"])


def test_multilingue_pocos_datos_y_niveles_faltantes_italiano():
    r = clasificar_multilingue(EstimadorFijo([0, 0, 1.0, 0, 0, 0]), IT, idioma="it")
    assert any("pocos datos" in a for a in r["avisos"]) and any("B2, C1, C2" in a for a in r["avisos"])


def test_modelo_solo_ingles_rechaza_otro_idioma():
    est = EstimadorFijo([0, 0, 1.0, 0, 0, 0])
    est.idiomas = ["en"]
    with pytest.raises(ValueError, match="no puede estimar"):
        clasificar_multilingue(est, ES)
    assert clasificar_multilingue(est, TEXTO_LARGO)["idioma"] == "en"


def test_cuenta_palabras_con_acentos():
    r = clasificar_texto(EstimadorFijo([1, 0, 0, 0, 0, 0]), "Está größer, ¿verdad? Sí.")
    assert r["palabras"] == 4
