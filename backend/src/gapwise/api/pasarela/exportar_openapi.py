"""Exporta el OpenAPI de la pasarela, que es el contrato del frontend.

    .venv\\Scripts\\python.exe -m gapwise.api.pasarela.exportar_openapi --salida frontend/openapi.json

Sin `--salida` escribe en la salida estándar. Con `--salida` el archivo queda en UTF-8 sin BOM y con
saltos de línea `\\n`, igual en Windows y Linux (en PowerShell, `>` no sirve: cambia la codificación).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def generar_texto() -> str:
    from gapwise.api.pasarela.app import app

    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argumentos: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--salida", type=Path, default=None, help="archivo de salida (por defecto, stdout)")
    args = parser.parse_args(argumentos)
    texto = generar_texto()
    if args.salida is None:
        sys.stdout.buffer.write(texto.encode("utf-8"))
    else:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        with open(args.salida, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
