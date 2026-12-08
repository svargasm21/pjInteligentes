# Plan de construcción de la app web de Gapwise

**Estado:** propuesta, versión simplificada con el motor en Modal (2026-12-07). Duración: 9 días
hábiles + 1 de holgura. Referencias: `docs/web/requisitos.md`, `docs/web/arquitectura.md` y
`docs/web/api.md`.

Reglas para todas las fases:
- `pytest` en verde en CPU (y `npm test` si toca `frontend/`).
- Nada de datos, pesos, audio ni secretos en el repo.
- Textos al usuario en español.
- Si hay que recortar, primero sale RF-20, después RF-17/RF-18, y nunca un Must.

## Calendario y paralelismo

```
Día     1     2     3     4     5     6     7     8     9     10
F0   ████                                                        equipo (+ security revisa secretos)
F1         ████                                                  backend-api
F2               ███████████████████                             frontend-ui     ┐
F3               ████████████                                    backend-api     │ en paralelo
F4               ████████████                                    backend-api (2) ┘
F5                           ████████████                        backend-api + equipo (Modal)
F6                                       ██████                  backend-api + frontend-ui
F7                                             ██████            qa-tester
F8                                                   ██████      security-privacy-reviewer
F9                                                         ████  todos (correcciones y ensayo)
```

- **F1 fija el contrato** (`esquemas.py` + `frontend/openapi.json` versionado). Desde el día 3,
  **`frontend-ui` (F2) y `backend-api` (F3 motor, F4 pasarela) trabajan en paralelo**: el frontend usa
  los tipos generados y mocks MSW, sin Python ni Modal.
- F3 y F4 son independientes entre sí (solo comparten `comun/`, que se hace en F1). Con una sola
  instancia de `backend-api`, el orden es F3 → F4, y F5 empieza el día 6.
- F5 (Modal real) solo necesita F3 en verde. F6 necesita F2, F4 y F5.

---

## F0 — Entorno, Modal "hola mundo" y verificaciones (día 1)
**Responsable:** el equipo (operador). `security-privacy-reviewer` revisa cómo se generan y guardan los
secretos.
**RF y verificaciones:** precondición de todo; V-05 (y preparación de V-02 y V-04). V-03 ya está
verificado.

Tareas:
1. **Entorno local.** Python 3.15.2 ya está instalado y las dependencias base están verificadas:
   ```powershell
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -U pip
   .venv\Scripts\python.exe -m pip install -e "backend[dev]"
   .venv\Scripts\python.exe -m spacy download en_core_web_sm
   .venv\Scripts\python.exe -m pytest
   ```
2. **Cuenta de Modal y CLI.**
   - `pip install modal` en la `.venv` y `modal setup`.
   - Si el paquete `modal` no admite Python 3.15, crear una venv aparte solo para la CLI con Python 3.12
     (`py -3.12 -m venv .venv-modal`, previa `winget install -e --id Python.Python.3.12`).
   - Nota: la imagen del contenedor usa 3.12 de todos modos.
3. **"Hola mundo" con GPU.** Un `scripts/modal_hola.py` temporal (no se versiona si lleva datos de la
   cuenta): un endpoint ASGI con `gpu="T4"` que responde `nvidia-smi` y ejecuta un `time.sleep(N)`
   configurable. Comandos: `modal deploy` y una llamada a la URL desde el navegador.
4. **V-05: verificar en la documentación de Modal y medir con el "hola mundo"** (anotar las fuentes con
   fecha en `docs/web/verificaciones.md`):
   - Créditos gratis por mes ($30) y precio por hora de la T4 (~$0,59) y de la L4; si hay un límite de
     gasto configurable.
   - **Timeout máximo de una petición HTTP a un endpoint web**, y qué pasa al superarlo (medir con
     `sleep`).
   - Tamaño máximo del cuerpo de una petición (hace falta ≥ 10 MB).
   - Nombres exactos de la API, todos usados en `modal_app.py`:
     - `App`, `Image.debian_slim(python_version=…)`, `pip_install_from_pyproject`,
       `add_local_python_source`.
     - `Volume.from_name`, `Secret.from_name`.
     - `app.cls(gpu, volumes, secrets, min_containers, max_containers, scaledown_window, timeout)`.
     - `@modal.enter`, `@modal.asgi_app`, `@modal.concurrent`.
   - Que con `max_containers=1` + concurrencia, los sondeos entran mientras otra petición o hilo usa la
     GPU, y que las peticiones solo llegan después de `@modal.enter`.
   - Si existe autenticación en el proxy de los endpoints web (para que peticiones sin token no
     despierten la GPU).
   - Que la URL se mantiene igual entre `modal deploy` sucesivos.
   - Arranque en frío del "hola mundo" (base; el real se mide en F5).
5. **Render** (V-03 ya verificado: 512 MB, 0,1 CPU, se duerme a los 15 min, ~1 min en despertar, sin
   disco): solo falta confirmar si el runtime Python nativo trae **Node** para `npm run build`. Si no,
   usar el plan B con Dockerfile.
6. **Secretos.** Generar `GAPWISE_MOTOR_SECRETO` (32 bytes) y `GAPWISE_CODIGO_ACCESO` (≥ 12
   caracteres) sin imprimirlos en archivos. Guardarlos en el Secret de Modal `gapwise-motor`, en las
   variables de Render y en un gestor de contraseñas. Confirmar que `.gitignore` cubre `.env*`.

**Criterio de aceptación:**
- `pytest` en verde en el PC (los marcados `gpu` y `datos` se saltan).
- El "hola mundo" de Modal responde por HTTPS con el nombre de la GPU T4.
- `docs/web/verificaciones.md` contesta cada punto de V-05 con fuente y fecha.
- **Si el timeout web o el tamaño de cuerpo de Modal impiden el diseño**, o si `max_containers=1` con
  concurrencia no funciona, se avisa al architect antes de F3. El plan B es `spawn` + `FunctionCall`
  (arquitectura D3).

---

## F1 — Contrato y esqueleto (día 2)
**Responsable:** `backend-api`.
**RF:** RNF-09; base de RF-01..RF-15.

Tareas:
- Extra `web = ["fastapi>=0.115", "uvicorn[standard]>=0.30", "httpx>=0.27"]` en `pyproject.toml` y
  `requisitos-pasarela.txt` (pydantic + extra `web`).
- `backend/src/gapwise/api/esquemas.py` (todo `api.md` §2) y `comun/limites.py`, `comun/errores.py`,
  `comun/secreto.py`.
- Esqueleto de la pasarela con **todas** las rutas de `api.md` §3 tipadas:
  - `idiomas`, `debilidades`, `ejemplos` y `salud` reales.
  - El resto devuelve `503 motor_apagado`.
- `frontend/openapi.json` exportado y versionado.

**Criterio de aceptación:**
- Pruebas de esquemas:
  - `SolicitudPractica` rechaza 0, 4 y categorías repetidas.
  - `ResultadoVoz` acepta una `Transcripcion` real.
  - `SolicitudCalificar` rechaza un enunciado de más de 500 caracteres.
- Una prueba falla si `frontend/openapi.json` no coincide con `app.openapi()`.
- Una prueba en un subproceso: importar la pasarela no carga `torch`, `transformers`, `faster_whisper`,
  `spacy` ni `errant`.
- El OpenAPI no tiene ningún parámetro para conservar el audio.

---

## F2 — Frontend completo contra el contrato (días 3–6) · en paralelo con F3 y F4
**Responsable:** `frontend-ui`.
**RF:** RF-02, RF-05, RF-06, RF-12, RF-13, RF-14, RF-15 (UI), RF-16..RF-19; RNF-07, RNF-08, RNF-10.

Tareas:
- Vite + React + TS en `frontend/`.
  - Scripts: `dev` (proxy de `/api` a `127.0.0.1:8000`), `build`, `test` (Vitest + Testing Library),
    `tipos` (openapi-typescript).
  - Cliente `openapi-fetch`; mocks MSW.
- Pantallas: Código → Inicio (avisos, estado del motor y botón «Encender motor de IA») → Analizar texto
  (síncrono) → Analizar voz (trabajo) → Practicar (trabajo + calificación síncrona) → Acerca de.
- Componentes:
  - `AvisoEstimacion` (RF-05).
  - `EstadoMotor`: sondeo de 15 s solo con la pestaña visible; muestra el tiempo transcurrido mientras
    está "encendiendo".
  - `BarrasProbabilidad` (% con coma decimal).
  - `ListaAvisos`.
  - `Grabador`: `MediaRecorder`, 120 s, `Blob` binario.
  - `SelectorDebilidades`: 1–3; ortografía y puntuación desaconsejadas.
  - `TarjetaEjercicio`.
  - Gancho `useTrabajo` (sondeo de 2 s, posición en la cola, progreso, plazo total).
- Ante `503 motor_encendiendo`: muestra "encendiendo" y reactiva el botón al pasar a "listo".
- Privacidad (los datos viajan a Modal y no se guardan); Acerca de con las cifras del README. La práctica
  se presenta como "práctica por tema elegido". Nada en `localStorage`.

**Criterio de aceptación (`npm test` con MSW):**
- `AvisoEstimacion` visible dentro de 360×640 junto a cualquier nivel.
- Con `motor="apagado"`:
  - Los botones de análisis y práctica están deshabilitados con el motivo.
  - «Encender» solo aparece si `puede_encender`.
  - Acerca de y el selector de debilidades funcionan.
- 0 o 4 categorías dejan el botón deshabilitado.
- `useTrabajo` se detiene en `listo` o `error` y muestra `error.mensaje`.
- Un 401 lleva a la pantalla del código.
- `dist/` no tiene URLs externas, `localStorage`, la URL del motor ni secretos.
- Foco visible y uso con teclado.

---

## F3 — Motor FastAPI en CPU con falsos (días 3–5)
**Responsable:** `backend-api`.
**RF:** RF-01..RF-04, RF-07..RF-09, RF-11, RF-14, RF-16, RF-18; RNF-06.

Tareas:
- `motor/app.py` (`crear_app(servicios)`), `modelos.py`, `falsos.py`.
  - RoBERTa con `idiomas=("en",)`; si `EstimadorTransformer` no lo declara, el motor lo asigna.
- `servicio.py`: texto y calificación síncronos; adaptador `llm_envuelto` con progreso y
  `TiempoAgotado`.
- `cola.py` (1 hilo, ≤ 6, 1 por sesión, espera de 240 s, límites por tipo, retención de 10 min).
- `audio.py` (PyAV desde `BytesIO`).
- Dependencia `X-Gapwise-Secreto` en todo `/motor/*`.

**Criterio de aceptación (`backend/tests/test_api_motor.py`, `TestClient`, falsos):**
- Sin secreto o con uno incorrecto: `401` y la cola sigue vacía (RF-11).
- Texto en francés con `auto`: `idioma="fr"` (RF-02). Con el estimador `idiomas=["en"]`, un texto en
  alemán da `nivel=None` + un aviso "no puede estimar" (RF-09).
- Práctica `["preposiciones", "tiempos_verbales"]`: todas las `debilidad` están en esas dos y
  `modo="personalizado"` (RF-07). `generico` usa `CATEGORIAS_GENERICAS` (RF-16).
- Calificar con otra mayúscula o espacios: `correcta=True` (RF-08).
- WAV sintético de 2 s generado en la prueba: `ResultadoVoz` con transcripción, idioma, palabras por
  minuto, pausas y muletillas (RF-03). `modo_mixto` llega a `analizar_audio` (RF-18).
- **RF-04 en tres casos** (éxito, audio ilegible y tiempo agotado):
  - `tmp_path` (como `TMPDIR`) queda vacío.
  - `entrada is None`.
  - `caplog` no tiene la transcripción ni bytes.
- 11 MB → `413`; `text/plain` → `415`; 160 s → error `audio_largo`.
- Un segundo trabajo de la misma sesión da `409`. El séptimo en cola da `503`. Otra `sesion` da `404`.
  Un LLM lento con un límite de 1 s da `tiempo_agotado`.
- Un texto síncrono responde mientras un trabajo de práctica falso ocupa el hilo de la cola.

---

## F4 — Pasarela completa (días 3–5) · en paralelo con F3
**Responsable:** `backend-api` (segunda instancia, o después de F3).
**RF:** RF-04, RF-10, RF-11, RF-12, RF-13, RF-15; RNF-03.

Tareas:
- `config.py`: falla al arrancar si falta el secreto, si el código tiene menos de 12 caracteres o si la
  URL no es https fuera de desarrollo.
- `sesion.py`: cookie `__Host-gapwise` de 8 h, clave derivada del código, 5 intentos por IP cada 10 min.
- Comprobación de `Origin`.
- `cliente_motor.py`: httpx con los timeouts de `api.md`, `X-Gapwise-Secreto`, sin redirects, estado
  deducido (`ultima_accion`, `ultimo_ok`, despertar en segundo plano de hasta 240 s).
- Reenvío; armado del `PerfilDebilidades`; lectura de audio con tope; cabeceras de seguridad; servir
  `frontend/dist`; manejador de 422 sin `input`.

**Criterio de aceptación (`backend/tests/test_api_pasarela.py`, motor simulado con `httpx.MockTransport`):**
- Sin cookie, `nivel`, `voz`, `practica`, `calificar`, `trabajos` y `motor/encender` dan `401` y **el
  transporte simulado no recibe nada** (RF-15).
- Cookie con `HttpOnly`, `Secure`, `SameSite=Strict` y `Path=/`. Cambiar `GAPWISE_CODIGO_ACCESO` invalida
  la cookie anterior. El sexto fallo da `429` + `Retry-After`.
- Toda petición al motor lleva `X-Gapwise-Secreto`. El secreto no aparece en `caplog`, en ninguna
  respuesta ni en `/api/salud` (RF-11).
- Salud (RF-12, RF-13):
  - Sin actividad reciente → `apagado` con `puede_encender=true` y **ninguna petición al motor**.
  - `encender` → `encendiendo` → (el simulado responde) `listo`.
  - Despertar fallido → `apagado` con `puede_encender=false`.
  - `nivel` en reposo → `503 motor_encendiendo` + `Retry-After` y empieza a despertar.
  - Un timeout de lectura simulado → `504` con el mensaje en español.
- Un audio de 10 MB + 1 byte sin `Content-Length` → `413`, y `TMPDIR` queda vacío (RF-04).
- Sin `Origin` o con otro → `403`.
- RF-10: la URL sale solo de `GAPWISE_MOTOR_URL`; `http://` en producción impide arrancar.

---

## F5 — Motor real en Modal (días 6–7)
**Responsable:** `backend-api` (escribe `backend/src/gapwise/api/motor/modal_app.py` y
`modelos.cargar_servicios`). El equipo ejecuta los comandos con su cuenta.
**RF:** RF-09, RF-10, RF-12; V-02, V-04; RNF-01, RNF-02.

Tareas:
1. `modal_app.py` según `arquitectura.md` §6, con los nombres confirmados en V-05.
2. Crear el volumen y subir los pesos propios (`modal volume put`); ejecutar `preparar_modelos` (Whisper
   y Qwen3 desde Hugging Face).
3. Crear el Secret (`modal secret create gapwise-motor …`) y desplegar (`modal deploy`). La URL va a
   `GAPWISE_MOTOR_URL` (en la pasarela local con `GAPWISE_ENTORNO=desarrollo` y, en F6, en Render).
4. **V-02:** medir el arranque en frío real (de petición a "listo"), el texto, un audio de 1 min (webm de
   Chrome y mp4 de Safari, decodificados desde memoria) y una práctica de 1 y 3 categorías en la T4.
   Ajustar `GAPWISE_LIMITE_*_S`. Si la práctica pasa de 180 s: Qwen3-4B, 3 ejercicios,
   `max_rondas_nivel=0` o `GAPWISE_MOTOR_GPU=L4`.
5. **V-04:** confirmar que XLM-R está entrenado y anotar su QWK por idioma. Si no lo está, el motor
   arranca con RoBERTa e `idiomas_nivel=["en"]`.

**Criterio de aceptación:**
- Pasarela local + motor en Modal:
  - `apagado` → «Encender» → `encendiendo` → `listo`, y la UI se actualiza en ≤ 30 s de cada cambio
    (RF-12).
  - Tras `GAPWISE_MOTOR_REPOSO_S` sin acciones, la pasarela deja de consultar y Modal escala a cero (se
    comprueba en el panel de Modal: 0 contenedores).
- Una petición sin el secreto al endpoint de Modal da `401`.
- Tiempos y QWK anotados en `docs/web/verificaciones.md`.
- Coste de la sesión de pruebas anotado.

---

## F6 — Despliegue en Render e integración (días 7–8)
**Responsables:** `backend-api` (`render.yaml`, comandos de build y start); `frontend-ui` (build de
producción y ajustes de integración).
**RF:** RF-10, RF-15; RNF-02, RNF-03, RNF-08.

Tareas:
- `render.yaml`: servicio web Python, `PYTHON_VERSION=3.12`, build y start de la arquitectura D8, y
  variables `sync: false`.
- Configurar `GAPWISE_MOTOR_URL`, `GAPWISE_MOTOR_SECRETO` y `GAPWISE_CODIGO_ACCESO` en el panel de Render.

**Criterio de aceptación:**
- Recorrido completo en Render desde un móvil de 360 px por HTTPS: código → encender → texto → voz
  grabada → práctica → calificación.
- `curl` sin cookie a `/api/nivel` → `401`.
- El HTML y JS servidos no contienen el código, el secreto ni la URL de Modal.
- Con `GAPWISE_MOTOR_URL` vacía, la app carga en modo degradado (RF-13).
- Cambiar `GAPWISE_MOTOR_URL` en el panel y esperar el reinicio hace que la pasarela use la nueva URL sin
  un commit nuevo (RF-10).

---

## F7 — QA funcional (días 8–9)
**Responsable:** `qa-tester`.
**RF:** RF-01..RF-19 (criterios Dado/Cuando/Entonces); RNF-01, RNF-06, RNF-07, RNF-08.

Tareas:
- Matriz RF → caso → resultado: automatizado donde se pueda y manual en el despliegue para voz y móvil.
- Casos:
  - Textos propios en los 6 idiomas.
  - Audio de 1 min en español.
  - Alemán con RoBERTa (RF-09).
  - Motor en reposo y despertar (RF-12, RF-13).
  - Dos usuarios a la vez (RNF-06).
- Accesibilidad básica.

**Criterio de aceptación:** todos los Must en verde o con un defecto registrado y asignado; tiempos
contrastados con RNF-01; `docs/web/qa.md`.

---

## F8 — Seguridad y privacidad (días 9–10)
**Responsable:** `security-privacy-reviewer`.
**RF:** RF-04, RF-11, RF-15; RNF-03, RNF-04, RNF-05.

Puntos a revisar:
- Borrado del audio en ambos lados.
- Logs reales de Render y de Modal sin contenido ni cabeceras.
- Ningún secreto en git (`git log -p`), en `dist/` ni en los logs.
- Comparación en tiempo constante.
- Cookie, CSRF, límite de intentos y cabeceras (CSP, Permissions-Policy).
- Exposición de la URL de Modal y riesgo de despertares abusivos (autenticación del proxy si existe;
  límite de gasto).
- Volumen privado.
- Licencias: sin FCE, sin pesos en git, Whisper MIT, ejemplos propios.

**Criterio de aceptación:** ningún hallazgo crítico ni alto abierto; `docs/web/seguridad.md`.

---

## F9 — Correcciones y ensayo de la demo (día 10)
**Responsables:** `backend-api` y `frontend-ui` (correcciones); `qa-tester` (repetir las pruebas
afectadas).

Ensayo con el procedimiento del operador:
1. Unos 20 min antes: `GAPWISE_MOTOR_CALIENTE=1` + `modal deploy`, y abrir la app (despierta Render).
2. Comprobar "listo" y repartir el código.
3. Al terminar: `GAPWISE_MOTOR_CALIENTE=0` + `modal deploy`, y confirmar en el panel 0 contenedores.

Opcional, solo si sobra tiempo: RF-20.

**Criterio de aceptación:** ensayo cronometrado sin intervención técnica, y el procedimiento escrito en
`README.md` (sección "App web").
