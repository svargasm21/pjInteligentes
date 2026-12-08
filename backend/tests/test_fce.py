import pytest
from pydantic import ValidationError

from gapwise.dominio.contratos import PerfilDebilidades
from gapwise.servicios.debilidades import categoria_errant, categoria_fce
from gapwise.servicios.debilidades import fce
from gapwise.servicios.debilidades.fce import Edit, RespuestaFCE, aplicar_edits


def test_aplicar_edits_reemplazo():
    assert aplicar_edits("I saws the show.", [Edit(2, 6, "saw", "IV")]) == "I saw the show."


def test_vacio_borra_y_none_conserva():
    texto = "It was a very big disastrous!"
    borrar = Edit(7, 8, "", "UD")  # "a"
    sin_correccion = Edit(18, 28, None, "DN")
    assert aplicar_edits(texto, [borrar, sin_correccion]) == "It was  very big disastrous!"


def test_inserciones_en_el_mismo_punto_respetan_orden():
    texto = "Paul  \"I will\""
    edits = [Edit(5, 5, "said", "MV"), Edit(5, 5, ",", "MP")]
    assert aplicar_edits(texto, edits) == "Paul said, \"I will\""


def test_solapados_se_ignoran():
    texto = "abc def ghi"
    edits = [Edit(0, 7, "X", "R"), Edit(4, 7, "Y", "RN")]
    assert aplicar_edits(texto, edits) == "X ghi"


@pytest.mark.parametrize(
    "tipo, esperada",
    [
        ("TV", "tiempos_verbales"),
        ("FV(RV)", "forma_verbal"),
        ("TV(AGV)", "tiempos_verbales"),
        ("W(MD)", "orden_palabras"),
        ("ID(S)", "eleccion_palabra"),
        ("MD", "articulos_determinantes"),
        ("RT", "preposiciones"),
        ("AGN", "concordancia"),
        ("CE", None),
        (None, None),
    ],
)
def test_categoria_fce(tipo, esperada):
    assert categoria_fce(tipo) == esperada


@pytest.mark.parametrize(
    "tipo, esperada",
    [
        ("R:VERB:TENSE", "tiempos_verbales"),
        ("M:VERB:TENSE", "tiempos_verbales"),
        ("R:VERB:FORM", "forma_verbal"),
        ("R:VERB:SVA", "concordancia"),
        ("R:NOUN:NUM", "concordancia"),
        ("M:DET", "articulos_determinantes"),
        ("U:PREP", "preposiciones"),
        ("R:VERB", "eleccion_palabra"),
        ("M:VERB", None),
        ("R:WO", "orden_palabras"),
        ("R:SPELL", "ortografia"),
        ("M:PUNCT", "puntuacion"),
        ("R:OTHER", None),
        ("noop", None),
    ],
)
def test_categoria_errant(tipo, esperada):
    assert categoria_errant(tipo) == esperada


def test_nivel_por_banda_y_siguiente():
    assert fce.nivel_por_banda("2.3T") == "A2"
    assert fce.nivel_por_banda("3.1") == "B1"
    assert fce.nivel_por_banda("5.2") == "C1"
    assert fce.nivel_por_banda(None) is None
    assert fce.siguiente_nivel("B1") == "B2"
    assert fce.siguiente_nivel("C2") == "C2"


def test_nivel_invalido_se_rechaza():
    with pytest.raises(ValidationError):
        PerfilDebilidades(id="x", nivel_estimado="B3", nivel_objetivo="C1", debilidades=[])


def _respuesta_sintetica() -> RespuestaFCE:
    texto = (
        "Yesterday I go to the cinema with my friends. "
        "We arrive in the cinema at eight. "
        "The film start late and we wait in the queue. "
        "I am interested on music."
    )

    def span(palabra, desde=0):
        i = texto.index(palabra, desde)
        return i, i + len(palabra)

    edits = []
    a, b = span("go")
    edits.append(Edit(a, b, "went", "TV"))
    a, b = span("arrive")
    edits.append(Edit(a, b, "arrived", "TV"))
    a, b = span("in the cinema")
    edits.append(Edit(a, a + 2, "at", "RT"))
    a, b = span("start")
    edits.append(Edit(a, b, "started", "TV"))
    a, b = span("wait")
    edits.append(Edit(a, b, "waited", "TV"))
    a, b = span("on music")
    edits.append(Edit(a, a + 2, "in", "RT"))
    return RespuestaFCE(id="SIN1", q="1", session="s", texto=texto, edits=edits, score_old_scale="3.2")


def test_perfil_ranking_y_evidencias():
    p = fce.perfil_desde_respuesta(_respuesta_sintetica())
    assert p.nivel_estimado == "B1" and p.nivel_objetivo == "B2"
    assert [d.categoria for d in p.debilidades] == ["tiempos_verbales", "preposiciones"]
    tv = p.debilidades[0]
    assert tv.conteo == 4
    # La evidencia deja solo el error objetivo: los demas ya estan corregidos.
    ev = next(e for e in tv.evidencias if e.correccion == "arrive" or e.fragmento == "arrive")
    assert ev.oracion_con_error == "We arrive at the cinema at eight."
    assert ev.oracion_corregida == "We arrived at the cinema at eight."


def test_min_errores_filtra_categorias():
    p = fce.perfil_desde_respuesta(_respuesta_sintetica(), min_errores=3)
    assert [d.categoria for d in p.debilidades] == ["tiempos_verbales"]


@pytest.mark.datos
def test_tr1_real():
    try:
        respuestas = fce.leer_split("train")
    except FileNotFoundError:
        pytest.skip("FCE no disponible")
    tr1 = respuestas[0]
    assert tr1.id_respuesta == "TR1-1"
    corregido = aplicar_edits(tr1.texto, tr1.edits)
    assert "I saw the show's advertisement" in corregido
    assert "I saws" in tr1.texto
