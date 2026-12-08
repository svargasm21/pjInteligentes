import pathlib

import gapwise
from gapwise.infraestructura import entorno


def test_paquete_importa():
    assert gapwise.NIVELES == ("A1", "A2", "B1", "B2", "C1", "C2")


def test_ruta_datos_respeta_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("GAPWISE_DATOS", str(tmp_path))
    assert entorno.ruta_datos() == pathlib.Path(tmp_path)


def test_ruta_datos_local_apunta_a_gapwise(monkeypatch):
    monkeypatch.delenv("GAPWISE_DATOS", raising=False)
    if entorno.ENTORNO == "local":
        assert entorno.ruta_datos().name == "Gapwise"


def test_enmascarar():
    assert entorno.enmascarar(None) == "(no está)"
    assert entorno.enmascarar("abcdef1234") == "…1234"
