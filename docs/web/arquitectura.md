# Arquitectura de la app web de Gapwise

**Estado:** propuesta, versión simplificada (2026-12-07). Basada en `docs/web/requisitos.md` (RF actuales;
RF-10..RF-13 según la simplificación que eligió el usuario: "usa la version simplificada"). El motor corre
en **Modal** ("Modal (Recomendado)"), porque V-01 salió negativo para Kaggle y Colab.
Contrato de endpoints: `docs/web/api.md`. Plan: `docs/web/plan.md`.

> **Verificar en la documentación de Modal.** Todo lo marcado **[verificar Modal]** es un nombre de
> API, un límite o un precio que este diseño **no da por hecho**: se confirma en V-05 (fase F0) antes
> de escribir `modal_app.py`.

## 1. Resumen

- **Pasarela** (Render, plan gratuito: 512 MB, 0,1 CPU, se duerme tras 15 min sin tráfico, ~1 min en
  despertar, sin disco persistente):
  - FastAPI en `backend/src/gapwise/api/pasarela/` con `PYTHON_VERSION=3.12`.
  - Sirve el frontend compilado, pide el código de acceso, valida y reenvía al motor con `httpx`.
  - Calcula el estado del motor.
  - No importa torch, transformers, whisper ni spaCy.
- **Motor** (Modal, GPU T4):
  - FastAPI en `backend/src/gapwise/api/motor/`, servida como endpoint ASGI de Modal desde
    `backend/src/gapwise/api/motor/modal_app.py`.
  - Su URL HTTPS es estable y escala a cero.
  - Carga XLM-R (o RoBERTa de respaldo), Whisper `large-v3`, Qwen3 y spaCy/ERRANT una vez por
    contenedor.
  - Los pesos están en un `modal.Volume`; el secreto, en un Secret de Modal.
- **Frontend:** React + Vite + TypeScript en `frontend/`, con tipos generados desde el OpenAPI de la pasarela.

Decisiones centrales:
1. **URL del motor = `GAPWISE_MOTOR_URL` en Render.** La URL de Modal no cambia entre despliegues, así
   que casi nunca hay que tocarla (RF-10).
2. **Secreto compartido en la cabecera `X-Gapwise-Secreto`** sobre HTTPS, comparado con
   `hmac.compare_digest` (RF-11).
3. **Texto y calificación son síncronos. Voz y práctica son trabajos asíncronos con sondeo**, en una
   cola en memoria del motor que procesa un trabajo de GPU a la vez.
4. **El audio nunca toca el disco**, ni en Render ni en Modal (RF-04).
5. **El estado del motor se deduce sin despertar la GPU**, para no gastar créditos con una pestaña
   abierta (RF-12, RF-13).

## 2. Diagrama

```mermaid
flowchart LR
    subgraph Navegador
        SPA["SPA React (frontend/dist)"]
    end
    subgraph Render["Render Free (512 MB, 0,1 CPU)"]
        P["Pasarela FastAPI<br/>- cookie de sesión firmada<br/>- límite de intentos<br/>- estado del motor deducido<br/>- reenvío con X-Gapwise-Secreto"]
    end
    subgraph Modal["Modal (app gapwise-motor)"]
        W["Endpoint ASGI HTTPS<br/>(URL estable)"]
        C["Contenedor GPU T4<br/>max_containers=1<br/>FastAPI del motor"]
        Q["Cola en memoria<br/>1 hilo GPU (voz, práctica)"]
        V[("modal.Volume<br/>gapwise-modelos")]
        S[["Secret<br/>gapwise-motor"]]
    end
    SPA -- "HTTPS, mismo origen, /api/*" --> P
    P -- "HTTPS + X-Gapwise-Secreto<br/>(GAPWISE_MOTOR_URL)" --> W --> C
    C --> Q
    V -. "pesos al arrancar" .-> C
    S -. "GAPWISE_MOTOR_SECRETO" .-> C
```

```mermaid
sequenceDiagram
    participant N as Navegador
    participant P as Pasarela
    participant M as Motor (Modal)
    Note over N,M: Texto (síncrono)
    N->>P: POST /api/nivel
    P->>M: POST /motor/nivel (X-Gapwise-Secreto), timeout 25 s
    M-->>P: 200 ResultadoNivel
    P-->>N: 200 ResultadoNivel
    Note over N,M: Práctica o voz (trabajo + sondeo)
    N->>P: POST /api/practica
    P->>M: POST /motor/trabajos/practica
    M-->>P: 202 {id, posicion}
    P-->>N: 202 {id, posicion}
    loop cada 2 s
        N->>P: GET /api/trabajos/{id}
        P->>M: GET /motor/trabajos/{id}?sesion=…
        M-->>P: en_cola | procesando | listo | error
        P-->>N: idem
    end
```

## 3. Estructura de carpetas

```
backend/src/gapwise/api/
  esquemas.py            # modelos pydantic nuevos (api.md §2); componen los de contratos.py
  comun/
    limites.py           # ÚNICA fuente de límites y timeouts
    errores.py           # códigos y mensajes en español, manejadores de excepciones
    secreto.py           # leer el secreto, comparar con hmac.compare_digest, cabecera X-Gapwise-Secreto
  pasarela/
    app.py               # crear_app(config); sirve frontend/dist en "/"
    config.py            # variables de entorno; falla al arrancar si faltan o son débiles
    sesion.py            # cookie firmada y límite de intentos
    cliente_motor.py     # httpx, timeouts, estado deducido, despertar
    rutas.py
    estaticos.py         # textos de ejemplo propios (RF-17); nada de FCE
    exportar_openapi.py  # python -m gapwise.api.pasarela.exportar_openapi > frontend/openapi.json
  motor/
    app.py               # crear_app(servicios) -> FastAPI (se prueba en CPU sin Modal)
    modelos.py           # cargar_servicios(raiz) real; estado por modelo
    falsos.py            # EstimadorFijo, TranscriptorFalso, LLMFalso (GAPWISE_MOTOR_FALSO=1)
    cola.py              # cola en memoria, 1 hilo trabajador
    servicio.py          # analizar_texto / analizar_voz / generar_practica / calificar_respuesta
    audio.py             # bytes -> np.ndarray 16 kHz en memoria (PyAV + BytesIO)
    modal_app.py         # despliegue en Modal (§6); único archivo que importa `modal`
frontend/                # React + Vite + TS; openapi.json y src/api/esquema.d.ts generados y versionados
backend/requisitos-pasarela.txt  # pydantic + extra web (la pasarela se instala con --no-deps)
render.yaml              # servicio web Python; variables sin valores (sync: false)
backend/tests/test_api_*.py      # pruebas en CPU con falsos y httpx.MockTransport
```

`contratos.py` no se modifica. Los esquemas nuevos van en `backend/src/gapwise/api/esquemas.py` y **componen**
los contratos: `ResultadoVoz` contiene `Transcripcion` y `MedidasFluidez`, y `EstadoTrabajo` contiene
`Practica`.

**Cómo envuelve el motor al código existente.** `demo.procesar` devuelve cadenas ya formateadas para
Gradio, así que el motor llama a las mismas funciones que usa `procesar` y copia sus reglas (avisos sin
repetir y `ValueError` de idioma → aviso):
- **Texto:** `clasificar_multilingue` → `ResultadoNivel` estructurado. RF-09: RoBERTa declara
  `idiomas=("en",)`, así que un texto en alemán da `nivel=null` y un aviso, nunca un nivel inventado.
- **Voz:** `audio.decodificar(bytes)` → `analizar_audio(transcriptor, arreglo, idioma,
  estimador=clasificador, borrar_audio=True, modo_mixto=…)`. Además marca `Palabra.es_muletilla`.
- **Práctica:** `Generador(llm_envuelto, estimador=…).generar(perfil, modo)`. `llm_envuelto` es un
  adaptador de la interfaz `LLM` que cuenta las llamadas (progreso) y lanza `TiempoAgotado` antes de
  empezar otra llamada si se pasó el límite. No hace falta tocar `Generador`.
- **Calificación:** `calificar(ejercicio, respuesta)`.

## 4. Decisiones

### D1. URL del motor por variable de entorno (RF-10)
- `GAPWISE_MOTOR_URL` en Render apunta al endpoint de Modal (`https://<espacio>--gapwise-motor-…modal.run`;
  el formato exacto es **[verificar Modal]**). La pasarela la lee al arrancar.
- **La URL de Modal es estable**: un `modal deploy` nuevo conserva la misma URL mientras no cambien el
  nombre de la app ni el de la función **[verificar Modal]**. En la práctica se configura una sola vez.
- **Si hay que cambiarla**, se edita en el panel de Render y el servicio se reinicia (~1 min; Render
  reinicia al cambiar variables). No hace falta un commit ni un build nuevo del código.
- **Validación al arrancar** (falla si no se cumple):
  - `https://`.
  - En desarrollo (`GAPWISE_ENTORNO=desarrollo`) se permite `http://127.0.0.1`.
- **Descartado:** el registro automático firmado con latido de la versión anterior. Con una URL estable
  no hace falta, y el usuario eligió la versión simplificada.

### D2. Autenticación pasarela→motor con secreto en cabecera (RF-11)
- La pasarela envía `X-Gapwise-Secreto: <GAPWISE_MOTOR_SECRETO>` en cada petición. Una dependencia de
  FastAPI en **todas** las rutas `/motor/*` (incluida `salud`) lo compara con `hmac.compare_digest`. Si
  falta o no coincide: `401 firma_invalida` en español, sin procesar nada.
- **Secreto:** 32 bytes aleatorios (`secrets.token_urlsafe(32)`). Vive solo en dos sitios:
  - En Render, como variable de entorno.
  - En Modal, como Secret `gapwise-motor`, que lo inyecta como variable de entorno del contenedor
    **[verificar Modal]**.

  No va en el repo, en `dist/` ni en los logs: los logs no registran cabeceras, y una prueba revisa
  `caplog`.
- **Riesgo propio de la escala a cero:** cualquiera que descubra la URL de Modal puede despertar la GPU
  con peticiones sin secreto. El 401 llega rápido, pero el arranque en frío ya se pagó. Mitigaciones:
  - La URL solo está en Render y nunca llega al navegador.
  - **Si Modal ofrece autenticación en su proxy para endpoints web** (un token que se rechaza antes de
    arrancar el contenedor) **[verificar Modal]**, se activa y la pasarela envía también esas cabeceras.
  - Un límite de gasto en la cuenta de Modal **[verificar Modal]**.

### D3. Texto y calificación síncronos; voz y práctica, trabajos con sondeo
- **Síncronos.** `POST /motor/nivel` (límite de proceso de 15 s) y `POST /motor/calificar` (10 s) se
  ejecutan **fuera de la cola**, directamente en el hilo de la petición:
  - El clasificador es pequeño (~1–2 GB de VRAM, menos de 1 s por texto) y calificar corre en CPU.
  - Si el texto esperara detrás de una práctica de 3 min, fallaría su timeout de 15 s.
  - **Matiz respecto a RNF-06** ("un trabajo de GPU a la vez"): la regla se aplica a los trabajos
    pesados (Whisper y Qwen3). Una inferencia corta de XLM-R puede coincidir con ellos en la misma GPU.
    Se documenta para que el analista lo refleje.
- **Asíncronos** (voz y práctica). `POST` → `202 {id, posicion}` → sondeo con `GET` cada 2 s. Así
  ninguna petición HTTP dura más de ~30 s y **no dependemos del timeout máximo de los endpoints web de
  Modal [verificar Modal]**, ni del proxy de Render.
- **Cola simple en memoria** (`cola.py`):
  - Un hilo trabajador; FIFO con prioridad para la voz sobre la práctica.
  - Como máximo 6 en cola (`503 motor_ocupado`) y 1 trabajo activo por sesión (`409`).
  - Espera máxima de 240 s; límites de proceso: voz 120 s y práctica 180 s, provisionales hasta V-02 y
    ajustables con `GAPWISE_LIMITE_VOZ_S` y `GAPWISE_LIMITE_PRACTICA_S`.
  - Los resultados se guardan en RAM 10 min.
- **Un solo contenedor (`max_containers=1` [verificar Modal]) para que la cola en memoria sea
  coherente:**
  - El sondeo siempre llega al contenedor que tiene el trabajo.
  - Se cumple "un trabajo de GPU a la vez".
  - El gasto queda acotado a una GPU.
  - Para que los sondeos entren mientras el hilo de GPU trabaja, el contenedor acepta peticiones
    concurrentes (decorador de concurrencia de Modal, p. ej. `@modal.concurrent(max_inputs=16)`
    **[verificar Modal]**).
- **Ventana de reposo mayor que el trabajo más largo** (`scaledown_window=600` s [verificar Modal]), y
  el sondeo cada 2 s cuenta como actividad. Así Modal no apaga el contenedor a mitad de una práctica.
  Si el contenedor se reinicia de todos modos, el trabajo se pierde (`404 trabajo_no_encontrado`) y la
  UI pide reenviarlo.
- **Descartado:** `Function.spawn()` + `FunctionCall.from_id(id).get(timeout=0)` de Modal
  **[verificar Modal]**. Es nativo y sobrevive a reinicios, pero:
  - El audio y la transcripción pasarían como entradas y salidas que Modal guarda un tiempo en su
    infraestructura (retención por confirmar), y eso complica RF-04 y RNF-04.
  - Habría que expresar la cola, la posición y "un trabajo por sesión" con primitivas de Modal.

  Queda como plan B si `max_containers=1` + concurrencia no funcionan como se espera.

### D4. Código de acceso y sesión sin cuentas (RF-15)
- `POST /api/acceso {codigo}` compara con `GAPWISE_CODIGO_ACCESO` usando `hmac.compare_digest`.
- Si coincide, emite la cookie
  `__Host-gapwise = base64url({"sid", "exp": ahora+8 h}) + "." + HMAC-SHA256(clave_sesion, carga)`
  (solo biblioteca estándar), con `HttpOnly; Secure; SameSite=Strict; Path=/` y sin `Max-Age` (cookie de
  sesión del navegador).
- `clave_sesion = HMAC(GAPWISE_MOTOR_SECRETO, "sesion\n" + GAPWISE_CODIGO_ACCESO)`:
  - **Cambiar el código invalida todas las sesiones anteriores.**
  - No hace falta otra variable.
  - Como las cookies no tienen estado en el servidor, sobreviven a que Render duerma.
- Sin cookie válida, las rutas que usan el motor responden `401 sin_sesion` y no se reenvía nada.
- **Límite de intentos simple:** 5 fallos por IP cada 10 min → `429` con `Retry-After`. Va en memoria y
  se reinicia si Render duerme, lo que es aceptable porque el código debe tener ≥ 12 caracteres (la
  pasarela no arranca con uno más corto). La IP sale de `X-Forwarded-For` que pone Render.
- **CSRF:** `SameSite=Strict` + la cabecera `Origin` debe coincidir con el origen propio en
  `POST`/`DELETE`.
- **Sin CORS:** el frontend se sirve desde el mismo origen, así que el navegador bloquea cualquier
  origen cruzado (RNF-03).
- **`sesion` hacia el motor** = `HMAC(clave_sesion, sid)[:32]`, un identificador opaco para aplicar "un
  trabajo por sesión" y para que una sesión no lea los trabajos de otra.

### D5. Audio: tope, memoria y borrado (RF-04)
- **Navegador:** `MediaRecorder` con un tope de 120 s y subidas de ≤ 10 MB. Se envía como
  `POST /api/voz?idioma=…&modo_mixto=…` con **cuerpo binario** `audio/*`.

  No es multipart porque Starlette vuelca a un archivo temporal en disco los archivos de más de 1 MB;
  así tampoco hace falta `python-multipart`.
- **Pasarela:**
  1. `413` si `Content-Length` pasa de 10 MB.
  2. Lee `request.stream()` en un `bytearray`, cortando al pasar el tope aunque la cabecera mienta.
  3. Reenvía los bytes al motor.
  4. Suelta la referencia en `finally`.
- **Motor:**
  1. Tope de 10 MB; los bytes se guardan en el trabajo, en RAM.
  2. El hilo de GPU los decodifica desde `io.BytesIO` con PyAV y rechaza más de 150 s
     (`audio_largo`) o menos de 0,5 s (`audio_corto`).
  3. Llama a `analizar_audio(..., borrar_audio=True)`.
  4. En `finally`, `trabajo.entrada = None` y `del arreglo`, termine como termine (éxito, error o tiempo
     agotado).

  **No se crea ningún archivo.** Plan B, si PyAV no decodifica algún formato desde memoria (V-02):
  directorio `mkdtemp(0o700)` + `analizar_audio(ruta, borrar_audio=True)` + `unlink` defensivo en
  `finally`.
- **Ninguna API** acepta un parámetro para conservar el audio (prueba sobre el OpenAPI).
- **Logs:** sin cuerpos, sin cabeceras, sin texto ni transcripciones. El manejador de 422 quita el campo
  `input` de los errores de pydantic. En el motor, el access log de uvicorn está apagado o solo con la
  ruta sin query.

### D6. Estado del motor y modo degradado sin despertar la GPU (RF-12, RF-13)
**El problema:** con escala a cero, *cualquier* petición a Modal arranca un contenedor GPU. Si
`/api/salud` consultara el motor cada 15 s, una pestaña abierta lo mantendría encendido (y gastando
créditos) indefinidamente.

**La solución: la pasarela deduce el estado y solo contacta al motor si hubo actividad reciente.**
- Guarda en memoria:
  - `ultimo_ok`: última respuesta correcta del motor.
  - `despertando_desde`: inicio del despertar en curso, si lo hay.
  - `ultimo_fallo`.
  - `ultima_accion`: última petición de un usuario que usa el motor (nivel, voz, práctica, calificar,
    consulta de trabajo o "encender"). La consulta de `/api/salud` **no** cuenta como acción.
- `GET /api/salud` (pública, caché de 15 s):

  | Condición | `motor` | Mensaje |
  |---|---|---|
  | Falta `GAPWISE_MOTOR_URL`, o el último despertar falló (Modal respondió error o se agotó el tiempo) | `apagado` (`puede_encender=false`) | "Motor de IA no disponible ahora." |
  | Hay un despertar en curso | `encendiendo` | "Motor de IA encendiendo: tarda 1–2 minutos." |
  | `ahora − ultima_accion < GAPWISE_MOTOR_REPOSO_S` (600 s, igual que `scaledown_window`) | se consulta `GET /motor/salud` (timeout 5 s): `listo` si responde; si no, `apagado` | "Motor de IA listo." |
  | Si no | `apagado` (`puede_encender=true`) | "Motor de IA apagado (en reposo). Pulsa «Encender» o envía un análisis: tarda 1–2 minutos." |

- **Despertar:** `POST /api/motor/encender` (requiere sesión) lanza una tarea en segundo plano que
  llama a `GET /motor/salud` con reintentos durante un máximo de 240 s. Una petición de análisis con el
  motor en reposo hace lo mismo y responde al momento `503 motor_encendiendo` con `Retry-After: 30`; la
  UI espera a "listo" y habilita los botones. Modal solo enruta peticiones al contenedor después de
  `@modal.enter` **[verificar Modal]**, así que "responde" significa "modelos cargados".
- **Coste acotado:** la GPU queda encendida, como mucho, `scaledown_window` después de la última acción
  real de un usuario.

  **Modo demo:** se despliega con `GAPWISE_MOTOR_CALIENTE=1` (`min_containers=1` [verificar Modal]) y
  después se vuelve a desplegar con `0`.
- **Disponibilidad por función:** `GET /motor/salud` devuelve el estado de cada modelo. La pasarela
  expone `funciones: {texto, voz, practica, calificar}` y la UI deshabilita cada botón con su motivo.
  Lo que no depende del motor funciona siempre: avisos, "Acerca de", idiomas, debilidades, ejemplos y
  la selección de 1–3 categorías (RF-13).
- **Errores de red:**
  - Conexión fallida → `503 motor_apagado` y se marca el fallo.
  - Timeout de lectura → `504 tiempo_agotado`, con el mensaje en español.

### D7. Modal: GPU, imagen, volumen y secreto
- **GPU T4** (16 GB): Qwen3-8B en 4 bits NF4 (~6 GB) + Whisper `large-v3` en float16 (~3,5 GB) + XLM-R
  (~1–2 GB) caben en una sola T4, y el código ya está preparado para la T4 (sin bfloat16, `sdpa`).

  Se cambia a **L4** (24 GB, más rápida, más cara [verificar Modal]) solo si V-02 mide más de 180 s por
  práctica en la T4. La GPU se elige con `GAPWISE_MOTOR_GPU` al desplegar.
- **Imagen:** Debian slim con **Python 3.12**, el paquete instalado con los extras `gpu`, `voz` y `web`,
  y `en_core_web_sm`. `HF_HOME=/modelos/hf` para que transformers y faster-whisper lean del volumen.
- **Volumen `gapwise-modelos`:**
  - Pesos propios (XLM-R y RoBERTa entrenados en Kaggle) subidos una vez con `modal volume put`.
  - Whisper y Qwen3 descargados de Hugging Face al volumen con una función `preparar_modelos`.
  - **Nunca en git.** El volumen es privado de la cuenta, lo que es coherente con RNF-05: modelos
    entrenados con FCE, uso no comercial y acceso restringido.
- **Coste:** $30/mes de créditos gratis y la T4 a unos $0,59/h, ambos **[verificar Modal]**. Con escala
  a cero y una ventana de reposo de 10 min, una sesión de pruebas de 1 h cuesta unos $0,6–0,8. El modo
  demo debe apagarse al terminar.

### D8. Despliegue de la pasarela en Render
Servicio web **Python nativo**, `PYTHON_VERSION=3.12`.
- **Build:** `pip install --no-deps ./backend && pip install -r backend/requisitos-pasarela.txt && cd frontend && npm ci && npm run build`.

  Así no se instalan spaCy, pandas, scikit-learn ni torch, que son dependencias base del paquete. **Hay
  que confirmar en F0 que el runtime nativo de Render trae Node.** Si no lo trae, el plan B es un
  `Dockerfile` multi-etapa (node → `python:3.12-slim`).
- **Start:** `uvicorn gapwise.api.pasarela.app:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers`.

  Un solo worker, porque los intentos y el estado del motor viven en memoria.
- **Pruebas:**
  - `requisitos-pasarela.txt` coincide con el extra `web` + pydantic.
  - `import gapwise.api.pasarela.app` no carga `torch`, `transformers`, `faster_whisper`, `spacy` ni
    `errant` (en un subproceso).
- Con 0,1 CPU, la pasarela solo valida y reenvía. Hasta 5 audios de 10 MB en vuelo caben en 512 MB.

### D9. Tipos del frontend y seguridad del navegador
- `exportar_openapi` → `frontend/openapi.json` → `npm run tipos` (`openapi-typescript`) →
  `frontend/src/api/esquema.d.ts`; el cliente usa `openapi-fetch`. Los dos archivos se versionan, y una prueba
  falla si `openapi.json` no coincide con `app.openapi()`.
- **Cabeceras:**
  - `Content-Security-Policy: default-src 'self'; media-src 'self' blob:; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'`
  - `Permissions-Policy: microphone=(self)`
  - `Referrer-Policy: no-referrer`
  - `X-Content-Type-Options: nosniff`
  - HSTS
- **Sin terceros:** ni analítica, ni fuentes ni CDNs (RNF-04).
- **Aviso de estimación (RF-05):** "Es una estimación del nivel del texto, no certifica el nivel de una
  persona." en un componente fijo junto a cada nivel, visible sin scroll en 360 px.
- **Aviso de privacidad:** el texto y el audio viajan a un servidor de terceros (Modal) para procesarse
  y no se guardan.

## 5. Configuración (solo variables de entorno)

| Variable | Dónde | Obligatoria | Uso |
|---|---|---|---|
| `GAPWISE_MOTOR_URL` | Render | sí (sin ella: modo degradado) | URL HTTPS del endpoint de Modal (RF-10) |
| `GAPWISE_MOTOR_SECRETO` | Render + Secret de Modal `gapwise-motor` | sí | Cabecera `X-Gapwise-Secreto`; deriva la clave de sesión |
| `GAPWISE_CODIGO_ACCESO` | Render | sí | ≥ 12 caracteres; cambiarlo invalida sesiones (RF-15) |
| `GAPWISE_MOTOR_REPOSO_S` | Render | no (600) | Igual a `scaledown_window` del motor |
| `GAPWISE_ENTORNO` | ambos | no | `produccion` (por defecto) o `desarrollo` (http local, cookie sin `Secure`) |
| `PYTHON_VERSION` | Render | sí | `3.12` |
| `GAPWISE_MOTOR_FALSO` | desarrollo | no | `1` = modelos falsos en CPU |
| `GAPWISE_MOTOR_GPU`, `GAPWISE_MOTOR_CALIENTE` | máquina que ejecuta `modal deploy` | no | `T4` o `L4`; `1` = un contenedor siempre encendido (solo en la demo) |
| `GAPWISE_LIMITE_VOZ_S`, `GAPWISE_LIMITE_PRACTICA_S`, `GAPWISE_LIMITE_TEXTO_S` | motor | no | Ajustar tras V-02 |

`render.yaml` declara las claves con `sync: false`; ningún valor entra al repo.

## 6. Archivo de despliegue: `backend/src/gapwise/api/motor/modal_app.py`

Esbozo de diseño. Todos los nombres de la API de Modal son **[verificar Modal]** contra su documentación
vigente antes de implementarlo en F5.

```python
"""Despliegue del motor de Gapwise en Modal. Único módulo que importa `modal`."""
import os

import modal

GPU = os.environ.get("GAPWISE_MOTOR_GPU", "T4")                 # se lee al desplegar
CALIENTE = int(os.environ.get("GAPWISE_MOTOR_CALIENTE", "0"))  # 1 solo durante la demo
REPOSO_S = 600

app = modal.App("gapwise-motor")
volumen = modal.Volume.from_name("gapwise-modelos", create_if_missing=True)
imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install_from_pyproject("backend/pyproject.toml", optional_dependencies=["gpu", "voz", "web"])
    .run_commands("python -m spacy download en_core_web_sm")
    .env({"HF_HOME": "/modelos/hf", "GAPWISE_CACHE": "/tmp/gapwise-cache"})
    .add_local_python_source("gapwise")
)


@app.cls(
    image=imagen,
    gpu=GPU,
    volumes={"/modelos": volumen},
    secrets=[modal.Secret.from_name("gapwise-motor")],
    min_containers=CALIENTE,
    max_containers=1,           # la cola en memoria exige un solo contenedor
    scaledown_window=REPOSO_S,  # mayor que el trabajo más largo (180 s)
    timeout=600,
)
@modal.concurrent(max_inputs=16)   # sondeos mientras el hilo de GPU trabaja
class Motor:
    @modal.enter()
    def cargar(self):
        from gapwise.api.motor.modelos import cargar_servicios
        self.servicios = cargar_servicios(raiz="/modelos")  # carga modelos y arranca el hilo de la cola

    @modal.asgi_app()
    def web(self):
        from gapwise.api.motor.app import crear_app
        return crear_app(self.servicios)


@app.function(image=imagen, volumes={"/modelos": volumen}, timeout=3600)
def preparar_modelos():
    """Descarga Whisper large-v3 y Qwen3 al volumen (una vez). Los pesos propios se suben con `modal volume put`."""
    from huggingface_hub import snapshot_download
    snapshot_download("Systran/faster-whisper-large-v3", cache_dir="/modelos/hf")
    snapshot_download("Qwen/Qwen3-8B", cache_dir="/modelos/hf")
    volumen.commit()
```

**Comandos del operador** (PowerShell, desde la raíz del repo, con la `.venv` activa):

```powershell
.venv\Scripts\python.exe -m pip install modal       # si no admite Python 3.15: venv aparte con 3.12 (ver F0)
modal setup                                          # enlaza la cuenta (token en el perfil del usuario, fuera del repo)

# Secreto: generarlo sin mostrarlo y crearlo desde una variable (el valor no queda en el historial)
$env:S = .venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
modal secret create gapwise-motor GAPWISE_MOTOR_SECRETO=$env:S
#   -> copiar el mismo valor a la variable GAPWISE_MOTOR_SECRETO de Render; luego: Remove-Item Env:S

modal volume create gapwise-modelos
modal volume put gapwise-modelos .\modelos\clasificador_multilingue /nivel/xlmr
modal volume put gapwise-modelos .\modelos\clasificador_nivel /nivel/roberta
modal run backend/src/gapwise/api/motor/modal_app.py::preparar_modelos

modal deploy backend/src/gapwise/api/motor/modal_app.py      # imprime la URL estable -> GAPWISE_MOTOR_URL en Render

# Demo: un contenedor caliente; al terminar, volver a 0
$env:GAPWISE_MOTOR_CALIENTE = "1"; modal deploy backend/src/gapwise/api/motor/modal_app.py
$env:GAPWISE_MOTOR_CALIENTE = "0"; modal deploy backend/src/gapwise/api/motor/modal_app.py
```

## 7. Alternativas descartadas

| Alternativa | Por qué no |
|---|---|
| Kaggle o Colab con túnel | V-01 negativo: el staff de Kaggle dice que el tunneling está "generally blocked", y la FAQ de Colab gratis prohíbe proxies remotos y UIs web |
| Registro automático del motor con HMAC, nonce y latido | Innecesario con la URL estable de Modal; el usuario eligió la versión simplificada |
| Firma HMAC por petición | Se simplifica a secreto en cabecera sobre HTTPS; Modal termina el TLS en su propia infraestructura, que ya procesa los datos |
| Todo síncrono | La práctica (hasta 180 s) y la voz dependerían del timeout HTTP de Modal y de Render |
| Todo asíncrono (también texto y calificación) | Más código en el frontend sin beneficio: los dos responden en menos de 15 s |
| `spawn` + `FunctionCall` de Modal | Ver D3: retención de entradas y salidas en Modal; plan B |
| SSE o WebSocket | Conexiones largas a través de dos proxies; el sondeo es más simple de probar |
| Salud que consulta siempre al motor | Mantendría la GPU encendida con cualquier pestaña abierta (ver D6) |
| Multipart para el audio | Starlette vuelca a disco los archivos de más de 1 MB |
| Calificar en la pasarela | spaCy y ERRANT no caben con holgura en 512 MB y 0,1 CPU |

## 8. Riesgos

| Riesgo | Mitigación |
|---|---|
| Nombres o límites de la API de Modal distintos de lo supuesto (concurrencia, `max_containers`, `scaledown_window`, timeout web, tamaño máximo del cuerpo) | V-05 en F0, con un "hola mundo" GPU desplegado; `modal_app.py` es el único archivo afectado |
| Arranque en frío de más de 2 min (cargar ~12 GB del volumen) | Medirlo en F5; modo demo caliente; estado "encendiendo" con el tiempo transcurrido en la UI |
| Créditos agotados ($30/mes) | Escala a cero, ventana de 10 min, salud que no despierta la GPU, límite de gasto en Modal si existe |
| Despertares abusivos de la GPU por quien descubra la URL | La URL nunca llega al navegador; autenticación del proxy de Modal si existe |
| Práctica de más de 180 s en la T4 | Qwen3-4B, 3 ejercicios por debilidad, `max_rondas_nivel=0`, o L4 |
| Reinicio del contenedor a mitad de un trabajo | `404 trabajo_no_encontrado` con un mensaje para reenviar |
| `pip install modal` no admite Python 3.15 | venv aparte con 3.12 solo para la CLI de Modal (F0) |
| El runtime nativo de Render no trae Node | Plan B: Dockerfile multi-etapa |
| PyAV no decodifica el mp4 de Safari desde memoria | Plan B: directorio temporal privado con `unlink` (D5) |
