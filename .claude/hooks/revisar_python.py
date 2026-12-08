"""Hook PostToolUse: compila el .py que Claude acaba de editar y le devuelve el error si no compila.

Solo usa la biblioteca estándar, así que funciona aunque no exista .venv.
Código de salida 2 = el error se le muestra a Claude para que lo corrija.
"""

import json
import py_compile
import sys

try:
    datos = json.load(sys.stdin)
except Exception:
    sys.exit(0)

ruta = (datos.get("tool_input") or {}).get("file_path", "")
if not ruta.endswith(".py"):
    sys.exit(0)

try:
    py_compile.compile(ruta, doraise=True)
except py_compile.PyCompileError as e:
    print(f"Error de sintaxis en {ruta}:\n{e.msg}", file=sys.stderr)
    sys.exit(2)
except FileNotFoundError:
    pass
sys.exit(0)
