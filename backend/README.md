# Backend de Gapwise

Paquete Python `gapwise`, organizado en capas:

- `dominio/`: contratos de datos, categorías de error e idiomas. No depende de las demás capas.
- `servicios/`: la lógica (nivel, voz, ejercicios, debilidades).
- `infraestructura/`: entorno de ejecución, spaCy/ERRANT y el modelo de lenguaje.
- `api/`: pasarela y motor (FastAPI), y la demo en Gradio.

Instalación y pruebas, desde la raíz del repositorio:

```powershell
.venv\Scripts\python.exe -m pip install -e "backend[dev,web]"
.venv\Scripts\python.exe -m pytest backend
```
