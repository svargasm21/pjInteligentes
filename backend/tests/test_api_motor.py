"""Motor (F3): rutas del contrato con modelos falsos (sin GPU, sin descargas, sin Modal).

Estilo de `tests/test_demo.py` y `tests/test_api_pasarela.py`: `TestClient` y falsos.
"""

import io
import json
import logging
import tempfile
import threading
import time
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from gapwise.dominio.contratos import Practica, Resultado
from gapwise.dominio.categorias import CATEGORIAS_GENERICAS
from gapwise.infraestructura.llm import LLMFalso
from gapwise.api.comun import limites
from gapwise.api.esquemas import EstadoMotor, EstadoTrabajo, ResultadoNivel, TrabajoCreado
from gapwise.api.motor import audio as modulo_audio
from gapwise.api.motor.app import crear_app
from gapwise.api.motor.cola import ColaTrabajos
from gapwise.api.motor.config import ConfigMotor, ConfigMotorError, validar_secreto
from gapwise.api.motor.ejemplos import NOMBRE as NOMBRE_EJEMPLOS
from gapwise.api.motor.falsos import TranscriptorFalso, estimador_falso
from gapwise.api.motor.modelos import Servicios, servicios_falsos

SECRETO = "S3creto-del-motor-de-prueba-0123456789abcdef"
CAB = {"X-Gapwise-Secreto": SECRETO}
SESION = "a" * 32
OTRA = "b" * 32

TEXTO_FR = (
    "Je vais à la plage avec mes amis parce que le temps est très beau aujourd'hui et que nous aimons "
    "nager dans la mer pendant que les enfants jouent sur le sable avec leurs seaux."
)
TEXTO_EN = (
    "Yesterday I went to the market with my sister and we bought some fresh vegetables because the "
    "weather was nice and we wanted to cook a big dinner for all of our friends."
)
TEXTO_DE = (
    "Gestern bin ich mit meiner Schwester auf den Markt gegangen und wir haben frisches Gemüse gekauft, "
    "weil das Wetter schön war und wir für alle unsere Freunde kochen wollten."
)
EJERCICIO = {
    "id": "e1",
    "debilidad": "preposiciones",
    "tipo": "completar",
    "instruccion_es": "Completa.",
    "enunciado": "I live ___ London.",
    "respuestas_validas": ["in"],
    "explicacion_es": "Se usa in.",
}


def wav(segundos: float, frecuencia: int = 16_000) -> bytes:
    n = int(segundos * frecuencia)
    t = np.arange(n) / frecuencia
    muestras = (0.3 * np.sin(2 * np.pi * 220 * t) * 32767).astype("<i2")
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frecuencia)
        w.writeframes(muestras.tobytes())
    return b.getvalue()


def perfil(categorias, nivel="B1") -> dict:
    return {
        "id": "web-abc123",
        "nivel_estimado": nivel,
        "nivel_objetivo": nivel,
        "debilidades": [{"categoria": c, "conteo": 0, "por_100_palabras": 0.0, "evidencias": []} for c in categorias],
        "frases_del_usuario": [],
        "tema": None,
        "fuente": "manual",
        "num_palabras": 0,
    }


def tanda(prefijo: str = "") -> str:
    return json.dumps(
        {
            "ejercicios": [
                {"tipo": "completar", "instruccion_es": "Completa.", "enunciado": f"We arrived ___ the station {prefijo}late.",
                 "respuestas_validas": ["at"], "explicacion_es": "arrive at."},
                {"tipo": "corregir", "instruccion_es": "Corrige.", "enunciado": f"I am interested on music {prefijo}.",
                 "respuestas_validas": [f"I am interested in music {prefijo}."], "explicacion_es": "interested in."},
            ]
        }
    )


def servicios(**cambios) -> Servicios:
    base = dict(
        clasificador=estimador_falso(),
        etiqueta_clasificador="falso",
        idiomas_clasificador=["de", "en", "es", "fr", "it", "pt"],
        transcriptor=TranscriptorFalso(),
        nombre_voz="transcriptor-falso",
        practica_ejemplos=True,
        nombre_practica=NOMBRE_EJEMPLOS,
        cola=ColaTrabajos(),
    )
    base.update(cambios)
    return Servicios(**base)


class Entorno:
    def __init__(self, s: Servicios):
        self.s = s
        self.app = crear_app(servicios=s, secreto=SECRETO)
        self.c = TestClient(self.app)

    def get(self, ruta, **kw):
        return self.c.get(ruta, headers=CAB, **kw)

    def post(self, ruta, **kw):
        return self.c.post(ruta, headers={**CAB, **kw.pop("headers", {})}, **kw)

    def voz(self, datos=None, tipo="audio/wav", sesion=SESION, **params):
        return self.post(
            "/motor/trabajos/voz", params={"sesion": sesion, **params}, content=wav(2.0) if datos is None else datos,
            headers={"Content-Type": tipo},
        )

    def practica(self, categorias=("preposiciones",), modo="personalizado", sesion=SESION):
        return self.post("/motor/trabajos/practica", params={"sesion": sesion}, json={"perfil": perfil(categorias), "modo": modo})

    def esperar(self, id_, sesion=SESION, limite_s=10.0) -> EstadoTrabajo:
        fin = time.monotonic() + limite_s
        while time.monotonic() < fin:
            r = self.get(f"/motor/trabajos/{id_}", params={"sesion": sesion})
            assert r.status_code == 200, r.text
            e = EstadoTrabajo(**r.json())
            if e.estado in ("listo", "error"):
                return e
            time.sleep(0.02)
        raise AssertionError("el trabajo no terminó")


@pytest.fixture
def hacer():
    creados = []

    def _hacer(**cambios) -> Entorno:
        e = Entorno(servicios(**cambios))
        creados.append(e)
        return e

    yield _hacer
    for e in creados:
        e.s.cola.detener(1.0)


@pytest.fixture
def e(hacer):
    return hacer()


# ------------------------------------------------------------- Secreto (RF-11)

RUTAS = [
    ("get", "/motor/salud", {}),
    ("post", "/motor/nivel", {"json": {"texto": "hola"}}),
    ("post", "/motor/calificar", {"json": {"ejercicio": EJERCICIO, "respuesta": "in"}}),
    ("post", "/motor/trabajos/voz", {"params": {"sesion": SESION}, "content": b"x", "headers": {"Content-Type": "audio/wav"}}),
    ("post", "/motor/trabajos/practica", {"params": {"sesion": SESION}, "json": {"perfil": perfil(["preposiciones"])}}),
    ("get", "/motor/trabajos/abc", {"params": {"sesion": SESION}}),
]


@pytest.mark.parametrize("metodo,ruta,kw", RUTAS)
@pytest.mark.parametrize("cabeceras", [{}, {"X-Gapwise-Secreto": "incorrecto"}, {"X-Gapwise-Secreto": ""}])
def test_sin_secreto_o_incorrecto_da_401_y_no_procesa(e, metodo, ruta, kw, cabeceras):
    kw = dict(kw)
    kw["headers"] = {**kw.get("headers", {}), **cabeceras}
    r = getattr(e.c, metodo)(ruta, **kw)
    assert r.status_code == 401
    assert r.json()["codigo"] == "firma_invalida"
    assert e.s.cola.en_cola == 0 and e.s.cola.procesando is None and not e.s.cola._trabajos


def test_secreto_correcto_pasa(e):
    assert e.get("/motor/salud").status_code == 200


def test_validar_secreto_exige_32_caracteres():
    with pytest.raises(ConfigMotorError):
        validar_secreto(None)
    with pytest.raises(ConfigMotorError):
        validar_secreto("corto")
    validar_secreto("x" * 32)


# ------------------------------------------------------------------- Salud


def test_salud_describe_cada_modelo(e):
    estado = EstadoMotor(**e.get("/motor/salud").json())
    assert estado.clasificador.cargado and estado.voz.cargado and estado.practica.cargado and estado.calificacion.cargado
    assert estado.idiomas_clasificador == ["de", "en", "es", "fr", "it", "pt"]
    assert estado.practica.nombre == NOMBRE_EJEMPLOS


def test_salud_degradada_dice_por_que(hacer):
    e = hacer(clasificador=None, idiomas_clasificador=[], transcriptor=None, nombre_voz=None,
              detalle_voz="faster-whisper no está instalado en este entorno.", practica_ejemplos=False,
              nombre_practica=None, calificacion=False)
    estado = EstadoMotor(**e.get("/motor/salud").json())
    assert not estado.clasificador.cargado and estado.idiomas_clasificador == []
    assert not estado.voz.cargado and "faster-whisper" in estado.voz.detalle
    assert not estado.practica.cargado and not estado.calificacion.cargado


def test_modelo_ausente_da_503_modelo_no_disponible_no_500(hacer):
    e = hacer(clasificador=None, transcriptor=None, practica_ejemplos=False, calificacion=False)
    for r in (
        e.post("/motor/nivel", json={"texto": "hola"}),
        e.post("/motor/calificar", json={"ejercicio": EJERCICIO, "respuesta": "in"}),
        e.voz(),
        e.practica(),
    ):
        assert r.status_code == 503 and r.json()["codigo"] == "modelo_no_disponible", r.text


# ------------------------------------------------------------------- Texto


def test_texto_frances_con_auto_detecta_fr(e):
    r = e.post("/motor/nivel", json={"texto": TEXTO_FR})
    assert r.status_code == 200
    res = ResultadoNivel(**r.json())
    assert res.idioma == "fr" and res.idioma_detectado == "fr"
    assert res.nivel == "B1" and res.estimador == "falso"
    assert abs(sum(res.probabilidades.values()) - 1) < 1e-6
    assert "estimación" in res.aviso_estimacion


def test_idioma_que_el_modelo_no_vio_da_nivel_none_y_aviso(hacer):
    e = hacer(clasificador=estimador_falso(["en"]), idiomas_clasificador=["en"])
    r = e.post("/motor/nivel", json={"texto": TEXTO_DE})
    assert r.status_code == 200
    res = ResultadoNivel(**r.json())
    assert res.nivel is None and res.probabilidades == {} and res.vecinos == []
    assert res.idioma == "de" and "no puede estimar" in res.avisos[0]


def test_ingles_sin_ingles_en_el_modelo_da_aviso_en_espanol_no_500(hacer):
    """El modelo real entrenado no tiene inglés: un texto en inglés no debe dar 500."""
    e = hacer(clasificador=estimador_falso(["de", "es", "fr", "it", "pt"]), idiomas_clasificador=["de", "es", "fr", "it", "pt"])
    r = e.post("/motor/nivel", json={"texto": TEXTO_EN})
    assert r.status_code == 200
    res = ResultadoNivel(**r.json())
    assert res.nivel is None and res.idioma == "en"
    assert "Inglés" in res.avisos[0] and "no puede estimar" in res.avisos[0]


def test_texto_corto_avisa_y_texto_invalido_da_422(e):
    r = e.post("/motor/nivel", json={"texto": "Hola, ¿qué tal estás hoy?"})
    assert r.status_code == 200 and any("palabras" in a for a in r.json()["avisos"])
    assert e.post("/motor/nivel", json={"texto": ""}).status_code == 422
    assert e.post("/motor/nivel", json={"texto": "x" * 6001}).status_code == 422
    cuerpo = e.post("/motor/nivel", json={"texto": "x", "idioma": "xx"})
    assert cuerpo.status_code == 422 and cuerpo.json()["codigo"] == "entrada_invalida"


def test_texto_con_plazo_vencido_da_504(hacer, monkeypatch):
    monkeypatch.setenv("GAPWISE_LIMITE_TEXTO_S", "0.2")

    class Lento:
        nombre = "lento"
        idiomas = None

        def probabilidades(self, textos):
            time.sleep(0.6)
            return np.tile([0.1, 0.1, 0.6, 0.1, 0.05, 0.05], (len(textos), 1))

    e = hacer(clasificador=Lento())
    r = e.post("/motor/nivel", json={"texto": TEXTO_EN})
    assert r.status_code == 504 and r.json()["codigo"] == "tiempo_agotado"


# ------------------------------------------------------------- Calificar


@pytest.mark.parametrize("respuesta", ["in", "In", "  IN  ", "in."])
def test_calificar_ignora_mayusculas_y_espacios(e, respuesta):
    r = e.post("/motor/calificar", json={"ejercicio": EJERCICIO, "respuesta": respuesta})
    assert r.status_code == 200
    res = Resultado(**r.json())
    assert res.correcta and res.respuesta_esperada == "in"


def test_calificar_incorrecta_y_limites(e):
    r = e.post("/motor/calificar", json={"ejercicio": EJERCICIO, "respuesta": "on"})
    assert r.status_code == 200 and not r.json()["correcta"] and "«in»" in r.json()["retroalimentacion_es"]
    assert e.post("/motor/calificar", json={"ejercicio": EJERCICIO, "respuesta": "x" * 501}).status_code == 422


# ------------------------------------------------------------------ Práctica


def test_practica_ejemplos_filtra_por_categorias_y_se_nota_que_no_es_llm(e):
    r = e.practica(["preposiciones", "tiempos_verbales"])
    assert r.status_code == 202
    creado = TrabajoCreado(**r.json())
    assert creado.tipo == "practica"
    est = e.esperar(creado.id)
    assert est.estado == "listo", est
    p = Practica(**est.practica.model_dump())
    assert {x.debilidad for x in p.ejercicios} == {"preposiciones", "tiempos_verbales"}
    assert p.metadatos.modelo == "ejemplos-desarrollo" and p.metadatos.modo == "personalizado"
    assert p.metadatos.llamadas_llm == 0 and p.nivel == "B1"
    assert any("ejemplo" in x for x in p.metadatos.errores)
    assert [x.id for x in p.ejercicios] == [f"e{i}" for i in range(1, len(p.ejercicios) + 1)]


def test_practica_generico_usa_las_categorias_genericas(e):
    est = e.esperar(e.practica(list(CATEGORIAS_GENERICAS), modo="generico").json()["id"])
    assert est.estado == "listo" and est.practica.metadatos.modo == "generico"
    assert {x.debilidad for x in est.practica.ejercicios} == set(CATEGORIAS_GENERICAS)


def test_practica_sin_ejemplos_para_la_categoria_da_error_generacion(e):
    est = e.esperar(e.practica(["ortografia"]).json()["id"])
    assert est.estado == "error" and est.error.codigo == "error_generacion" and est.practica is None


def test_practica_con_llm_pasa_por_el_generador_y_reporta_progreso(hacer):
    llm = LLMFalso(lambda m: tanda(), nombre="llm-de-prueba")
    e = hacer(practica_ejemplos=False, llm=llm, nombre_practica="llm-de-prueba",
              opciones_generador=dict(verificar=False, max_rondas_nivel=0, ejercicios_por_debilidad=2))
    est = e.esperar(e.practica(["preposiciones"]).json()["id"])
    assert est.estado == "listo", est
    assert est.practica.metadatos.modelo == "llm-de-prueba" and est.practica.metadatos.llamadas_llm >= 1
    assert est.practica.ejercicios and llm.llamadas
    # Sin inglés verificable o con él: la práctica con LLM nunca se llama "ejemplos"
    assert "ejemplos" not in est.practica.metadatos.modelo


def test_practica_llm_lento_da_tiempo_agotado(hacer, monkeypatch):
    monkeypatch.setenv("GAPWISE_LIMITE_PRACTICA_S", "0.5")

    def lento(mensajes):
        time.sleep(0.7)
        return tanda()

    e = hacer(practica_ejemplos=False, llm=LLMFalso(lento), opciones_generador=dict(verificar=False, max_rondas_nivel=0))
    est = e.esperar(e.practica(["preposiciones", "tiempos_verbales"]).json()["id"])
    assert est.estado == "error" and est.error.codigo == "tiempo_agotado"


def test_practica_valida_la_entrada(e):
    r = e.post("/motor/trabajos/practica", params={"sesion": SESION}, json={"perfil": {"id": "x"}})
    assert r.status_code == 422 and r.json()["codigo"] == "entrada_invalida"
    assert e.post("/motor/trabajos/practica", params={"sesion": "corta"}, json={"perfil": perfil(["preposiciones"])}).status_code == 422


def test_texto_sincrono_responde_mientras_una_practica_ocupa_la_cola(hacer):
    suelta = threading.Event()
    llamado = threading.Event()

    def bloqueado(mensajes):
        llamado.set()
        suelta.wait(10)
        return tanda()

    e = hacer(practica_ejemplos=False, llm=LLMFalso(bloqueado),
              opciones_generador=dict(verificar=False, max_rondas_nivel=0, ejercicios_por_debilidad=2))
    id_ = e.practica(["preposiciones"]).json()["id"]
    assert llamado.wait(5)
    assert e.s.cola.procesando == "practica"
    inicio = time.monotonic()
    r = e.post("/motor/nivel", json={"texto": TEXTO_EN})
    assert r.status_code == 200 and time.monotonic() - inicio < 5
    est = EstadoTrabajo(**e.get(f"/motor/trabajos/{id_}", params={"sesion": SESION}).json())
    assert est.estado == "procesando" and est.progreso
    suelta.set()
    assert e.esperar(id_).estado == "listo"


# --------------------------------------------------------------------- Voz


def test_voz_wav_de_2_s_devuelve_transcripcion_fluidez_y_nivel(e):
    r = e.voz(modo_mixto="true", idioma="auto")
    assert r.status_code == 202
    creado = TrabajoCreado(**r.json())
    assert creado.tipo == "voz" and creado.estado in ("en_cola", "procesando", "listo")
    est = e.esperar(creado.id)
    assert est.estado == "listo", est
    v = est.voz
    assert v.transcripcion.texto.startswith("I went") and v.transcripcion.idioma == "en"
    assert v.fluidez.palabras_por_minuto > 0 and v.fluidez.pausas_largas >= 0 and v.fluidez.muletillas == 0
    assert v.nivel.nivel == "B1" and v.idiomas_por_tiempo == {"en": 5.0}
    assert e.s.transcriptor.llamadas[0]["modo_mixto"] is True  # RF-18


def test_voz_marca_muletillas(hacer):
    e = hacer(transcriptor=TranscriptorFalso(texto="well um I think uh that it is fine"))
    est = e.esperar(e.voz().json()["id"])
    marcadas = [p.texto for p in est.voz.transcripcion.palabras if p.es_muletilla]
    assert marcadas == ["um", "uh"] and est.voz.fluidez.muletillas == 2


def test_voz_acepta_el_tipo_base_y_con_parametros(e):
    for tipo in ("audio/wav", "audio/x-wav", "AUDIO/WAV", "audio/wav; codecs=1"):
        e.s.cola._trabajos.clear()
        assert e.voz(tipo=tipo).status_code == 202, tipo


def test_voz_ingles_sin_ingles_en_el_modelo_no_tumba_el_trabajo(hacer):
    e = hacer(clasificador=estimador_falso(["es"]), idiomas_clasificador=["es"])
    est = e.esperar(e.voz().json()["id"])
    assert est.estado == "listo" and est.voz.nivel.nivel is None
    assert any("no puede estimar" in a for a in est.voz.avisos) and est.voz.transcripcion.texto


def test_voz_rechazos_de_entrada(e):
    r = e.voz(tipo="text/plain")
    assert r.status_code == 415 and r.json()["codigo"] == "audio_formato"
    r = e.voz(datos=b"0" * (limites.AUDIO_MAX_BYTES + 1))
    assert r.status_code == 413 and r.json()["codigo"] == "audio_grande"
    assert e.voz(datos=b"").status_code == 422
    assert e.post("/motor/trabajos/voz", params={"sesion": SESION, "idioma": "xx"}, content=b"x",
                  headers={"Content-Type": "audio/wav"}).status_code == 422
    assert not e.s.cola._trabajos


def test_voz_larga_corta_e_ilegible_dan_error_en_el_trabajo(e):
    for datos, codigo in ((wav(160), "audio_largo"), (wav(0.2), "audio_corto"), (b"esto no es audio", "audio_ilegible")):
        e.s.cola._trabajos.clear()
        est = e.esperar(e.voz(datos=datos).json()["id"])
        assert est.estado == "error" and est.error.codigo == codigo and est.voz is None, codigo
        assert est.error.mensaje


def test_voz_plazo_vencido_da_tiempo_agotado(hacer, monkeypatch):
    monkeypatch.setenv("GAPWISE_LIMITE_VOZ_S", "0.2")
    e = hacer(transcriptor=TranscriptorFalso(demora_s=0.5))
    est = e.esperar(e.voz().json()["id"])
    assert est.estado == "error" and est.error.codigo == "tiempo_agotado"


def test_voz_sin_voz_cargada_pero_con_sesion_distinta(e):
    id_ = e.voz().json()["id"]
    assert e.get(f"/motor/trabajos/{id_}", params={"sesion": OTRA}).status_code == 404
    assert e.get("/motor/trabajos/no-existe", params={"sesion": SESION}).json()["codigo"] == "trabajo_no_encontrado"


# ------------------------------------------------------- RF-04: sin rastro del audio


def test_rf04_el_audio_no_deja_rastro(hacer, tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("GAPWISE_LIMITE_VOZ_S", "0.3")
    caplog.set_level(logging.DEBUG)
    secreto_texto = "frase-secreta-que-no-debe-aparecer-en-logs"
    e = hacer(transcriptor=TranscriptorFalso(texto=secreto_texto))
    audio_ok = wav(2.0)
    casos = [("ok", audio_ok), ("ilegible", b"basura de audio"), ("tiempo", audio_ok)]
    for nombre, datos in casos:
        if nombre == "tiempo":
            e.s.transcriptor.demora_s = 0.6
        e.s.cola._trabajos.clear()
        id_ = e.voz(datos=datos).json()["id"]
        est = e.esperar(id_)
        assert est.estado == ("listo" if nombre == "ok" else "error"), (nombre, est)
        trabajo = e.s.cola._trabajos[id_][0]
        assert trabajo.entrada is None, nombre
    assert list(tmp_path.iterdir()) == []
    registro = caplog.text
    assert secreto_texto not in registro and audio_ok[:40].hex() not in registro and str(audio_ok[:16]) not in registro
    assert SECRETO not in registro


def test_openapi_no_tiene_parametros_para_conservar_el_audio(e):
    texto = json.dumps(e.app.openapi()).lower()
    for palabra in ("borrar_audio", "conservar", "guardar"):
        assert palabra not in texto


# --------------------------------------------------------------------- Cola


def test_un_trabajo_activo_por_sesion_y_cola_maxima(hacer):
    suelta = threading.Event()
    empezo = threading.Event()

    class Bloqueado(TranscriptorFalso):
        def transcribir(self, audio, idioma="auto", **kw):
            empezo.set()
            suelta.wait(10)
            return super().transcribir(audio, idioma, **kw)

    e = hacer(transcriptor=Bloqueado())
    primero = e.voz(sesion="1" * 32)
    assert primero.status_code == 202 and empezo.wait(5)
    r = e.voz(sesion="1" * 32)
    assert r.status_code == 409 and r.json()["codigo"] == "trabajo_en_curso"
    assert e.practica(sesion="1" * 32).status_code == 409

    posiciones = []
    for i in range(limites.COLA_MAX):  # 6 en cola mientras 1 procesa
        r = e.voz(sesion=f"{i + 2:032x}")
        assert r.status_code == 202, r.text
        posiciones.append(r.json()["posicion"])
    assert posiciones == list(range(1, limites.COLA_MAX + 1))
    r = e.voz(sesion="f" * 32)
    assert r.status_code == 503 and r.json()["codigo"] == "motor_ocupado"
    assert EstadoMotor(**e.get("/motor/salud").json()).en_cola == limites.COLA_MAX
    suelta.set()
    for t, _ in list(e.s.cola._trabajos.values()):
        e.esperar(t.id, t.sesion)


def test_la_voz_pasa_antes_que_la_practica(hacer):
    orden = []
    suelta = threading.Event()
    empezo = threading.Event()

    class Bloqueado(TranscriptorFalso):
        def transcribir(self, audio, idioma="auto", **kw):
            orden.append("voz")
            empezo.set()
            suelta.wait(10)
            return super().transcribir(audio, idioma, **kw)

    e = hacer(transcriptor=Bloqueado())
    e.voz(sesion="1" * 32)
    assert empezo.wait(5)
    p = e.practica(sesion="2" * 32).json()["id"]
    v = e.voz(sesion="3" * 32).json()
    assert e.get(f"/motor/trabajos/{p}", params={"sesion": "2" * 32}).json()["posicion"] == 2
    assert v["posicion"] == 1
    suelta.set()
    e.esperar(p, "2" * 32)


def test_espera_maxima_en_cola(hacer):
    suelta = threading.Event()
    empezo = threading.Event()

    class Bloqueado(TranscriptorFalso):
        def transcribir(self, audio, idioma="auto", **kw):
            empezo.set()
            suelta.wait(10)
            return super().transcribir(audio, idioma, **kw)

    e = hacer(transcriptor=Bloqueado(), cola=ColaTrabajos(espera_max_s=0.1))
    e.voz(sesion="1" * 32)
    assert empezo.wait(5)
    id_ = e.practica(sesion="2" * 32).json()["id"]
    time.sleep(0.3)
    suelta.set()
    est = e.esperar(id_, "2" * 32)
    assert est.estado == "error" and est.error.codigo == "motor_ocupado"


def test_los_resultados_se_borran_tras_la_retencion(hacer):
    e = hacer(cola=ColaTrabajos(retencion_s=0.2))
    id_ = e.practica().json()["id"]
    assert e.esperar(id_).estado == "listo"
    time.sleep(0.4)
    r = e.get(f"/motor/trabajos/{id_}", params={"sesion": SESION})
    assert r.status_code == 404 and r.json()["codigo"] == "trabajo_no_encontrado"


def test_excepcion_inesperada_es_error_interno_sin_contenido_en_logs(hacer, caplog):
    class Roto(TranscriptorFalso):
        def transcribir(self, audio, idioma="auto", **kw):
            raise RuntimeError("contenido-privado-123")

    e = hacer(transcriptor=Roto())
    est = e.esperar(e.voz().json()["id"])
    assert est.estado == "error" and est.error.codigo == "error_interno"
    assert "contenido-privado-123" not in caplog.text and "RuntimeError" in caplog.text


# -------------------------------------------------------------------- Audio


def test_decodificar_wav_remuestrea_y_valida_duracion():
    arr = modulo_audio.decodificar(wav(1.0, frecuencia=8000))
    assert arr.dtype == np.float32 and abs(arr.size - 16000) <= 1
    from gapwise.api.motor.cola import ErrorTrabajo

    for datos, codigo in ((wav(0.1), "audio_corto"), (wav(151), "audio_largo"), (b"RIFFxxxx", "audio_ilegible")):
        with pytest.raises(ErrorTrabajo) as exc:
            modulo_audio.decodificar(datos)
        assert exc.value.codigo == codigo


# ------------------------------------------------------------------ Config


def test_config_ejemplos_solo_en_desarrollo():
    with pytest.raises(ConfigMotorError, match="desarrollo"):
        ConfigMotor.desde_entorno({"GAPWISE_LLM": "ejemplos"})
    with pytest.raises(ConfigMotorError):
        ConfigMotor.desde_entorno({"GAPWISE_LLM": "ejemplos", "GAPWISE_ENTORNO": "produccion"})
    c = ConfigMotor.desde_entorno({"GAPWISE_LLM": "ejemplos", "GAPWISE_ENTORNO": "desarrollo"})
    assert c.llm == "ejemplos" and c.desarrollo


def test_config_valores_invalidos_y_por_defecto():
    c = ConfigMotor.desde_entorno({})
    assert c.llm == "qwen" and c.whisper_modelo == "large-v3" and c.whisper_dispositivo == "auto"
    assert c.modelo_nivel.endswith("clasificador_multilingue") and not c.falso
    for env in ({"GAPWISE_LLM": "gpt"}, {"GAPWISE_ENTORNO": "x"}, {"GAPWISE_WHISPER_DISPOSITIVO": "tpu"}):
        with pytest.raises(ConfigMotorError):
            ConfigMotor.desde_entorno(env)
    assert ConfigMotor.desde_entorno({"GAPWISE_MOTOR_FALSO": "1"}).falso


def test_servicios_falsos_funcionan_de_extremo_a_extremo():
    e = Entorno(servicios_falsos())
    try:
        assert e.post("/motor/nivel", json={"texto": TEXTO_EN}).status_code == 200
        assert e.esperar(e.practica().json()["id"]).estado == "listo"
        assert e.esperar(e.voz().json()["id"]).estado == "listo"
    finally:
        e.s.cola.detener(1.0)


def test_lifespan_sin_secreto_en_el_entorno_no_arranca(monkeypatch):
    monkeypatch.delenv("GAPWISE_MOTOR_SECRETO", raising=False)
    app = crear_app(servicios=servicios())
    with pytest.raises(ConfigMotorError):
        with TestClient(app):
            pass


def test_lifespan_con_secreto_y_servicios_arranca_y_detiene_la_cola(monkeypatch):
    monkeypatch.setenv("GAPWISE_MOTOR_SECRETO", SECRETO)
    s = servicios()
    with TestClient(crear_app(servicios=s)) as c:
        assert c.get("/motor/salud", headers=CAB).status_code == 200
        assert s.cola._hilo.is_alive()
    assert not s.cola._hilo.is_alive()
