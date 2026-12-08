import pytest
from pydantic import ValidationError

from gapwise.dominio.contratos import Ejercicio, Palabra, Transcripcion
from gapwise.api.esquemas import (
    AVISO_ESTIMACION,
    ResultadoNivel,
    ResultadoVoz,
    SolicitudAcceso,
    SolicitudCalificar,
    SolicitudNivel,
    SolicitudPractica,
)


def _practica(categorias):
    return SolicitudPractica(categorias=categorias, nivel="B1")


def _ejercicio(**cambios):
    datos = dict(
        id="e1",
        debilidad="preposiciones",
        tipo="completar",
        instruccion_es="Completa.",
        enunciado="I live ___ London.",
        respuestas_validas=["in"],
        explicacion_es="Se usa «in» con ciudades.",
    )
    datos.update(cambios)
    return Ejercicio(**datos)


def test_practica_acepta_de_1_a_3_distintas():
    assert _practica(["preposiciones"]).modo == "personalizado"
    assert len(_practica(["preposiciones", "tiempos_verbales", "concordancia"]).categorias) == 3


@pytest.mark.parametrize(
    "categorias",
    [[], ["preposiciones", "tiempos_verbales", "concordancia", "forma_verbal"], ["preposiciones", "preposiciones"]],
)
def test_practica_rechaza_0_4_y_repetidas(categorias):
    with pytest.raises(ValidationError):
        _practica(categorias)


def test_practica_generica_permite_lista_vacia_pero_no_mas_de_3_ni_repetidas():
    assert SolicitudPractica(categorias=[], nivel="B1", modo="generico").categorias == []
    assert len(SolicitudPractica(categorias=["preposiciones"], nivel="B1", modo="generico").categorias) == 1
    with pytest.raises(ValidationError):
        SolicitudPractica(categorias=["preposiciones"] * 2, nivel="B1", modo="generico")
    with pytest.raises(ValidationError):
        SolicitudPractica(
            categorias=["preposiciones", "tiempos_verbales", "concordancia", "forma_verbal"], nivel="B1", modo="generico"
        )


def test_practica_personalizada_exige_al_menos_una():
    with pytest.raises(ValidationError, match="Elige entre 1 y 3"):
        SolicitudPractica(categorias=[], nivel="B1", modo="personalizado")


def test_practica_rechaza_categoria_desconocida_y_campos_extra():
    with pytest.raises(ValidationError):
        _practica(["inventada"])
    with pytest.raises(ValidationError):
        SolicitudPractica(categorias=["preposiciones"], nivel="B1", evidencias=[])


def test_voz_acepta_una_transcripcion_real():
    t = Transcripcion(
        texto="Hola, eh, mundo",
        palabras=[Palabra(texto="Hola,", inicio=0.0, fin=0.4), Palabra(texto="eh,", inicio=0.5, fin=0.7, es_muletilla=True)],
        idioma="es",
        prob_idioma=0.98,
        probabilidades_idioma={"es": 0.98, "en": 0.02},
        duracion_audio=2.0,
        motor="faster-whisper",
    )
    r = ResultadoVoz(transcripcion=t, idiomas_por_tiempo={"es": 1.0})
    assert r.transcripcion.palabras[1].es_muletilla and r.nivel is None and r.fluidez is None
    assert ResultadoVoz.model_validate_json(r.model_dump_json()) == r


def test_calificar_rechaza_enunciado_largo_y_respuesta_larga():
    assert SolicitudCalificar(ejercicio=_ejercicio(enunciado="a" * 500), respuesta="in").respuesta == "in"
    with pytest.raises(ValidationError):
        SolicitudCalificar(ejercicio=_ejercicio(enunciado="a" * 501), respuesta="in")
    with pytest.raises(ValidationError):
        SolicitudCalificar(ejercicio=_ejercicio(), respuesta="a" * 501)


def test_calificar_rechaza_demasiadas_respuestas_validas():
    with pytest.raises(ValidationError):
        SolicitudCalificar(ejercicio=_ejercicio(respuestas_validas=["a"] * 11), respuesta="a")
    with pytest.raises(ValidationError):
        SolicitudCalificar(ejercicio=_ejercicio(respuestas_validas=["a" * 501]), respuesta="a")


def test_nivel_limites_de_texto_e_idioma():
    assert SolicitudNivel(texto="x").idioma == "auto"
    assert SolicitudNivel(texto="x" * 6000, idioma="fr").idioma == "fr"
    for malo in ({"texto": ""}, {"texto": "   "}, {"texto": "x" * 6001}, {"texto": "x", "idioma": "ja"}):
        with pytest.raises(ValidationError):
            SolicitudNivel(**malo)


def test_acceso_limites():
    SolicitudAcceso(codigo="x" * 128)
    for malo in ("", "   ", "x" * 129):
        with pytest.raises(ValidationError):
            SolicitudAcceso(codigo=malo)


def test_resultado_nivel_none_y_aviso_fijo():
    r = ResultadoNivel(nivel=None, palabras=5, estimador="roberta (solo inglés)", avisos=["no puede estimar"])
    assert r.probabilidades == {} and r.aviso_estimacion == AVISO_ESTIMACION
    ok = ResultadoNivel(nivel="B1", vecinos=["A2", "B2"], probabilidades={"B1": 0.6, "A2": 0.4}, palabras=3, estimador="falso")
    assert ok.probabilidades["B1"] == 0.6
