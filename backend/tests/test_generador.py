import json

import numpy as np
import pytest

from gapwise.dominio.contratos import Debilidad, EjercicioLLM, Evidencia, PerfilDebilidades
from gapwise.servicios.ejercicios.generador import (
    ErrorGeneracion,
    Generador,
    ejercicio_desde_evidencia,
    generar_tanda,
    parsear_tanda,
    texto_para_nivel,
)
from gapwise.infraestructura.llm import LLMFalso
from gapwise.servicios.ejercicios.prompts import EJEMPLOS, construir_mensajes
from gapwise.servicios.ejercicios.verificar import verificar_lote
from gapwise.servicios.nivel import EstimadorFijo

TV_BUENOS = [
    {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": "Yesterday I ___ (go) to the park.",
     "respuestas_validas": ["went"], "explicacion_es": "Pasado simple."},
    {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": "Last year she ___ (live) in Madrid.",
     "respuestas_validas": ["lived"], "explicacion_es": "Pasado simple."},
    {"tipo": "corregir", "instruccion_es": "Corrige.", "enunciado": "I have seen him yesterday.",
     "respuestas_validas": ["I saw him yesterday."], "explicacion_es": "Pasado simple con yesterday."},
    {"tipo": "corregir", "instruccion_es": "Corrige.", "enunciado": "We have visited Rome last summer.",
     "respuestas_validas": ["We visited Rome last summer."], "explicacion_es": "Pasado simple."},
]
PREP_BUENOS = [
    {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": "We arrived ___ the station late.",
     "respuestas_validas": ["at"], "explicacion_es": "arrive at."},
    {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": "She is good ___ maths.",
     "respuestas_validas": ["at"], "explicacion_es": "good at."},
    {"tipo": "corregir", "instruccion_es": "Corrige.", "enunciado": "I am interested on music.",
     "respuestas_validas": ["I am interested in music."], "explicacion_es": "interested in."},
    {"tipo": "corregir", "instruccion_es": "Corrige.", "enunciado": "It depends of the weather.",
     "respuestas_validas": ["It depends on the weather."], "explicacion_es": "depend on."},
]


def js(ejercicios):
    return json.dumps({"ejercicios": ejercicios})


def evidencia_tv():
    return Evidencia(
        oracion_original="We arrive in the cinema at eight.",
        oracion_con_error="We arrive at the cinema at eight.",
        oracion_corregida="We arrived at the cinema at eight.",
        fragmento="arrive",
        correccion="arrived",
        codigo="TV",
    )


def perfil(categorias=("tiempos_verbales",)):
    debs = [
        Debilidad(categoria=c, conteo=3, por_100_palabras=1.5, evidencias=[evidencia_tv()] if c == "tiempos_verbales" else [])
        for c in categorias
    ]
    return PerfilDebilidades(
        id="p1", nivel_estimado="B1", nivel_objetivo="B2", debilidades=debs,
        tema="story: a trip to the cinema", fuente="manual",
    )


# ------------------------------------------------------------------- JSON


def test_parsear_json_en_bloque_de_codigo():
    t = parsear_tanda("Aquí está:\n```json\n" + js(TV_BUENOS) + "\n```")
    assert len(t.ejercicios) == 4


def test_parsear_normaliza_huecos_y_respuesta_string():
    datos = [dict(TV_BUENOS[0], enunciado="Yesterday I _____ (go) home.", respuestas_validas="went")]
    t = parsear_tanda(js(datos))
    assert t.ejercicios[0].enunciado == "Yesterday I ___ (go) home."
    assert t.ejercicios[0].respuestas_validas == ["went"]


def test_tanda_valida_al_primer_intento():
    llm = LLMFalso([js(TV_BUENOS)])
    ejs, llamadas = generar_tanda(llm, [{"role": "user", "content": "x"}])
    assert len(ejs) == 4 and llamadas == 1


def test_invalido_y_luego_valido():
    llm = LLMFalso(["esto no es json", js(TV_BUENOS)])
    ejs, llamadas = generar_tanda(llm, [{"role": "user", "content": "x"}])
    assert llamadas == 2
    reintento = llm.llamadas[1]
    assert reintento[-2]["role"] == "assistant" and "not valid" in reintento[-1]["content"]


def test_tres_fallos_lanzan_error():
    llm = LLMFalso(["{}", "{}", "{}"])
    with pytest.raises(ErrorGeneracion):
        generar_tanda(llm, [{"role": "user", "content": "x"}])


# ------------------------------------------------------------- Generador


def test_practica_completa_con_frase_del_usuario():
    gen = Generador(LLMFalso([js(TV_BUENOS)]))
    p = gen.generar(perfil())
    assert len(p.ejercicios) == 5
    assert [e.id for e in p.ejercicios] == ["e1", "e2", "e3", "e4", "e5"]
    usuario = p.ejercicios[-1]
    assert usuario.frase_del_usuario and usuario.tipo == "corregir"
    assert usuario.enunciado == "We arrive at the cinema at eight."
    assert usuario.respuestas_validas == ["We arrived at the cinema at eight."]
    assert p.metadatos.llamadas_llm == 1 and p.metadatos.descartados == 0


def test_regenera_solo_los_que_fallan():
    malo = dict(TV_BUENOS[0], enunciado="Yesterday I went to the park.")  # sin hueco
    primera = [malo] + TV_BUENOS[1:]
    reemplazo = [dict(TV_BUENOS[0], enunciado="Last night they ___ (watch) a film.", respuestas_validas=["watched"])]
    llm = LLMFalso([js(primera), js(reemplazo)])
    p = Generador(llm).generar(perfil())
    assert p.metadatos.descartados == 1 and p.metadatos.llamadas_llm == 2
    assert len([e for e in p.ejercicios if not e.frase_del_usuario]) == 4
    segundo_prompt = llm.llamadas[1][-1]["content"]
    assert "exactly 1 exercises: 1 of type \"completar\" and 0" in segundo_prompt
    assert "rejected" in segundo_prompt and "Do not reuse" in segundo_prompt


def test_una_categoria_falla_y_el_lote_sigue():
    llm = LLMFalso(["{}", "{}", "{}", js(PREP_BUENOS)])
    p = Generador(llm).generar(perfil(("tiempos_verbales", "preposiciones")))
    assert any("tiempos_verbales" in e for e in p.metadatos.errores)
    assert {e.debilidad for e in p.ejercicios} == {"tiempos_verbales", "preposiciones"}
    # De tiempos_verbales solo queda la frase del usuario.
    assert [e.frase_del_usuario for e in p.ejercicios if e.debilidad == "tiempos_verbales"] == [True]


def test_modo_generico_sin_evidencias_ni_tema():
    respuestas = {"verb tenses": TV_BUENOS, "prepositions": PREP_BUENOS}

    def responder(mensajes):
        contenido = mensajes[-1]["content"]
        assert "Real mistakes" not in contenido and "Context the learner" not in contenido
        for clave, ejs in respuestas.items():
            if f"Target weakness: {clave}" in contenido:
                return js(ejs)
        return js([
            {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": "She is ___ engineer.",
             "respuestas_validas": ["an"], "explicacion_es": "an."},
        ])

    p = Generador(LLMFalso(responder), max_rondas=0).generar(perfil(), modo="generico")
    assert p.metadatos.modo == "generico"
    assert not any(e.frase_del_usuario for e in p.ejercicios)
    assert {e.debilidad for e in p.ejercicios} == {"tiempos_verbales", "preposiciones", "articulos_determinantes"}


def test_verificacion_de_nivel_regenera():
    dificil = [dict(e, enunciado=e["enunciado"].replace("park", "sophisticated park")) for e in TV_BUENOS[:2]] + TV_BUENOS[2:]
    c2 = np.array([0, 0, 0, 0, 0, 1.0])
    b1 = np.array([0, 0, 1.0, 0, 0, 0])
    est = EstimadorFijo(lambda t: c2 if "sophisticated" in t else b1)
    llm = LLMFalso([js(dificil), js(TV_BUENOS)])
    p = Generador(llm, estimador=est).generar(perfil())
    assert p.metadatos.nivel_ejercicios == 2.0
    assert "too difficult" in llm.llamadas[1][-1]["content"]


def test_ejercicio_desde_evidencia_insercion_y_borrado():
    ins = evidencia_tv().model_copy(update={"fragmento": "", "correccion": "the"})
    assert "Falta «the»" in ejercicio_desde_evidencia(ins, "articulos_determinantes", "x").explicacion_es
    bor = evidencia_tv().model_copy(update={"fragmento": "the", "correccion": ""})
    assert "Sobra «the»" in ejercicio_desde_evidencia(bor, "articulos_determinantes", "x").explicacion_es


def test_texto_para_nivel():
    ejs = [EjercicioLLM(**TV_BUENOS[0]), EjercicioLLM(**TV_BUENOS[2])]
    assert texto_para_nivel(ejs) == "Yesterday I went to the park. I saw him yesterday."


# --------------------------------------------------------------- Prompts


def test_prompt_incluye_evidencias_tema_y_nivel():
    m = construir_mensajes(perfil(), "tiempos_verbales", 2, 2, evidencias=[evidencia_tv()])
    contenido = m[-1]["content"]
    assert m[0]["role"] == "system"
    assert "B1" in contenido and "We arrived at the cinema at eight." in contenido
    assert "a trip to the cinema" in contenido
    assert 'exactly 4 exercises: 2 of type "completar" and 2 of type "corregir"' in contenido


@pytest.mark.parametrize("categoria", sorted(EJEMPLOS))
def test_los_ejemplos_del_prompt_pasan_las_verificaciones(categoria):
    ejs = [EjercicioLLM(**e) for e in EJEMPLOS[categoria]]
    assert verificar_lote(ejs, categoria) == {}
