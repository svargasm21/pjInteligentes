from gapwise.dominio.contratos import Palabra, Transcripcion
from gapwise.servicios.voz import medir_fluidez


def transcripcion(items):
    palabras = [Palabra(texto=t, inicio=a, fin=b, es_muletilla=m) for t, a, b, m in items]
    return Transcripcion(texto=" ".join(p.texto for p in palabras), palabras=palabras)


def test_pausas_largas_con_huecos_04_06_12():
    t = transcripcion([
        ("I", 1.0, 1.2, False),
        ("went", 1.6, 2.0, False),   # hueco 0.4 -> no cuenta
        ("to", 2.6, 2.8, False),     # hueco 0.6 -> cuenta
        ("school", 4.0, 4.5, False),  # hueco 1.2 -> cuenta
    ])
    m = medir_fluidez(t)
    assert m.pausas_largas == 2
    assert m.pausa_media_s == 0.9
    assert m.tiempo_habla_s == 3.5  # 1.0 -> 4.5; el silencio inicial no cuenta
    assert m.palabras == 4
    assert m.palabras_por_minuto == round(4 / (3.5 / 60), 1)


def test_muletillas_por_texto_y_por_marca():
    t = transcripcion([
        ("So", 0.0, 0.3, False),
        ("um,", 0.4, 0.6, False),
        ("I", 0.7, 0.8, False),
        ("[UH]", 0.9, 1.0, False),
        ("eh", 1.1, 1.2, True),
        ("like", 1.3, 1.5, False),  # no cuenta
        ("it", 1.6, 1.8, False),
    ])
    m = medir_fluidez(t)
    assert m.muletillas == 3
    assert m.palabras == 4


def test_vacia_y_una_palabra():
    m = medir_fluidez(Transcripcion(texto=""))
    assert m.palabras == 0 and m.pausas_largas == 0 and m.palabras_por_minuto == 0
    m = medir_fluidez(transcripcion([("Hello", 0.5, 1.0, False)]))
    assert m.palabras == 1 and m.pausas_largas == 0 and m.tiempo_habla_s == 0.5


def test_umbral_configurable():
    t = transcripcion([("a", 0, 0.1, False), ("b", 0.4, 0.5, False)])  # hueco 0.3
    assert medir_fluidez(t, umbral=0.25).pausas_largas == 1
    assert medir_fluidez(t).pausas_largas == 0


def test_muletillas_segun_idioma_de_la_transcripcion():
    items = [("Also", 0.0, 0.3, False), ("äh", 0.4, 0.6, False), ("um", 0.7, 0.9, False), ("acht", 1.0, 1.3, False)]
    palabras = [Palabra(texto=t, inicio=a, fin=b) for t, a, b, _ in items]
    de = medir_fluidez(Transcripcion(texto="", palabras=palabras, idioma="de"))
    assert de.muletillas == 1  # "äh" sí; "um" en alemán es una preposición ("um 8 Uhr")
    en = medir_fluidez(Transcripcion(texto="", palabras=palabras, idioma="en"))
    assert en.muletillas == 1  # "um" sí; "äh" no es inglés


def test_idioma_por_palabra_tiene_prioridad():
    palabras = [Palabra(texto="euh", inicio=0, fin=0.2, idioma="fr"), Palabra(texto="hello", inicio=0.3, fin=0.6)]
    assert medir_fluidez(Transcripcion(texto="", palabras=palabras, idioma="en")).muletillas == 1
