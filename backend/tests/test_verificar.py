import pytest

from gapwise.dominio.contratos import EjercicioLLM
from gapwise.servicios.ejercicios.verificar import normalizar_huecos, verificar_ejercicio, verificar_lote


def ej(tipo, enunciado, respuestas):
    return EjercicioLLM(
        tipo=tipo,
        instruccion_es="Instrucción.",
        enunciado=enunciado,
        respuestas_validas=respuestas,
        explicacion_es="Explicación.",
    )


def reglas(fallos):
    return [f.regla for f in fallos]


# ----------------------------------------------------------------- completar


def test_completar_bueno_tiempo():
    assert verificar_ejercicio(0, ej("completar", "Yesterday I ___ (go) to the park.", ["went"]), "tiempos_verbales") == []


def test_completar_bueno_preposicion():
    assert verificar_ejercicio(0, ej("completar", "We arrived ___ the station late.", ["at"]), "preposiciones") == []


def test_completar_bueno_articulo():
    assert verificar_ejercicio(0, ej("completar", "She bought ___ umbrella yesterday.", ["an"]), "articulos_determinantes") == []


def test_completar_sin_hueco_o_dos():
    assert reglas(verificar_ejercicio(0, ej("completar", "Yesterday I went to the park.", ["went"]), "tiempos_verbales")) == ["un_hueco"]
    assert reglas(verificar_ejercicio(0, ej("completar", "I ___ and ___ .", ["a"]), "tiempos_verbales")) == ["un_hueco"]


def test_completar_respuesta_visible():
    f = verificar_ejercicio(0, ej("completar", "I went home and then I ___ to bed.", ["went"]), "tiempos_verbales")
    assert reglas(f) == ["respuesta_visible"]


def test_pista_entre_parentesis_no_cuenta_como_visible():
    assert verificar_ejercicio(0, ej("completar", "Every day I ___ (walk) to school.", ["walk"]), "tiempos_verbales") == []


def test_completar_pos_no_coincide():
    f = verificar_ejercicio(0, ej("completar", "We arrived at the ___ late.", ["station"]), "preposiciones")
    assert reglas(f) == ["pos_debilidad"]


def test_completar_respuesta_larga():
    f = verificar_ejercicio(0, ej("completar", "I ___ .", ["went to the park with my friends"]), "tiempos_verbales")
    assert reglas(f) == ["respuesta_corta"]


def test_normalizar_huecos():
    assert normalizar_huecos("I _____ (go) home.") == "I ___ (go) home."


# ------------------------------------------------------------------ corregir


def test_corregir_bueno_tiempo():
    e = ej("corregir", "I have seen him yesterday.", ["I saw him yesterday."])
    assert verificar_ejercicio(0, e, "tiempos_verbales") == []


def test_corregir_bueno_preposicion():
    e = ej("corregir", "I am interested on music.", ["I am interested in music."])
    assert verificar_ejercicio(0, e, "preposiciones") == []


def test_corregir_bueno_articulo():
    e = ej("corregir", "She is engineer.", ["She is an engineer."])
    assert verificar_ejercicio(0, e, "articulos_determinantes") == []


def test_corregir_sin_error():
    e = ej("corregir", "I saw him yesterday.", ["I saw him yesterday"])
    assert reglas(verificar_ejercicio(0, e, "tiempos_verbales")) == ["clave_distinta"]


def test_corregir_demasiados_cambios():
    e = ej("corregir", "Me and him goes to school by the foot every days.", ["He and I walk to school every day."])
    assert reglas(verificar_ejercicio(0, e, "tiempos_verbales")) == ["edits"]


def test_corregir_categoria_equivocada():
    e = ej("corregir", "I am interested on music.", ["I am interested in music."])
    assert reglas(verificar_ejercicio(0, e, "tiempos_verbales")) == ["categoria_error"]


def test_corregir_solo_puntuacion():
    e = ej("corregir", "Hello how are you?", ["Hello, how are you?"])
    assert reglas(verificar_ejercicio(0, e, "puntuacion")) == ["edits"]


# --------------------------------------------------------------------- lote


def test_lote_detecta_duplicados():
    a = ej("completar", "Yesterday I ___ (go) to the park.", ["went"])
    b = ej("completar", "yesterday I ___ (go) to the park", ["went"])
    fallos = verificar_lote([a, b], "tiempos_verbales")
    assert list(fallos) == [1] and fallos[1][0].regla == "duplicado"


def test_lote_respeta_ya_vistos():
    a = ej("completar", "Yesterday I ___ (go) to the park.", ["went"])
    fallos = verificar_lote([a], "tiempos_verbales", ya_vistos=["Yesterday I ___ (go) to the park."])
    assert fallos[0][0].regla == "duplicado"


def test_corregir_orden_no_adyacente():
    e = ej("corregir", "Can you tell me where is the station?", ["Can you tell me where the station is?"])
    assert verificar_ejercicio(0, e, "orden_palabras") == []
    # Para otra categoria ese mismo cambio no cuenta.
    assert verificar_ejercicio(0, e, "preposiciones") != []
