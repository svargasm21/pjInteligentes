# Plan de acción — App Gradio de Gapwise

## Problemas identificados que impiden el funcionamiento

| # | Archivo:Línea | Problema | Impacto |
|---|---------------|----------|---------|
| 1 | `src/gapwise/app.py:24` | `sys.path.insert(0, ...)` apunta a la raíz del repo (`pjInteligentes/`) en lugar de a `src/`. El paquete `gapwise` vive en `src/gapwise/`. | `ModuleNotFoundError: No module named 'gapwise'` |
| 2 | `src/gapwise/debilidades/diagnostico.py:279` | Llamada `annotador_errant()` pero la importación es `from gapwise.nlp import anotador_errant` (con "o"). | `NameError` al intentar usar ERRANT en diagnóstico |
| 3 | `src/gapwise/app_servicio.py:177` | Función `calificar_respuesta()` se llama a sí misma en lugar de llamar a la importada de `gapwise.ejercicios.calificar`. | Recursión infinita → crash al calificar |
| 4 | `launch_app.py:2` | Ruta de Windows hardcodeada (`E:\Backup\...`). No es portable. | App no abre en otra máquina |
| 5 | `entorno.py:144` | `ruta_datos()` local apunta a `../Gapwise` (carpeta hermana del repo), que probablemente no existe. | Los datos (FCE, CSV) no se encuentran |

---

## Correcciones aplicadas

### Fix 1 — `src/gapwise/app.py:24`

**Antes:**
```python
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
```

**Después:**
```python
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
```

Desde `src/gapwise/app.py`, subir un nivel llega a `src/`, que es donde está el paquete `gapwise/`.

### Fix 2 — `src/gapwise/debilidades/diagnostico.py:279`

**Antes:**
```python
annotador = annotador_errant()
```

**Después:**
```python
annotador = anotador_errant()
```

### Fix 3 — `src/gapwise/app_servicio.py:170-177`

**Antes:**
```python
def calificar_respuesta(
    practica: Practica,
    indice: int,
    respuesta_usuario: str,
) -> Resultado:
    """Califica la respuesta del usuario para un ejercicio dado."""
    ejercicio = practica.ejercicios[indice]
    return calificar_respuesta(ejercicio, respuesta_usuario)
```

**Después:**
```python
def calificar_respuesta(
    practica: Practica,
    indice: int,
    respuesta_usuario: str,
) -> Resultado:
    """Califica la respuesta del usuario para un ejercicio dado."""
    ejercicio = practica.ejercicios[indice]
    return calificar(ejercicio, respuesta_usuario)
```

La función ya importa `calificar` de `gapwise.ejercicios.calificar` en la línea 26, por lo que basta con usar ese nombre en lugar de recursión.

---

## Pasos para ejecutar la aplicación

### 1. Instalar dependencias (PowerShell)

```powershell
# Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Instalar dependencias del proyecto (incluye pytest, gradio, spacy, etc.)
pip install -e ".[dev]"

# Descargar modelo de spaCy para inglés
.\.venv\Scripts\python.exe -m spacy download en_core_web_sm
```

### 2. Ejecutar la app

```powershell
.\.venv\Scripts\python.exe src\gapwise\app.py
```

La app se abrirá en el navegador por defecto en `http://127.0.0.1:7860` (puerto Gradio por defecto).

### 3. Probar diagnóstico con consola (alternativa sin Gradio)

```powershell
.\.venv\Scripts\python.exe -c "
import sys
sys.path.insert(0, r'.\src')
from gapwise.app_servicio import analizar
from gapwise.nivel import EstimadorFijo
from gapwise.debilidades.diagnostico import _LLMFalsoDiagnostico

est = EstimadorFijo([0.1, 0.2, 0.5, 0.1, 0.05, 0.05])
llm = _LLMFalsoDiagnostico()

resultado = analizar(texto='I have seen him yesterday.', estimador=est, llm=llm, idioma='en')
print(f'Nivel: {resultado[\"nivel\"]}')
print(f'Perfil: {resultado[\"perfil\"]}')
"
```

---

## Notas importantes

- El diagnóstico usa `LLMFalso` (modelo falso con respuestas predefinidas) en CPU, no necesita GPU.
- Para voz real (Whisper) se necesita `faster-whisper` y un modelo descargado (opcional, la app funciona sin él).
- Para el LLM real (Qwen3-8B) se requiere GPU T4 y `pip install -e ".[gpu]"`.
- Los tests se ejecutan con `pytest` y no necesitan GPU.