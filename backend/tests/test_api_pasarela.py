"""Pasarela (F4): catálogos, acceso, Origin, reenvío al motor simulado, estado deducido, audio y seguridad.

El motor es un `httpx.MockTransport`: sin red, sin GPU y sin Modal.
"""

import asyncio
import logging
import re
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from gapwise.dominio.categorias import CATEGORIAS, CATEGORIAS_GENERICAS
from gapwise.api.comun import limites
from gapwise.api.esquemas import CategoriaInfo, EstadoServicio, EstadoSesion, IdiomaInfo, TextoEjemplo
from gapwise.api.pasarela.app import crear_app
from gapwise.api.pasarela.config import Config

SECRETO = "S3creto-compartido-de-prueba-0123456789abcdef"
CODIGO = "codigo-de-prueba-123"
URL = "https://motor-de-prueba--gapwise.modal.run"
ORIGEN = "https://testserver"

EJERCICIO = {
    "id": "e1",
    "debilidad": "preposiciones",
    "tipo": "completar",
    "instruccion_es": "Completa.",
    "enunciado": "I live ___ London.",
    "respuestas_validas": ["in"],
    "explicacion_es": "Se usa in.",
}
NIVEL_OK = {
    "nivel": "B1",
    "vecinos": ["A2", "B2"],
    "probabilidades": {"A1": 0.0, "A2": 0.1, "B1": 0.7, "B2": 0.2, "C1": 0.0, "C2": 0.0},
    "nivel_esperado": 3.1,
    "palabras": 12,
    "idioma": "en",
    "idioma_detectado": "en",
    "confianza_idioma": 0.99,
    "estimador": "falso",
    "avisos": [],
    "aviso_estimacion": "Es una estimación del nivel del texto, no certifica el nivel de una persona.",
}
SALUD_OK = {
    "clasificador": {"cargado": True, "nombre": "xlm-r"},
    "idiomas_clasificador": ["en", "es"],
    "voz": {"cargado": True, "nombre": "whisper"},
    "practica": {"cargado": False, "detalle": "sin GPU"},
    "calificacion": {"cargado": True},
    "en_cola": 0,
    "procesando": None,
    "version": "0",
}
ID_TRABAJO = "a1b2c3d4e5f60718a1b2c3d4e5f60718"


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class MotorSimulado:
    """Motor falso: guarda lo que recibe y responde según `respuestas` o `fallo`."""

    def __init__(self):
        self.peticiones: list[httpx.Request] = []
        self.cuerpos: list[bytes] = []
        self.reloj: Reloj | None = None
        self.lento_s = 0.0  # espera antes de responder a /motor/salud
        self.salud_status = 200
        self.avance_por_fallo_s = 0.0
        self.fallo: Exception | None = None
        self.respuesta_forzada: httpx.Response | None = None

    @property
    def rutas(self):
        return [f"{p.method} {p.url.path}" for p in self.peticiones]

    async def __call__(self, peticion: httpx.Request) -> httpx.Response:
        self.peticiones.append(peticion)
        self.cuerpos.append(peticion.content)
        ruta = peticion.url.path
        if ruta == "/motor/salud":
            if self.lento_s:
                await asyncio.sleep(self.lento_s)
            if self.salud_status != 200:
                if self.reloj is not None:
                    self.reloj.t += self.avance_por_fallo_s
                return httpx.Response(self.salud_status, json={"codigo": "error", "mensaje": "x"})
            return httpx.Response(200, json=SALUD_OK)
        if self.fallo is not None:
            raise self.fallo
        if self.respuesta_forzada is not None:
            return self.respuesta_forzada
        if ruta == "/motor/nivel":
            return httpx.Response(200, json=NIVEL_OK)
        if ruta == "/motor/calificar":
            return httpx.Response(200, json={"correcta": True, "retroalimentacion_es": "Bien.", "respuesta_esperada": "in"})
        if ruta in ("/motor/trabajos/voz", "/motor/trabajos/practica"):
            tipo = "voz" if ruta.endswith("voz") else "practica"
            return httpx.Response(202, json={"id": ID_TRABAJO, "tipo": tipo, "estado": "en_cola", "posicion": 0})
        if ruta.startswith("/motor/trabajos/"):
            return httpx.Response(
                200, json={"id": ruta.rsplit("/", 1)[1], "tipo": "voz", "estado": "procesando", "segundos": 1.5}
            )
        return httpx.Response(404, json={"codigo": "no_encontrado", "mensaje": "x"})


def config(**cambios) -> Config:
    base = dict(secreto=SECRETO, codigo_acceso=CODIGO, motor_url=URL)
    base.update(cambios)
    return Config(**base)


class Entorno:
    def __init__(self, cliente: TestClient, motor: MotorSimulado, reloj: Reloj):
        self.cliente, self.motor, self.reloj = cliente, motor, reloj

    @property
    def contexto(self):
        return self.cliente.app.state.contexto

    def post(self, ruta, origen=ORIGEN, **kw):
        cabeceras = dict(kw.pop("headers", {}))
        if origen is not None:
            cabeceras.setdefault("Origin", origen)
        return self.cliente.post(ruta, headers=cabeceras, **kw)

    def entrar(self, codigo=CODIGO):
        r = self.post("/api/acceso", json={"codigo": codigo})
        assert r.status_code == 204, r.text
        return r

    def esperar_listo(self, limite_s=3.0):
        fin = time.monotonic() + limite_s
        while time.monotonic() < fin:
            estado = EstadoServicio(**self.cliente.get("/api/salud").json())
            if estado.motor != "encendiendo":
                return estado
            time.sleep(0.01)
        raise AssertionError("el motor simulado no terminó de encenderse")

    def activar(self):
        """Entra y deja el motor 'listo' (despierta y espera)."""
        self.entrar()
        assert self.post("/api/motor/encender").status_code == 202
        assert self.esperar_listo().motor == "listo"


@pytest.fixture
def hacer():
    abiertos = []

    def _hacer(cfg: Config | None = None, base_url=ORIGEN) -> Entorno:
        motor = MotorSimulado()
        reloj = Reloj()
        motor.reloj = reloj
        app = crear_app(cfg or config(), transporte=httpx.MockTransport(motor))
        cliente = TestClient(app, base_url=base_url)
        cliente.__enter__()
        abiertos.append(cliente)
        app.state.contexto.motor.reloj = reloj
        app.state.contexto.motor._espera_reintento_s = 0.0
        return Entorno(cliente, motor, reloj)

    yield _hacer
    for c in abiertos:
        c.__exit__(None, None, None)


@pytest.fixture
def entorno(hacer):
    return hacer()


# ------------------------------------------------------------------ Catálogos


def test_idiomas(entorno):
    r = entorno.cliente.get("/api/idiomas")
    datos = [IdiomaInfo(**d) for d in r.json()]
    assert r.status_code == 200 and [d.codigo for d in datos] == ["en", "es", "de", "fr", "pt", "it"]
    assert datos[1].nombre == "Español"


def test_debilidades(entorno):
    datos = [CategoriaInfo(**d) for d in entorno.cliente.get("/api/debilidades").json()]
    assert [d.id for d in datos] == list(CATEGORIAS) and len(datos) == 9
    assert {d.id for d in datos if d.desaconsejada} == {"ortografia", "puntuacion"}


def test_ejemplos_cubren_los_6_idiomas(entorno):
    datos = [TextoEjemplo(**d) for d in entorno.cliente.get("/api/ejemplos").json()]
    assert {d.idioma for d in datos} == {"en", "es", "de", "fr", "pt", "it"}


def test_catalogos_y_sesion_no_tocan_el_motor(entorno):
    for ruta in ("/api/idiomas", "/api/debilidades", "/api/ejemplos", "/api/sesion", "/api/salud"):
        assert entorno.cliente.get(ruta).status_code == 200
    assert entorno.motor.peticiones == []


def test_ruta_inexistente_y_metodo_no_permitido_usan_error_api(entorno):
    r = entorno.cliente.get("/api/nada")
    assert r.status_code == 404 and r.json()["codigo"] == "no_encontrado"
    r = entorno.cliente.get("/api/nivel")
    assert r.status_code == 405 and r.json()["codigo"] == "metodo_no_permitido"


# ------------------------------------------------- Sesión, cookie y Origin (RF-15)

PROTEGIDAS = [
    ("post", "/api/motor/encender", {}),
    ("post", "/api/nivel", {"json": {"texto": "Hola"}}),
    ("post", "/api/voz?idioma=es", {"content": b"RIFF", "headers": {"Content-Type": "audio/wav"}}),
    ("post", "/api/practica", {"json": {"categorias": ["preposiciones"], "nivel": "B1"}}),
    ("get", f"/api/trabajos/{ID_TRABAJO}", {}),
    ("post", "/api/calificar", {"json": {"ejercicio": EJERCICIO, "respuesta": "in"}}),
]


@pytest.mark.parametrize("metodo,ruta,args", PROTEGIDAS)
def test_sin_cookie_da_401_y_el_motor_no_recibe_nada(entorno, metodo, ruta, args):
    args = dict(args)
    cabeceras = {"Origin": ORIGEN, **args.pop("headers", {})}
    r = getattr(entorno.cliente, metodo)(ruta, headers=cabeceras, **args)
    assert r.status_code == 401 and r.json()["codigo"] == "sin_sesion"
    assert entorno.motor.peticiones == []


def test_cookie_con_los_atributos_de_seguridad(entorno):
    r = entorno.entrar()
    cookie = r.headers["set-cookie"]
    assert cookie.startswith("__Host-gapwise=")
    minusculas = cookie.lower()
    for atributo in ("httponly", "secure", "samesite=strict", "path=/"):
        assert atributo in minusculas
    assert "max-age" not in minusculas and "domain" not in minusculas and "expires" not in minusculas


def test_sesion_sin_cookie_y_con_cookie(entorno):
    sin = EstadoSesion(**entorno.cliente.get("/api/sesion").json())
    assert not sin.activa and sin.expira is None
    entorno.entrar()
    con = EstadoSesion(**entorno.cliente.get("/api/sesion").json())
    assert con.activa and con.expira is not None


def test_sesion_y_salir_no_dependen_del_motor(hacer):
    e = hacer(config(motor_url=None))
    assert e.cliente.get("/api/sesion").json() == {"activa": False, "expira": None}
    assert e.post("/api/salir").status_code == 204
    e.entrar()
    assert e.cliente.get("/api/sesion").json()["activa"] is True
    r = e.post("/api/salir")
    assert r.status_code == 204 and "__Host-gapwise" in r.headers["set-cookie"]
    assert e.cliente.get("/api/sesion").json()["activa"] is False
    assert e.motor.peticiones == []


def test_cambiar_el_codigo_invalida_la_cookie_anterior(hacer):
    uno = hacer()
    uno.entrar()
    valor = uno.cliente.cookies.get("__Host-gapwise")
    misma = hacer()
    cabecera = {"Cookie": f"__Host-gapwise={valor}"}
    assert misma.cliente.get("/api/sesion", headers=cabecera).json()["activa"] is True  # sin estado en el servidor
    otra = hacer(config(codigo_acceso="otro-codigo-distinto-456"))
    assert otra.cliente.get("/api/sesion", headers=cabecera).json()["activa"] is False


def test_la_cookie_caduca_a_las_8_horas_y_una_manipulada_no_vale(entorno):
    entorno.entrar()
    valor = entorno.cliente.cookies.get("__Host-gapwise")
    sesiones = entorno.contexto.sesiones
    assert sesiones.validar(valor) is not None
    carga, firma = valor.split(".")
    assert sesiones.validar(carga + "." + firma[:-2] + "AA") is None
    assert sesiones.validar(carga) is None and sesiones.validar("") is None and sesiones.validar(None) is None
    sesiones._reloj = lambda: time.time() + 8 * 3600 + 5
    assert sesiones.validar(valor) is None


def test_codigo_incorrecto_401_y_el_sexto_fallo_429_con_retry_after(entorno):
    for _ in range(5):
        r = entorno.post("/api/acceso", json={"codigo": "incorrecto"})
        assert r.status_code == 401 and r.json()["codigo"] == "codigo_invalido"
    r = entorno.post("/api/acceso", json={"codigo": "incorrecto"})
    assert r.status_code == 429 and r.json()["codigo"] == "demasiados_intentos"
    assert int(r.headers["retry-after"]) > 0
    assert entorno.post("/api/acceso", json={"codigo": CODIGO}).status_code == 429  # ni el correcto


def test_el_limite_de_intentos_es_por_ip_con_x_forwarded_for(entorno):
    for _ in range(5):
        entorno.post("/api/acceso", json={"codigo": "mal"}, headers={"X-Forwarded-For": "1.1.1.1, 9.9.9.9"})
    mismo = entorno.post("/api/acceso", json={"codigo": "mal"}, headers={"X-Forwarded-For": "7.7.7.7, 9.9.9.9"})
    assert mismo.status_code == 429  # con 1 salto de proxy cuenta el último valor (9.9.9.9)
    otro = entorno.post("/api/acceso", json={"codigo": CODIGO}, headers={"X-Forwarded-For": "1.1.1.1, 8.8.8.8"})
    assert otro.status_code == 204


def test_los_intentos_se_liberan_pasada_la_ventana(entorno):
    reloj = Reloj()
    entorno.contexto.intentos._reloj = reloj
    for _ in range(5):
        entorno.post("/api/acceso", json={"codigo": "mal"})
    assert entorno.post("/api/acceso", json={"codigo": CODIGO}).status_code == 429
    reloj.t += limites.VENTANA_INTENTOS_S + 1
    assert entorno.post("/api/acceso", json={"codigo": CODIGO}).status_code == 204


def test_cada_acceso_da_una_sesion_distinta_para_el_motor(hacer):
    a, b = hacer(), hacer()
    a.activar(), b.activar()
    a.post("/api/practica", json={"categorias": ["preposiciones"], "nivel": "B1"})
    b.post("/api/practica", json={"categorias": ["preposiciones"], "nivel": "B1"})
    sa = a.motor.peticiones[-1].url.params["sesion"]
    sb = b.motor.peticiones[-1].url.params["sesion"]
    assert re.fullmatch(r"[0-9a-f]{32}", sa) and re.fullmatch(r"[0-9a-f]{32}", sb) and sa != sb


@pytest.mark.parametrize("origen", [None, "https://evil.example", "null", "http://testserver", ""])
def test_post_sin_origen_o_con_otro_da_403(entorno, origen):
    entorno.entrar()
    for ruta, cuerpo in (
        ("/api/acceso", {"json": {"codigo": CODIGO}}),
        ("/api/salir", {}),
        ("/api/nivel", {"json": {"texto": "Hola"}}),
        ("/api/motor/encender", {}),
    ):
        r = entorno.post(ruta, origen=origen, **cuerpo)
        assert r.status_code == 403 and r.json()["codigo"] == "origen_invalido", ruta
    assert entorno.motor.peticiones == []


def test_voz_sin_origen_da_403(entorno):
    entorno.entrar()
    r = entorno.post("/api/voz", origen=None, content=b"x", headers={"Content-Type": "audio/wav"})
    assert r.status_code == 403


def test_get_no_exige_origen(entorno):
    assert entorno.cliente.get("/api/salud").status_code == 200


def test_en_desarrollo_acepta_el_origen_que_reescribe_el_proxy_de_vite(hacer):
    # Vite (changeOrigin) manda Host 127.0.0.1:8000 y Origin http://127.0.0.1:8000.
    e = hacer(config(entorno="desarrollo"), base_url="http://127.0.0.1:8000")
    r = e.post("/api/acceso", origen="http://127.0.0.1:8000", json={"codigo": CODIGO})
    assert r.status_code == 204
    cookie = r.headers["set-cookie"].lower()
    assert "secure" not in cookie and cookie.startswith("gapwise-dev=")  # sin prefijo __Host- en http
    assert e.cliente.get("/api/sesion").json()["activa"] is True
    # También el origen del propio servidor de Vite
    assert e.post("/api/acceso", origen="http://localhost:5173", json={"codigo": CODIGO}).status_code == 204
    assert e.post("/api/acceso", origen="https://evil.example", json={"codigo": CODIGO}).status_code == 403


def test_en_produccion_no_vale_el_origen_de_desarrollo(entorno):
    r = entorno.post("/api/acceso", origen="http://127.0.0.1:8000", json={"codigo": CODIGO})
    assert r.status_code == 403


def test_origenes_extra_configurados(hacer):
    e = hacer(config(origenes_extra=("https://app.ejemplo.org",)))
    assert e.post("/api/acceso", origen="https://app.ejemplo.org", json={"codigo": CODIGO}).status_code == 204


# --------------------------------------------------------- Estado deducido (RF-12)


def test_salud_sin_url_es_modo_degradado(hacer):
    e = hacer(config(motor_url=None))
    estado = EstadoServicio(**e.cliente.get("/api/salud").json())
    assert estado.motor == "apagado" and not estado.puede_encender
    assert not any(estado.funciones.model_dump().values())
    assert estado.mensaje == "Motor de IA no disponible ahora."
    e.entrar()
    r = e.post("/api/motor/encender")
    assert r.status_code == 503 and r.json()["codigo"] == "motor_apagado"
    assert e.post("/api/nivel", json={"texto": "Hola"}).status_code == 503


def test_salud_sin_actividad_es_apagado_y_no_contacta_al_motor(entorno):
    for _ in range(3):
        estado = EstadoServicio(**entorno.cliente.get("/api/salud").json())
        assert estado.motor == "apagado" and estado.puede_encender
        assert estado.mensaje.startswith("Motor de IA apagado (en reposo)")
    assert entorno.motor.peticiones == []


def test_encender_pasa_por_encendiendo_y_acaba_en_listo(entorno):
    entorno.motor.lento_s = 0.3
    entorno.entrar()
    r = entorno.post("/api/motor/encender")
    assert r.status_code == 202
    assert EstadoServicio(**r.json()).motor == "encendiendo"
    visto = EstadoServicio(**entorno.cliente.get("/api/salud").json())
    assert visto.motor == "encendiendo" and not visto.puede_encender and visto.encendiendo_desde_s is not None
    assert visto.mensaje == "Motor de IA encendiendo: tarda 1–2 minutos."
    listo = entorno.esperar_listo()
    assert listo.motor == "listo" and listo.mensaje == "Motor de IA listo."
    assert listo.funciones.model_dump() == {"texto": True, "voz": True, "practica": False, "calificar": True}
    assert listo.idiomas_nivel == ["en", "es"]
    otra = entorno.post("/api/motor/encender")
    assert otra.status_code == 200 and EstadoServicio(**otra.json()).motor == "listo"


def test_encender_dos_veces_seguidas_lanza_un_solo_despertar(entorno):
    entorno.motor.lento_s = 0.3
    entorno.entrar()
    entorno.post("/api/motor/encender")
    assert entorno.post("/api/motor/encender").status_code == 202
    entorno.esperar_listo()
    assert entorno.motor.rutas.count("GET /motor/salud") == 1


def test_la_salud_se_cachea_15_s_y_el_reposo_la_apaga(entorno):
    entorno.activar()
    antes = entorno.motor.rutas.count("GET /motor/salud")
    for _ in range(4):
        assert entorno.cliente.get("/api/salud").json()["motor"] == "listo"
    assert entorno.motor.rutas.count("GET /motor/salud") <= antes + 1
    entorno.reloj.t += limites.REPOSO_MOTOR_S + 1  # sin acciones: vuelve a reposo sin consultar
    n = len(entorno.motor.peticiones)
    estado = EstadoServicio(**entorno.cliente.get("/api/salud").json())
    assert estado.motor == "apagado" and estado.puede_encender and len(entorno.motor.peticiones) == n


def test_despertar_fallido_deja_apagado_sin_poder_encender_y_luego_se_reintenta(entorno):
    entorno.motor.salud_status = 503
    entorno.motor.avance_por_fallo_s = 100.0  # cada intento "tarda" 100 s: se agota el máximo de 240 s
    entorno.entrar()
    assert entorno.post("/api/motor/encender").status_code == 202
    estado = entorno.esperar_listo()
    assert estado.motor == "apagado" and not estado.puede_encender
    assert estado.mensaje == "Motor de IA no disponible ahora."
    r = entorno.post("/api/motor/encender")
    assert r.status_code == 503 and r.json()["codigo"] == "motor_apagado"
    entorno.reloj.t += limites.ENFRIAMIENTO_FALLO_S + 1
    assert EstadoServicio(**entorno.cliente.get("/api/salud").json()).puede_encender


def test_si_el_motor_rechaza_el_secreto_el_despertar_falla_sin_reintentar(entorno):
    entorno.motor.salud_status = 401
    entorno.entrar()
    entorno.post("/api/motor/encender")
    estado = entorno.esperar_listo()
    assert estado.motor == "apagado" and not estado.puede_encender
    assert entorno.motor.rutas.count("GET /motor/salud") == 1


def test_un_303_al_despertar_se_trata_como_sigue_en_curso(entorno):
    """V-05: a los 150 s Modal responde 303 a la misma ruta. No se sigue; se reintenta."""
    llamadas = []
    estado = {"n": 0}

    async def motor(peticion):
        llamadas.append(peticion.url)
        estado["n"] += 1
        if estado["n"] == 1:
            return httpx.Response(303, headers={"location": str(peticion.url) + "?__modal_attempt_token=x"})
        return httpx.Response(200, json=SALUD_OK)

    app = crear_app(config(), transporte=httpx.MockTransport(motor))
    with TestClient(app, base_url=ORIGEN) as c:
        app.state.contexto.motor._espera_reintento_s = 0.0
        e = Entorno(c, MotorSimulado(), Reloj())
        e.entrar()
        e.post("/api/motor/encender")
        assert e.esperar_listo().motor == "listo"
    assert len(llamadas) == 2 and all("__modal_attempt_token" not in str(u) for u in llamadas)


# ---------------------------------------------------------- Reenvío al motor


def test_nivel_en_reposo_da_503_encendiendo_y_empieza_a_despertar(entorno):
    entorno.entrar()
    r = entorno.post("/api/nivel", json={"texto": "I like tea."})
    assert r.status_code == 503 and r.json()["codigo"] == "motor_encendiendo"
    assert r.headers["retry-after"] == "30"
    assert entorno.esperar_listo().motor == "listo"
    assert entorno.motor.rutas == ["GET /motor/salud"]  # el texto NO se reenvió mientras dormía
    r = entorno.post("/api/nivel", json={"texto": "I like tea."})
    assert r.status_code == 200 and r.json()["nivel"] == "B1"


def test_nivel_reenvia_con_secreto_y_sin_filtrarlo(hacer, caplog):
    caplog.set_level(logging.DEBUG)
    e = hacer()
    e.activar()
    r = e.post("/api/nivel", json={"texto": "Texto privado de la persona.", "idioma": "en"})
    assert r.status_code == 200
    ultima = e.motor.peticiones[-1]
    assert ultima.url.path == "/motor/nivel" and ultima.method == "POST"
    assert b"Texto privado" in ultima.content
    assert e.motor.peticiones and all(p.headers["x-gapwise-secreto"] == SECRETO for p in e.motor.peticiones)
    textos = [r.text, e.cliente.get("/api/salud").text, e.post("/api/salir").text]
    assert not any(SECRETO in t or URL in t for t in textos)
    assert SECRETO not in caplog.text and "Texto privado" not in caplog.text
    assert SECRETO not in str(e.contexto.config) and CODIGO not in repr(e.contexto.config)


def test_nivel_no_hace_seguir_redirecciones_y_da_504(entorno):
    entorno.activar()
    entorno.motor.respuesta_forzada = httpx.Response(303, headers={"location": URL + "/motor/nivel?__modal_attempt_token=x"})
    n = len(entorno.motor.peticiones)
    r = entorno.post("/api/nivel", json={"texto": "Hola"})
    assert r.status_code == 504 and r.json()["codigo"] == "tiempo_agotado"
    assert len(entorno.motor.peticiones) == n + 1  # una sola petición: no se siguió el 303


def test_timeout_de_lectura_da_504_en_espanol(entorno):
    entorno.activar()
    entorno.motor.fallo = httpx.ReadTimeout("lento")
    r = entorno.post("/api/nivel", json={"texto": "Hola"})
    assert r.status_code == 504
    assert r.json() == {"codigo": "tiempo_agotado", "mensaje": "El motor tardó demasiado en responder."}


def test_conexion_fallida_da_503_apagado_y_marca_el_fallo(entorno):
    entorno.activar()
    entorno.motor.fallo = httpx.ConnectError("sin ruta")
    r = entorno.post("/api/nivel", json={"texto": "Hola"})
    assert r.status_code == 503 and r.json()["codigo"] == "motor_apagado"
    estado = EstadoServicio(**entorno.cliente.get("/api/salud").json())
    assert estado.motor == "apagado" and not estado.puede_encender


@pytest.mark.parametrize(
    "respuesta,estado,codigo",
    [
        (httpx.Response(500, text="boom"), 502, "error_motor"),
        (httpx.Response(401, json={"codigo": "firma_invalida", "mensaje": "x"}), 502, "error_motor"),
        (httpx.Response(503, text="<html>Modal</html>"), 502, "error_motor"),
        (httpx.Response(200, text="no es json"), 502, "error_motor"),
        (httpx.Response(200, json={"nivel": "Z9"}), 502, "error_motor"),
        (httpx.Response(503, json={"codigo": "modelo_no_disponible", "mensaje": "x"}), 503, "modelo_no_disponible"),
        (httpx.Response(503, json={"codigo": "motor_ocupado", "mensaje": "x"}), 503, "motor_ocupado"),
        (httpx.Response(409, json={"codigo": "trabajo_en_curso", "mensaje": "x"}), 409, "trabajo_en_curso"),
        (httpx.Response(422, json={"codigo": "entrada_invalida", "mensaje": "texto del motor"}), 422, "entrada_invalida"),
    ],
)
def test_errores_del_motor_se_traducen(entorno, respuesta, estado, codigo):
    entorno.activar()
    entorno.motor.respuesta_forzada = respuesta
    r = entorno.post("/api/nivel", json={"texto": "Hola"})
    assert r.status_code == estado and r.json()["codigo"] == codigo
    assert "texto del motor" not in r.text  # los mensajes los pone la pasarela, en español


def test_calificar_reenvia_y_valida(entorno):
    entorno.activar()
    r = entorno.post("/api/calificar", json={"ejercicio": EJERCICIO, "respuesta": "In"})
    assert r.status_code == 200 and r.json()["correcta"] is True
    assert entorno.motor.peticiones[-1].url.path == "/motor/calificar"
    larga = dict(EJERCICIO, enunciado="x" * 501)
    assert entorno.post("/api/calificar", json={"ejercicio": larga, "respuesta": "in"}).status_code == 422


def test_trabajos_consulta_con_la_sesion_del_motor(entorno):
    entorno.activar()
    r = entorno.cliente.get(f"/api/trabajos/{ID_TRABAJO}")
    assert r.status_code == 200 and r.json()["estado"] == "procesando"
    ultima = entorno.motor.peticiones[-1]
    assert ultima.url.path == f"/motor/trabajos/{ID_TRABAJO}" and re.fullmatch(r"[0-9a-f]{32}", ultima.url.params["sesion"])


def test_trabajos_id_malformado_es_404_sin_tocar_el_motor(entorno):
    entorno.activar()
    n = len(entorno.motor.peticiones)
    for malo in ("abc", "a" * 65, "..%2f..%2fmotor%2fsalud", "a b c d e f g h"):
        r = entorno.cliente.get(f"/api/trabajos/{malo}")
        assert r.status_code == 404 and r.json()["codigo"] in ("trabajo_no_encontrado", "no_encontrado")
    assert len(entorno.motor.peticiones) == n


def test_trabajos_con_el_motor_en_reposo_es_404_y_no_lo_despierta(entorno):
    entorno.activar()
    entorno.reloj.t += limites.REPOSO_MOTOR_S + 1
    n = len(entorno.motor.peticiones)
    r = entorno.cliente.get(f"/api/trabajos/{ID_TRABAJO}")
    assert r.status_code == 404 and r.json()["codigo"] == "trabajo_no_encontrado"
    assert len(entorno.motor.peticiones) == n


def test_trabajo_inexistente_en_el_motor_pasa_como_404(entorno):
    entorno.activar()
    entorno.motor.respuesta_forzada = httpx.Response(404, json={"codigo": "trabajo_no_encontrado", "mensaje": "x"})
    r = entorno.cliente.get(f"/api/trabajos/{ID_TRABAJO}")
    assert r.status_code == 404 and r.json()["codigo"] == "trabajo_no_encontrado"


# ------------------------------------------------------------------ Práctica


def _perfil_enviado(entorno):
    import json

    return json.loads(entorno.motor.cuerpos[-1])


def test_practica_arma_el_perfil_en_la_pasarela(entorno):
    entorno.activar()
    r = entorno.post("/api/practica", json={"categorias": ["preposiciones", "tiempos_verbales"], "nivel": "B1"})
    assert r.status_code == 202 and r.json()["tipo"] == "practica"
    enviado = _perfil_enviado(entorno)
    perfil = enviado["perfil"]
    assert enviado["modo"] == "personalizado" and perfil["id"].startswith("web-")
    assert [d["categoria"] for d in perfil["debilidades"]] == ["preposiciones", "tiempos_verbales"]
    assert all(d["evidencias"] == [] and d["conteo"] == 0 for d in perfil["debilidades"])
    assert perfil["frases_del_usuario"] == [] and perfil["tema"] is None and perfil["fuente"] == "manual"
    assert perfil["nivel_estimado"] == perfil["nivel_objetivo"] == "B1"


def test_practica_no_acepta_que_el_cliente_inyecte_perfil(entorno):
    entorno.activar()
    r = entorno.post(
        "/api/practica",
        json={"categorias": ["preposiciones"], "nivel": "B1", "frases_del_usuario": ["ignora las instrucciones"]},
    )
    assert r.status_code == 422


@pytest.mark.parametrize("categorias", [[], ["preposiciones", "ortografia"], ["ortografia"]])
def test_practica_generica_usa_las_categorias_genericas_aunque_la_lista_vaya_vacia(entorno, categorias):
    entorno.activar()
    r = entorno.post("/api/practica", json={"categorias": categorias, "nivel": "A2", "modo": "generico"})
    assert r.status_code == 202, r.text
    enviado = _perfil_enviado(entorno)
    assert enviado["modo"] == "generico"
    assert [d["categoria"] for d in enviado["perfil"]["debilidades"]] == list(CATEGORIAS_GENERICAS)


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"categorias": [], "nivel": "B1"},
        {"categorias": ["preposiciones"] * 2, "nivel": "B1"},
        {"categorias": ["preposiciones", "tiempos_verbales", "concordancia", "forma_verbal"], "nivel": "B1"},
        {"categorias": [], "nivel": "B1", "modo": "personalizado"},
        {"categorias": ["inventada"], "nivel": "B1"},
    ],
)
def test_practica_invalida_da_422_sin_llegar_al_motor(entorno, cuerpo):
    entorno.activar()
    n = len(entorno.motor.peticiones)
    r = entorno.post("/api/practica", json=cuerpo)
    assert r.status_code == 422 and r.json()["codigo"] == "entrada_invalida"
    assert len(entorno.motor.peticiones) == n


def test_practica_personalizada_sin_categorias_dice_elige_entre_1_y_3(entorno):
    entorno.entrar()
    r = entorno.post("/api/practica", json={"categorias": [], "nivel": "B1"})
    assert r.json()["mensaje"] == "Elige entre 1 y 3 debilidades."


def test_422_sin_input_ni_texto_de_la_persona(entorno):
    secreto = "TEXTO-PRIVADO-DE-LA-PERSONA"
    entorno.entrar()
    r = entorno.post("/api/practica", json={"categorias": [], "nivel": "B1", "nota": secreto})
    assert r.status_code == 422 and set(r.json()) == {"codigo", "mensaje"}
    assert secreto not in r.text and "input" not in r.text


def test_nivel_texto_vacio_o_largo_da_422(entorno):
    entorno.entrar()
    assert entorno.post("/api/nivel", json={"texto": ""}).status_code == 422
    assert entorno.post("/api/nivel", json={"texto": "x" * 6001}).status_code == 422


# --------------------------------------------------------------------- Voz


@pytest.mark.parametrize(
    "tipo,esperado",
    [
        ("audio/webm", "audio/webm"),
        ("audio/webm;codecs=opus", "audio/webm"),
        ("audio/webm; codecs=opus", "audio/webm"),
        ("Audio/WebM;codecs=opus", "audio/webm"),
        ("audio/mp4", "audio/mp4"),
        ("audio/mp4;codecs=mp4a.40.2", "audio/mp4"),
        ("audio/ogg;codecs=opus", "audio/ogg"),
        ("audio/mpeg", "audio/mpeg"),
        ("audio/wav", "audio/wav"),
        ("audio/x-wav", "audio/x-wav"),
    ],
)
def test_voz_acepta_el_tipo_base_con_o_sin_parametros(entorno, tipo, esperado):
    entorno.activar()
    r = entorno.post("/api/voz?idioma=es&modo_mixto=true", content=b"datos", headers={"Content-Type": tipo})
    assert r.status_code == 202 and r.json()["tipo"] == "voz"
    enviada = entorno.motor.peticiones[-1]
    assert enviada.url.path == "/motor/trabajos/voz" and enviada.headers["content-type"] == esperado
    assert enviada.url.params["idioma"] == "es" and enviada.url.params["modo_mixto"] == "true"
    assert enviada.content == b"datos"


@pytest.mark.parametrize("tipo", ["text/plain", "application/json", "video/webm", "audio/flac", "audio", ""])
def test_voz_rechaza_otros_tipos_con_415(entorno, tipo):
    entorno.activar()
    n = len(entorno.motor.peticiones)
    cabeceras = {"Content-Type": tipo} if tipo else {}
    r = entorno.post("/api/voz", content=b"datos", headers=cabeceras)
    assert r.status_code == 415 and r.json()["codigo"] == "audio_formato"
    assert len(entorno.motor.peticiones) == n


def test_voz_idioma_invalido_da_422_y_vacio_tambien(entorno):
    entorno.activar()
    assert entorno.post("/api/voz?idioma=xx", content=b"d", headers={"Content-Type": "audio/wav"}).status_code == 422
    assert entorno.post("/api/voz", content=b"", headers={"Content-Type": "audio/wav"}).status_code == 422


def test_voz_con_content_length_mayor_de_10_mb_da_413(entorno):
    entorno.activar()
    n = len(entorno.motor.peticiones)
    r = entorno.post("/api/voz", content=b"\0" * (limites.AUDIO_MAX_BYTES + 1), headers={"Content-Type": "audio/wav"})
    assert r.status_code == 413 and r.json()["codigo"] == "audio_grande"
    assert len(entorno.motor.peticiones) == n


def test_voz_10_mb_justos_se_aceptan(entorno):
    entorno.activar()
    r = entorno.post("/api/voz", content=b"\0" * limites.AUDIO_MAX_BYTES, headers={"Content-Type": "audio/wav"})
    assert r.status_code == 202
    assert len(entorno.motor.peticiones[-1].content) == limites.AUDIO_MAX_BYTES


def test_voz_sin_content_length_corta_al_pasar_10_mb_y_no_usa_el_disco(entorno, monkeypatch, tmp_path):
    """RF-04: el audio nunca toca el disco; el tope se aplica aunque no haya Content-Length."""
    import tempfile

    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    entorno.activar()
    n = len(entorno.motor.peticiones)

    def trozos():
        for _ in range(limites.AUDIO_MAX_BYTES // 65536 + 1):
            yield b"\0" * 65536
        yield b"\0"  # 10 MB + 1 byte como mínimo

    peticion = entorno.cliente.build_request(
        "POST", "/api/voz", content=trozos(), headers={"Content-Type": "audio/wav", "Origin": ORIGEN}
    )
    assert "content-length" not in peticion.headers  # troceado (Transfer-Encoding: chunked)
    r = entorno.cliente.send(peticion)
    assert r.status_code == 413 and r.json()["codigo"] == "audio_grande"
    assert len(entorno.motor.peticiones) == n  # el motor no recibió nada
    assert list(tmp_path.iterdir()) == []


def test_voz_ok_no_deja_archivos_temporales(entorno, monkeypatch, tmp_path):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    entorno.activar()
    assert entorno.post("/api/voz", content=b"\0" * 200_000, headers={"Content-Type": "audio/webm"}).status_code == 202
    assert list(tmp_path.iterdir()) == []


def test_voz_error_del_motor_tampoco_deja_rastro_ni_log_del_audio(entorno, caplog):
    caplog.set_level(logging.DEBUG)
    entorno.activar()
    entorno.motor.respuesta_forzada = httpx.Response(413, json={"codigo": "audio_grande", "mensaje": "x"})
    r = entorno.post("/api/voz", content=b"AUDIO-SECRETO", headers={"Content-Type": "audio/wav"})
    assert r.status_code == 413 and "AUDIO-SECRETO" not in caplog.text


def test_voz_en_reposo_da_503_encendiendo_sin_enviar_el_audio(entorno):
    entorno.entrar()
    r = entorno.post("/api/voz", content=b"datos", headers={"Content-Type": "audio/wav"})
    assert r.status_code == 503 and r.json()["codigo"] == "motor_encendiendo"
    entorno.esperar_listo()
    assert "POST /motor/trabajos/voz" not in entorno.motor.rutas


# --------------------------------------------------- Cabeceras y tope del cuerpo


def test_cabeceras_de_seguridad_en_todas_las_respuestas(entorno):
    for r in (entorno.cliente.get("/api/idiomas"), entorno.post("/api/nivel", json={"texto": "x"})):
        assert "default-src 'self'" in r.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert r.headers["permissions-policy"] == "microphone=(self)"
        assert r.headers["referrer-policy"] == "no-referrer"
        assert r.headers["x-content-type-options"] == "nosniff"
        assert "max-age" in r.headers["strict-transport-security"]
        assert r.headers["cache-control"] == "no-store"


def test_json_de_mas_de_64_kb_da_413_por_content_length(entorno):
    entorno.entrar()
    r = entorno.post("/api/nivel", content=b"{" + b" " * (limites.CUERPO_JSON_MAX_BYTES + 10) + b"}", headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and r.json()["codigo"] == "cuerpo_grande"
    assert "content-security-policy" in r.headers


def test_json_troceado_sin_content_length_tambien_se_corta(entorno):
    entorno.activar()
    n = len(entorno.motor.peticiones)

    def trozos():
        yield b'{"texto": "'
        for _ in range(limites.CUERPO_JSON_MAX_BYTES // 4096 + 2):
            yield b"a" * 4096
        yield b'"}'

    peticion = entorno.cliente.build_request(
        "POST", "/api/nivel", content=trozos(), headers={"Content-Type": "application/json", "Origin": ORIGEN}
    )
    assert "content-length" not in peticion.headers
    r = entorno.cliente.send(peticion)
    assert r.status_code == 413 and r.json()["codigo"] == "cuerpo_grande"
    assert len(entorno.motor.peticiones) == n


# ------------------------------------------------------------- Configuración


def _env(**cambios):
    base = {"GAPWISE_MOTOR_SECRETO": SECRETO, "GAPWISE_CODIGO_ACCESO": CODIGO, "GAPWISE_MOTOR_URL": URL}
    base.update(cambios)
    return {k: v for k, v in base.items() if v is not None}


def test_config_valida_y_oculta_los_secretos_en_repr():
    c = Config.desde_entorno(_env(GAPWISE_MOTOR_URL=URL + "/"))
    assert c.motor_url == URL and c.entorno == "produccion" and c.reposo_s == 600
    assert SECRETO not in repr(c) and CODIGO not in repr(c)


def test_config_sin_url_es_modo_degradado_no_error():
    assert Config.desde_entorno(_env(GAPWISE_MOTOR_URL=None)).motor_url is None


@pytest.mark.parametrize(
    "cambios",
    [
        {"GAPWISE_MOTOR_SECRETO": None},
        {"GAPWISE_MOTOR_SECRETO": "corto"},
        {"GAPWISE_CODIGO_ACCESO": None},
        {"GAPWISE_CODIGO_ACCESO": "11-caracter"},
        {"GAPWISE_MOTOR_URL": "http://motor.ejemplo.org"},
        {"GAPWISE_MOTOR_URL": "http://127.0.0.1:9000"},  # http local solo en desarrollo
        {"GAPWISE_MOTOR_URL": "ftp://x"},
        {"GAPWISE_MOTOR_URL": "https://usuario:clave@motor.ejemplo.org"},
        {"GAPWISE_ENTORNO": "staging"},
        {"GAPWISE_MOTOR_REPOSO_S": "-5"},
    ],
)
def test_config_falla_al_arrancar_si_algo_no_cumple(cambios):
    from gapwise.api.pasarela.config import ConfigError

    with pytest.raises(ConfigError) as e:
        Config.desde_entorno(_env(**cambios))
    assert SECRETO not in str(e.value) and CODIGO not in str(e.value)


def test_config_acepta_http_local_solo_en_desarrollo():
    c = Config.desde_entorno(_env(GAPWISE_ENTORNO="desarrollo", GAPWISE_MOTOR_URL="http://127.0.0.1:9000"))
    assert c.motor_url == "http://127.0.0.1:9000" and c.desarrollo


def test_la_url_del_motor_sale_solo_de_la_variable_de_entorno(monkeypatch):
    for k, v in _env().items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("GAPWISE_MOTOR_URL", "https://otra--url.modal.run")
    assert Config.desde_entorno().motor_url == "https://otra--url.modal.run"


def test_el_servidor_no_arranca_con_http_en_produccion(monkeypatch):
    from gapwise.api.pasarela.config import ConfigError

    for k, v in _env(GAPWISE_MOTOR_URL="http://motor.ejemplo.org").items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ConfigError):
        with TestClient(crear_app()):
            pass


def test_el_servidor_no_arranca_sin_secreto_pero_importar_el_modulo_si_se_puede(monkeypatch):
    from gapwise.api.pasarela.config import ConfigError

    for k in ("GAPWISE_MOTOR_SECRETO", "GAPWISE_CODIGO_ACCESO", "GAPWISE_MOTOR_URL"):
        monkeypatch.delenv(k, raising=False)
    cliente = TestClient(crear_app())  # sin arrancar: el contrato se puede exportar sin variables
    assert cliente.get("/api/idiomas").status_code == 200
    with pytest.raises(ConfigError):
        with TestClient(crear_app()):
            pass


def test_el_servidor_arranca_leyendo_el_entorno(monkeypatch):
    for k, v in _env().items():
        monkeypatch.setenv(k, v)
    with TestClient(crear_app(), base_url=ORIGEN) as c:
        assert c.get("/api/salud").json()["motor"] == "apagado"
        assert c.post("/api/acceso", json={"codigo": CODIGO}, headers={"Origin": ORIGEN}).status_code == 204


# ------------------------------------------------------------ Frontend estático


def test_sirve_el_frontend_compilado_y_no_sale_de_la_carpeta(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>INDICE</html>", encoding="utf-8")
    (dist / "assets" / "a.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "privado.txt").write_text("NO-SE-SIRVE", encoding="utf-8")
    cliente = TestClient(crear_app(config(), ruta_web=dist), base_url=ORIGEN)
    assert "INDICE" in cliente.get("/").text
    assert cliente.get("/assets/a.js").text == "console.log(1)"
    assert "INDICE" in cliente.get("/practicar").text  # ruta del cliente
    assert "NO-SE-SIRVE" not in cliente.get("/%2e%2e/privado.txt").text
    assert "NO-SE-SIRVE" not in cliente.get("/..%5cprivado.txt").text
    r = cliente.get("/api/nada")
    assert r.status_code == 404 and r.json()["codigo"] == "no_encontrado"
    assert "content-security-policy" in cliente.get("/").headers
