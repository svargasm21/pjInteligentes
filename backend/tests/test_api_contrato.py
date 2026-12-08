"""Contrato de la pasarela: OpenAPI versionado, imports ligeros y requisitos."""

import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from gapwise.api.pasarela.app import app
from gapwise.api.pasarela.exportar_openapi import generar_texto

RAIZ = Path(__file__).resolve().parents[1]

RUTAS_ESPERADAS = {
    ("post", "/api/acceso"),
    ("get", "/api/sesion"),
    ("post", "/api/salir"),
    ("get", "/api/salud"),
    ("post", "/api/motor/encender"),
    ("get", "/api/idiomas"),
    ("get", "/api/debilidades"),
    ("get", "/api/ejemplos"),
    ("post", "/api/nivel"),
    ("post", "/api/voz"),
    ("post", "/api/practica"),
    ("get", "/api/trabajos/{id}"),
    ("post", "/api/calificar"),
}


def test_openapi_versionado_coincide():
    archivo = RAIZ.parent / "frontend" / "openapi.json"
    assert archivo.exists(), "falta frontend/openapi.json: python -m gapwise.api.pasarela.exportar_openapi --salida frontend/openapi.json"
    assert json.loads(archivo.read_text(encoding="utf-8")) == app.openapi(), (
        "frontend/openapi.json está desactualizado: regenéralo con "
        "python -m gapwise.api.pasarela.exportar_openapi --salida frontend/openapi.json"
    )


def test_exportar_es_determinista():
    assert generar_texto() == generar_texto()
    assert json.loads(generar_texto()) == app.openapi()


def test_todas_las_rutas_de_api_md_estan_declaradas():
    declaradas = {(m, p) for p, ops in app.openapi()["paths"].items() for m in ops}
    assert declaradas == RUTAS_ESPERADAS


def test_voz_se_declara_como_binario_y_sin_multipart():
    op = app.openapi()["paths"]["/api/voz"]["post"]
    contenido = op["requestBody"]["content"]
    assert all(t.startswith("audio/") and c["schema"]["format"] == "binary" for t, c in contenido.items())
    assert {p["name"] for p in op["parameters"]} == {"idioma", "modo_mixto"}


def test_openapi_sin_parametro_para_conservar_audio():
    prohibido = re.compile(r"borrar|conserv|guardar|retener|persist", re.IGNORECASE)
    for ruta, ops in app.openapi()["paths"].items():
        for op in ops.values():
            assert not [p["name"] for p in op.get("parameters", []) if prohibido.search(p["name"])], ruta
    for nombre, esquema in app.openapi()["components"]["schemas"].items():
        assert not [c for c in esquema.get("properties", {}) if prohibido.search(c)], nombre


def test_openapi_no_expone_el_secreto_ni_la_url_del_motor():
    texto = generar_texto().lower()
    assert "x-gapwise-secreto" not in texto and "gapwise_motor" not in texto and "modal.run" not in texto


def test_importar_la_pasarela_no_carga_modelos_pesados():
    codigo = (
        "import sys, gapwise.api.pasarela.app\n"
        "pesados = ('torch', 'transformers', 'faster_whisper', 'spacy', 'errant', 'gradio', 'modal')\n"
        "print(','.join(m for m in pesados if m in sys.modules))\n"
    )
    r = subprocess.run([sys.executable, "-I", "-c", codigo], capture_output=True, text=True, check=True, cwd=RAIZ)
    assert r.stdout.strip() == ""


def test_requisitos_pasarela_coincide_con_extra_web():
    pyproject = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    web = pyproject["project"]["optional-dependencies"]["web"]
    pydantic = [d for d in pyproject["project"]["dependencies"] if d.startswith("pydantic")]
    lineas = [
        l.strip()
        for l in (RAIZ / "requisitos-pasarela.txt").read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.lstrip().startswith("#")
    ]
    assert sorted(lineas) == sorted(web + pydantic)
