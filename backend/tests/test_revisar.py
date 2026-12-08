import json

from gapwise.dominio.contratos import EjercicioLLM
from gapwise.infraestructura.llm import LLMFalso
from gapwise.servicios.ejercicios.revisar import oraciones_del_ejercicio, revisar_lote


def _ej(tipo, enunciado, respuestas):
    return EjercicioLLM(tipo=tipo, instruccion_es="i", enunciado=enunciado, respuestas_validas=respuestas,
                        explicacion_es="e")


COMPLETAR = _ej("completar", "We ___ (visit) Rome last year.", ["visited"])
CORREGIR_MALO = _ej("corregir", "She has lived here since 2015.", ["She lived here since 2015."])


def _juez(incorrectas):
    """Responde como un corrector que considera incorrectas solo las oraciones dadas."""
    def responder(mensajes):
        lineas = mensajes[-1]["content"].split("Sentences:\n")[1].splitlines()
        return json.dumps({"juicios": [
            {"n": int(n), "problema": "x", "correcta": o not in incorrectas}
            for n, o in (linea.split(". ", 1) for linea in lineas)
        ]})
    return LLMFalso(responder)


def test_oraciones_que_supone_cada_tipo():
    assert oraciones_del_ejercicio(COMPLETAR) == [("We visited Rome last year.", True)]
    assert oraciones_del_ejercicio(CORREGIR_MALO) == [
        ("She has lived here since 2015.", False), ("She lived here since 2015.", True)]
    sin_articulo = _ej("completar", "I go to ___ work by bus.", ["-"])
    assert oraciones_del_ejercicio(sin_articulo) == [("I go to work by bus.", True)]


def test_rechaza_la_correccion_que_dana_una_frase_correcta():
    rechazos, llamadas, completa = revisar_lote(_juez({"She lived here since 2015."}), [COMPLETAR, CORREGIR_MALO])
    assert list(rechazos) == [1] and llamadas == 1 and completa


def test_acepta_lo_que_el_juicio_confirma():
    bueno = _ej("corregir", "I have seen it yesterday.", ["I saw it yesterday."])
    rechazos, _, completa = revisar_lote(_juez({"I have seen it yesterday."}), [COMPLETAR, bueno])
    assert rechazos == {} and completa


def test_si_el_modelo_no_responde_json_no_rechaza_nada():
    rechazos, llamadas, completa = revisar_lote(LLMFalso(["no sé", "tampoco"]), [COMPLETAR])
    assert rechazos == {} and llamadas == 2 and not completa
