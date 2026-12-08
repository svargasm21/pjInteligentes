# CLAUDE.md

Guía para Claude Code en este repositorio. Detalle funcional en `README.md` y `DOCUMENTACION_PROYECTO.md`.

## Qué es
Gapwise: paquete Python (`backend/src/gapwise/`) que estima el nivel MCER (A1–C2) de un texto en 6 idiomas
(en, es, de, fr, pt, it), transcribe voz con Whisper y mide fluidez, y genera ejercicios con un LLM
(Qwen3) a partir de un `PerfilDebilidades`.

## Comandos (Windows, PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e "backend[dev]"          # extras: gpu, voz, demo, web
.venv\Scripts\python.exe -m spacy download en_core_web_sm
.venv\Scripts\python.exe -m pytest backend                     # todo en CPU
.venv\Scripts\python.exe -m pytest backend/tests/test_demo.py -q       # un archivo
```
Marcadores de pytest: `gpu` (se salta en CPU) y `datos` (se salta si no está FCE).

## Mapa del código
Monorepo: `backend/` (paquete Python `gapwise`, pruebas, `pyproject.toml`), `frontend/` (React),
`scripts/`, `notebooks/`, `docs/`. Dentro de `backend/src/gapwise/`, por capas:
- `dominio/`: `contratos.py` (modelos pydantic v2 compartidos: `PerfilDebilidades`, `Practica`, `Ejercicio`,
  `Resultado`, `Transcripcion`, `MedidasFluidez`; **es el contrato con la app web**: no romperlo),
  `categorias.py`, `idiomas.py`. No importa de otras capas.
- `servicios/`: `nivel/` (`probabilidades(textos) -> (n, 6)`; `clasificar.py`), `ejercicios/`
  (`generador.Generador`, `calificar.calificar`), `voz/` (`transcribir.analizar_audio`, `fluidez.py`),
  `debilidades/fce.py`.
- `infraestructura/`: `entorno.py` (`ruta_datos`, `ruta_cache`, secretos), `nlp.py` (spaCy/ERRANT una vez),
  `llm.py` (`QwenLocal`, GPU).
- `api/`: `pasarela/`, `motor/`, `comun/`, `esquemas.py`, `demo.py` (Gradio).

`dominio` y `servicios` no deben importar de `api`.

## Convenciones
- Nombres de funciones, variables, docstrings y mensajes al usuario en **español**.
- Imports pesados (torch, transformers, whisper, gradio) dentro de las funciones, no al inicio.
- Las pruebas usan modelos falsos o diminutos: nada de GPU ni descargas grandes en `backend/tests/`.
- Cifras al usuario en %, con coma decimal en la documentación.

## Reglas que no se negocian
- Proyecto académico, no comercial: los modelos entrenados por el equipo pueden incluirse en el
  repositorio (lo pide el profesor; con Git LFS por su tamaño).
- Los datos (FCE, CSV) y el audio no entran al repo (ver `.gitignore`).
- El audio de personas se borra después de transcribirlo (`borrar_audio=True`).
- El nivel es una estimación del texto, no una certificación de la persona: la UI debe decirlo.
- No subir secretos (`.env`, `GITHUB_TOKEN`, claves de API).

## App web (en construcción) — requisitos aprobados en `docs/web/requisitos.md`
- Dos servicios:
  - **Pasarela** en Render (plan gratuito, ~512 MB): frontend estático + API FastAPI ligera **sin
    modelos**. Código de acceso, reenvío al motor, estado del motor, modo degradado.
  - **Motor** en **Modal** (GPU serverless, URL HTTPS fija, escala a cero): FastAPI que envuelve
    `demo.procesar`, `Generador` y `calificar` con XLM-R/RoBERTa, Whisper y Qwen3. Pesos de modelos
    en un `modal.Volume`, nunca en git. (Kaggle/Colab descartados: bloquean o prohíben túneles.)
  - URL del motor (`GAPWISE_MOTOR_URL`) y secreto compartido (cabecera sobre HTTPS) por variables de
    entorno / Modal Secret; nunca en el repo.
  - Python: local 3.15; Render y Modal fijan 3.12 (compatibilidad de torch y faster-whisper).
- Código Python en `backend/src/gapwise/api/` (`pasarela/`, `motor/`, `comun/`; extra `web` en
  `pyproject.toml`); respuestas = modelos de `contratos.py`.
- Frontend: React + Vite + TypeScript en `frontend/` (`npm run dev`, `npm run build`, `npm test`).
- Agentes en `.claude/agents/`: `requirements-analyst` (requisitos funcionales), `webapp-architect`
  (plan y contrato de API), `ui-designer` (sistema de diseño y maquetas en `docs/web/diseno/`),
  `backend-api`, `frontend-ui` (implementa el diseño), `qa-tester`, `security-privacy-reviewer`.
- Flujo: `/levantar-requerimientos` (entrevista + `requirements-analyst` → `docs/web/requisitos.md`
  aprobado) → architect → backend y frontend en paralelo → qa-tester → security-privacy-reviewer.
