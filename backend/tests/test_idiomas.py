import pytest

from gapwise.dominio.idiomas import (
    IDIOMAS,
    MULETILLAS,
    detectar_idioma,
    es_muletilla_texto,
    normalizar_palabra,
    validar_idioma,
)

FRASES = {
    "en": "I went to the park with my friends and we played football all afternoon.",
    "es": "Ayer fui al parque con mis amigos y jugamos al fútbol toda la tarde.",
    "de": "Gestern bin ich mit meinen Freunden in den Park gegangen und wir haben Fußball gespielt.",
    "fr": "Hier je suis allé au parc avec mes amis et nous avons joué au football toute l'après-midi.",
    "pt": "Ontem fui ao parque com os meus amigos e jogámos futebol toda a tarde.",
    "it": "Ieri sono andato al parco con i miei amici e abbiamo giocato a calcio tutto il pomeriggio.",
}


@pytest.mark.parametrize("codigo, frase", FRASES.items())
def test_detecta_cada_idioma(codigo, frase):
    idioma, confianza = detectar_idioma(frase)
    assert idioma == codigo and confianza > 0.4


def test_detecta_mas_ejemplos():
    casos = {
        "es": "Me llamo Carlos y vivo en Bogotá. Trabajo en una universidad y me gusta mucho la música.",
        "pt": "Eu chamo-me Júlio, sou espanhol e tenho trinta anos. Não gosto muito de acordar cedo.",
        "it": "Mi chiamo Maria e abito a Roma. Lavoro in un ufficio e non mi piace molto il caffè.",
        "fr": "Je m'appelle Pierre et j'habite à Paris. Je travaille dans une école et j'aime beaucoup lire.",
        "de": "Ich heiße Anna und wohne in Berlin. Ich arbeite in einer Schule und lese sehr gern.",
        "en": "My name is Sam and I live in London. I work in a school and I really like reading.",
    }
    for esperado, texto in casos.items():
        assert detectar_idioma(texto)[0] == esperado, texto


def test_sin_evidencia_devuelve_none():
    assert detectar_idioma("xyz qwv") == (None, 0.0)
    assert detectar_idioma("") == (None, 0.0)


def test_candidatos_restringidos():
    # Si solo se permiten es y pt, una frase en español no puede salir como otro idioma.
    assert detectar_idioma(FRASES["es"], candidatos=("es", "pt"))[0] == "es"


def test_validar_idioma():
    assert validar_idioma(None) is None and validar_idioma("auto") is None
    assert validar_idioma("ES") == "es" and validar_idioma("Alemán") == "de"
    with pytest.raises(ValueError):
        validar_idioma("klingon")


def test_muletillas_por_idioma():
    assert es_muletilla_texto("äh,", "de") and es_muletilla_texto("[Euh]", "fr") and es_muletilla_texto("ehm", "it")
    assert es_muletilla_texto("hum", "pt") and es_muletilla_texto("um", "en")
    # Palabras normales en otros idiomas: no deben contarse como muletilla.
    assert not es_muletilla_texto("um", "pt") and not es_muletilla_texto("um", "de")
    assert not es_muletilla_texto("em", "pt") and not es_muletilla_texto("er", "de")
    assert not es_muletilla_texto("äh", "en")  # específico del alemán
    assert es_muletilla_texto("äh")  # sin idioma: cualquiera
    assert not es_muletilla_texto("like", "en") and not es_muletilla_texto("este", "es")
    assert normalizar_palabra("Äh,") == "äh" and normalizar_palabra("[UH]") == "uh"


def test_todos_los_idiomas_tienen_muletillas():
    assert set(MULETILLAS) == set(IDIOMAS)
