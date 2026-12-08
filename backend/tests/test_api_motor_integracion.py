"""Integración en proceso: pasarela -> motor real (con modelos falsos), sin red ni Modal.

La pasarela usa un `httpx.ASGITransport` apuntando a la app del motor: se prueba el contrato de verdad
(esquemas, cabecera de secreto, sesión opaca, trabajos y sondeo), no un motor simulado.
"""

import time

import httpx
import pytest
from fastapi.testclient import TestClient

from gapwise.api.esquemas import EstadoServicio, EstadoTrabajo, ResultadoNivel
from gapwise.api.motor.app import crear_app as crear_motor
from gapwise.api.motor.cola import ColaTrabajos
from gapwise.api.motor.ejemplos import NOMBRE as NOMBRE_EJEMPLOS
from gapwise.api.motor.falsos import TranscriptorFalso, estimador_falso
from gapwise.api.motor.modelos import Servicios
from gapwise.api.pasarela.app import crear_app as crear_pasarela
from gapwise.api.pasarela.config import Config

SECRETO = "S3creto-compartido-de-prueba-0123456789abcdef"
CODIGO = "codigo-de-prueba-123"
ORIGEN = "http://127.0.0.1:8000"
TEXTO_ES = (
    "Ayer fui al mercado con mi hermana y compramos verduras frescas porque hacía muy buen tiempo y "
    "queríamos preparar una cena grande para todos nuestros amigos, que vienen a casa este fin de semana."
)
TEXTO_EN = (
    "Yesterday I went to the market with my sister and we bought some fresh vegetables because the "
    "weather was nice and we wanted to cook a big dinner for all of our friends."
)
EJERCICIO = {
    "id": "e1", "debilidad": "preposiciones", "tipo": "completar", "instruccion_es": "Completa.",
    "enunciado": "I live ___ London.", "respuestas_validas": ["in"], "explicacion_es": "Se usa in.",
}


def levantar(idiomas=("de", "es", "fr", "it", "pt"), secreto_motor=SECRETO):
    s = Servicios(
        clasificador=estimador_falso(list(idiomas)), etiqueta_clasificador="xlm-r", idiomas_clasificador=list(idiomas),
        transcriptor=TranscriptorFalso(), nombre_voz="falso", practica_ejemplos=True, nombre_practica=NOMBRE_EJEMPLOS,
        cola=ColaTrabajos(),
    )
    motor = crear_motor(servicios=s, secreto=secreto_motor)
    cfg = Config(secreto=SECRETO, codigo_acceso=CODIGO, motor_url="http://127.0.0.1:8001", entorno="desarrollo")
    app = crear_pasarela(cfg, transporte=httpx.ASGITransport(app=motor), ruta_web="no-existe")
    return s, TestClient(app, base_url=ORIGEN)


class Web:
    def __init__(self, cliente):
        self.c = cliente

    def post(self, ruta, **kw):
        return self.c.post(ruta, headers={"Origin": ORIGEN, **kw.pop("headers", {})}, **kw)

    def entrar_y_encender(self):
        assert self.post("/api/acceso", json={"codigo": CODIGO}).status_code == 204
        assert self.post("/api/motor/encender").status_code == 202
        fin = time.monotonic() + 5
        while time.monotonic() < fin:
            est = EstadoServicio(**self.c.get("/api/salud").json())
            if est.motor == "listo":
                return est
            time.sleep(0.02)
        raise AssertionError("el motor no quedó listo")

    def esperar(self, id_, limite_s=10.0) -> EstadoTrabajo:
        fin = time.monotonic() + limite_s
        while time.monotonic() < fin:
            r = self.c.get(f"/api/trabajos/{id_}")
            assert r.status_code == 200, r.text
            est = EstadoTrabajo(**r.json())
            if est.estado in ("listo", "error"):
                return est
            time.sleep(0.02)
        raise AssertionError("el trabajo no terminó")


@pytest.fixture
def web():
    s, cliente = levantar()
    with cliente:
        yield Web(cliente), s
    s.cola.detener(1.0)


def test_salud_muestra_idiomas_y_funciones_del_motor(web):
    w, _ = web
    est = w.entrar_y_encender()
    assert est.idiomas_nivel == ["de", "es", "fr", "it", "pt"]
    assert est.funciones.texto and est.funciones.voz and est.funciones.practica and est.funciones.calificar


def test_nivel_espanol_y_nivel_ingles_sin_ingles_en_el_modelo(web):
    w, _ = web
    w.entrar_y_encender()
    r = w.post("/api/nivel", json={"texto": TEXTO_ES})
    assert r.status_code == 200, r.text
    es = ResultadoNivel(**r.json())
    assert es.nivel == "B1" and es.idioma == "es" and es.estimador == "xlm-r"
    r = w.post("/api/nivel", json={"texto": TEXTO_EN})
    assert r.status_code == 200, r.text  # no es un error HTTP (RF-09)
    en = ResultadoNivel(**r.json())
    assert en.nivel is None and en.idioma == "en" and "no puede estimar" in en.avisos[0]


def test_calificar_pasa_por_la_pasarela(web):
    w, _ = web
    w.entrar_y_encender()
    r = w.post("/api/calificar", json={"ejercicio": EJERCICIO, "respuesta": " IN "})
    assert r.status_code == 200 and r.json()["correcta"] is True
    r = w.post("/api/calificar", json={"ejercicio": EJERCICIO, "respuesta": "on"})
    assert r.status_code == 200 and r.json()["correcta"] is False


def test_practica_de_ejemplos_de_punta_a_punta(web):
    w, _ = web
    w.entrar_y_encender()
    r = w.post("/api/practica", json={"categorias": ["preposiciones", "tiempos_verbales"], "nivel": "B1"})
    assert r.status_code == 202, r.text
    est = w.esperar(r.json()["id"])
    assert est.estado == "listo", est
    assert est.practica.metadatos.modelo == "ejemplos-desarrollo"
    assert {e.debilidad for e in est.practica.ejercicios} == {"preposiciones", "tiempos_verbales"}
    # Un segundo trabajo de la misma sesión ya puede crearse al terminar el primero
    assert w.post("/api/practica", json={"categorias": [], "nivel": "A2", "modo": "generico"}).status_code == 202


def test_voz_de_punta_a_punta_con_tipo_base(web):
    from test_api_motor import wav

    w, s = web
    w.entrar_y_encender()
    r = w.post("/api/voz", params={"idioma": "auto", "modo_mixto": "true"}, content=wav(2.0),
               headers={"Content-Type": "audio/wav; codecs=1"})
    assert r.status_code == 202, r.text
    est = w.esperar(r.json()["id"])
    assert est.estado == "listo" and est.voz.transcripcion.texto and est.voz.fluidez is not None
    assert s.transcriptor.llamadas[0]["modo_mixto"] is True


def test_secreto_distinto_en_el_motor_da_error_motor():
    s, cliente = levantar(secreto_motor="otro-secreto-distinto-0123456789abcdefghij")
    with cliente:
        w = Web(cliente)
        assert w.post("/api/acceso", json={"codigo": CODIGO}).status_code == 204
        w.post("/api/motor/encender")
        time.sleep(0.3)
        assert w.post("/api/nivel", json={"texto": TEXTO_ES}).status_code in (502, 503)
    s.cola.detener(1.0)
