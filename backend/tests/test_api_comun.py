import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from gapwise.api.comun import limites
from gapwise.api.comun.errores import ERRORES, ErrorApiHttp, instalar_manejadores
from gapwise.api.comun.secreto import CABECERA, cabeceras_motor, exigir_secreto, leer_secreto, secretos_coinciden


def test_limites_clave():
    assert limites.TEXTO_MAX == 6000 and limites.AUDIO_MAX_BYTES == 10 * 1024 * 1024
    assert (limites.CATEGORIAS_MIN, limites.CATEGORIAS_MAX) == (1, 3)
    assert limites.COLA_MAX == 6 and limites.INTENTOS_MAX == 5


def test_limite_proceso_con_y_sin_variables():
    assert limites.limite_proceso_s("voz", {}) == 120.0
    assert limites.limite_proceso_s("practica", {"GAPWISE_LIMITE_PRACTICA_S": "90"}) == 90.0
    assert limites.limite_proceso_s("texto", {"GAPWISE_LIMITE_TEXTO_S": "basura"}) == 15.0
    assert limites.limite_proceso_s("texto", {"GAPWISE_LIMITE_TEXTO_S": "-3"}) == 15.0
    assert limites.plazo_total_trabajo_s("voz", {}) == 240 + 120 + 15
    with pytest.raises(ValueError):
        limites.limite_proceso_s("otro", {})


def test_todos_los_errores_tienen_mensaje_en_espanol():
    for codigo, (estado, mensaje) in ERRORES.items():
        assert 400 <= estado <= 599 and mensaje.endswith((".", "»."))
    with pytest.raises(ValueError):
        ErrorApiHttp("no_existe")


def test_secretos_coinciden():
    assert secretos_coinciden("abc", "abc")
    assert not secretos_coinciden("abc", "abd")
    assert not secretos_coinciden(None, "abc") and not secretos_coinciden("", "") and not secretos_coinciden("a", None)
    assert secretos_coinciden("clavé", "clavé")  # no ASCII no debe lanzar TypeError


def test_leer_secreto():
    assert leer_secreto({"GAPWISE_MOTOR_SECRETO": " s "}) == "s"
    assert leer_secreto({}) is None and leer_secreto({"GAPWISE_MOTOR_SECRETO": "  "}) is None
    assert cabeceras_motor("s") == {CABECERA: "s"}


def _app_motor(secreto):
    app = FastAPI()
    instalar_manejadores(app)
    llamadas = []

    @app.get("/motor/salud", dependencies=[Depends(exigir_secreto(lambda: secreto))])
    def salud():
        llamadas.append(1)
        return {"ok": True}

    return TestClient(app), llamadas


def test_dependencia_exige_secreto_y_no_procesa_sin_el():
    cliente, llamadas = _app_motor("secreto-largo")
    for cabeceras in ({}, {CABECERA: "otro"}, {CABECERA: ""}):
        r = cliente.get("/motor/salud", headers=cabeceras)
        assert r.status_code == 401 and r.json()["codigo"] == "firma_invalida"
    assert llamadas == []
    assert cliente.get("/motor/salud", headers={CABECERA: "secreto-largo"}).json() == {"ok": True}


def test_sin_secreto_configurado_nunca_acepta():
    cliente, llamadas = _app_motor(None)
    assert cliente.get("/motor/salud").status_code == 401
    assert cliente.get("/motor/salud", headers={CABECERA: ""}).status_code == 401
    assert llamadas == []
