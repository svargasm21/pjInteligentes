import pytest

from gapwise.dominio.contratos import Ejercicio
from gapwise.servicios.ejercicios.calificar import calificar, equivalentes


def ej(tipo, enunciado, respuestas, debilidad="tiempos_verbales"):
    return Ejercicio(
        id="e1", tipo=tipo, debilidad=debilidad, instruccion_es="Instrucción.",
        enunciado=enunciado, respuestas_validas=respuestas, explicacion_es="Regla.",
    )


COMPLETAR = ej("completar", "Yesterday I ___ (not go) to school.", ["didn't go", "did not go"])
ARTICULO = ej("completar", "I go to ___ work by bus.", ["-"], "articulos_determinantes")
CORREGIR = ej("corregir", "I have seen him yesterday.", ["I saw him yesterday."])


@pytest.mark.parametrize(
    "respuesta, correcta",
    [
        ("didn't go", True),
        ("Didn't go", True),                         # mayúsculas
        ("didn’t go", True),                         # apóstrofo tipográfico
        ("  did   not go. ", True),                  # espacios y punto final
        ("Yesterday I didn't go to school.", True),  # oración completa
        ("don't go", False),
        ("", False),
    ],
)
def test_completar(respuesta, correcta):
    assert calificar(COMPLETAR, respuesta).correcta is correcta


@pytest.mark.parametrize("respuesta, correcta", [("-", True), ("nada", True), ("the", False)])
def test_completar_sin_articulo(respuesta, correcta):
    assert calificar(ARTICULO, respuesta).correcta is correcta


@pytest.mark.parametrize(
    "respuesta, correcta",
    [
        ("I saw him yesterday.", True),
        ("i saw him yesterday", True),        # mayúsculas y punto
        ("I saw him, yesterday.", True),      # solo puntuación
        ("I have seen him yesterday.", False),  # sin cambios
        ("I seen him yesterday.", False),     # corrección parcial
        ("He saw me yesterday.", False),
    ],
)
def test_corregir(respuesta, correcta):
    assert calificar(CORREGIR, respuesta).correcta is correcta


def test_retroalimentacion():
    r = calificar(CORREGIR, "I have seen him yesterday.")
    assert "No cambiaste la frase" in r.retroalimentacion_es
    r = calificar(CORREGIR, "I seen him yesterday.")
    assert r.retroalimentacion_es.startswith("Casi.") and "«seen» debería ser «saw»" in r.retroalimentacion_es
    assert r.respuesta_esperada == "I saw him yesterday."
    assert calificar(CORREGIR, "I saw him yesterday").retroalimentacion_es.startswith("¡Correcto!")


def test_contracciones_equivalentes():
    assert equivalentes("I'm not sure", "I am not sure")
    assert equivalentes("It's late", "it is late.")
    assert equivalentes("They can't come", "They cannot come")
    assert not equivalentes("I'm here", "I was here")


def test_corregir_con_contraccion():
    e = ej("corregir", "She don't like coffee.", ["She doesn't like coffee."], "concordancia")
    assert calificar(e, "She does not like coffee").correcta
