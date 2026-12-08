# Contrato de la API web de Gapwise

**Estado:** propuesta, versión simplificada (2026-12-07). Decisiones y razones:
`docs/web/arquitectura.md`.

Hay dos superficies:
- **Pasarela** (`/api/*`, Render): la única que ve el navegador. Es la fuente del OpenAPI con el que se
  generan los tipos TS.
- **Motor** (`/motor/*`, Modal): solo la llama la pasarela, con la cabecera `X-Gapwise-Secreto`.

`contratos.X` = modelos de `backend/src/gapwise/dominio/contratos.py` (no se modifican). `esquemas.X` = modelos nuevos en
`backend/src/gapwise/api/esquemas.py` (§2).

## 1. Convenciones

- **Formato:** JSON UTF-8, salvo el audio (cuerpo binario `audio/*`). Las probabilidades van en 0–1 y la
  UI las muestra en % con coma decimal (RNF-10).
- **Errores:** siempre `esquemas.ErrorApi {codigo, mensaje}`, con el mensaje en español para mostrarlo tal
  cual. Los 422 de FastAPI se traducen a este formato, sin el campo `input`.
- **"Requiere sesión":** sin una cookie `__Host-gapwise` válida, la respuesta es `401 sin_sesion` y **no
  se llama al motor** (RF-15).
- **CSRF:** todo `POST` exige que `Origin` coincida con el origen propio (`403 origen_invalido`).
- **Tamaño máximo del cuerpo:** 64 KB en JSON y 10 MB en audio.

### Límites (fuente única: `backend/src/gapwise/api/comun/limites.py`)

| Límite | Valor | RF |
|---|---|---|
| Texto | 1–6.000 caracteres (el modelo lee ~380 palabras y avisa si hay más) | RF-01, RF-14 |
| Audio | ≤ 10 MB; duración 0,5–150 s (la UI graba como máximo 120 s); `audio/webm`, `ogg`, `mp4`, `mpeg`, `wav`, `x-wav` | RF-03, RF-04 |
| Práctica | 1–3 categorías distintas | RF-06 |
| Calificación | `respuesta` ≤ 500 caracteres; `enunciado` ≤ 500; ≤ 10 `respuestas_validas` de ≤ 500 | RF-08 |
| Código de acceso | 5 fallos por IP cada 10 min → 429 | RF-15 |
| Trabajos (voz y práctica) | 1 activo por sesión; ≤ 6 en cola; espera máxima 240 s; resultado en RAM 10 min | RNF-01, RNF-06 |

### Timeouts

| Tramo | Valor |
|---|---|
| Navegador → pasarela | 30 s (texto y calificación); 60 s (subida de voz); 10 s (lo demás) |
| Pasarela → motor: conexión | 10 s |
| `GET /motor/salud` (motor en uso) | 5 s |
| Despertar (`/api/motor/encender`) | reintentos hasta 240 s, en segundo plano |
| `POST /motor/nivel` | 25 s (proceso ≤ 15 s, RF-13) |
| `POST /motor/calificar` | 15 s (proceso ≤ 10 s) |
| Crear trabajo de voz (subida) / de práctica | 45 s / 10 s |
| Consultar trabajo | 10 s |
| Proceso en el motor (provisional hasta V-02) | texto 15 s; voz 120 s; práctica 180 s |
| Plazo total de un trabajo en el frontend | espera (≤ 240 s) + proceso + 15 s; después, `tiempo_agotado` |

Ninguna petición HTTP pasa de ~45 s. Voz y práctica **no dependen** del timeout máximo de los
endpoints web de Modal (**verificar en la documentación de Modal**).

### Códigos de error

| HTTP | `codigo` | Mensaje (ejemplo) |
|---|---|---|
| 401 | `sin_sesion` | "Tu sesión no es válida o caducó. Escribe el código de acceso." |
| 401 | `codigo_invalido` | "El código de acceso no es correcto." |
| 401 | `firma_invalida` (motor) | "Petición no autorizada." |
| 403 | `origen_invalido` | "Petición rechazada por seguridad." |
| 404 | `trabajo_no_encontrado` | "No encontré ese análisis; puede que el motor se haya reiniciado. Vuelve a enviarlo." |
| 409 | `trabajo_en_curso` | "Ya tienes un análisis en curso. Espera a que termine." |
| 413 | `audio_grande` / `cuerpo_grande` | "El audio pasa de 10 MB. Graba como máximo 2 minutos." |
| 415 | `audio_formato` | "Formato de audio no admitido. Usa webm, ogg, mp4, mp3 o wav." |
| 422 | `entrada_invalida` | p. ej. "Elige entre 1 y 3 debilidades." |
| 429 | `demasiados_intentos` | "Demasiados intentos. Prueba de nuevo en 10 minutos." (+ `Retry-After`) |
| 503 | `motor_apagado` | "El motor de IA no está disponible ahora." |
| 503 | `motor_encendiendo` | "El motor de IA se está encendiendo (1–2 minutos). Lo verás como «listo» en Inicio." (+ `Retry-After: 30`) |
| 503 | `modelo_no_disponible` | "El modelo de voz no está cargado." |
| 503 | `motor_ocupado` | "El motor está atendiendo a otras personas. Prueba en un momento." |
| 502 | `error_motor` | "El motor de IA respondió con un error. Prueba de nuevo." |
| 504 | `tiempo_agotado` | "El motor tardó demasiado en responder." |

Errores **dentro** de `EstadoTrabajo.error`: `tiempo_agotado`, `motor_ocupado` (más de 240 s en cola),
`audio_largo`, `audio_corto`, `audio_ilegible`, `error_generacion` (0 ejercicios) y `error_interno` (el log
guarda solo el tipo de excepción y el id del trabajo).

---

## 2. Esquemas nuevos (`backend/src/gapwise/api/esquemas.py`)

Base con `ConfigDict(str_strip_whitespace=True, extra="forbid")`, igual que `contratos._Base`.

```python
CodigoIdioma = Literal["en", "es", "de", "fr", "pt", "it"]
EstadoMotorUI = Literal["apagado", "encendiendo", "listo"]
TipoTrabajo = Literal["voz", "practica"]
EstadoDeTrabajo = Literal["en_cola", "procesando", "listo", "error"]
AVISO_ESTIMACION = "Es una estimación del nivel del texto, no certifica el nivel de una persona."

class ErrorApi:           codigo: str; mensaje: str
class SolicitudAcceso:    codigo: str = Field(min_length=1, max_length=128)
class EstadoSesion:       activa: bool; expira: datetime | None

class IdiomaInfo:         codigo: CodigoIdioma; nombre: str
class CategoriaInfo:      id: Categoria; etiqueta_es: str; descripcion_es: str; desaconsejada: bool
class TextoEjemplo:       id: str; idioma: CodigoIdioma; titulo: str; texto: str      # propios, nunca FCE

class Funciones:          texto: bool; voz: bool; practica: bool; calificar: bool
class EstadoServicio:     motor: EstadoMotorUI; mensaje: str; puede_encender: bool
                          funciones: Funciones; idiomas_nivel: list[CodigoIdioma]
                          encendiendo_desde_s: float | None; comprobado: datetime

class SolicitudNivel:     texto: str = Field(min_length=1, max_length=6000)
                          idioma: CodigoIdioma | Literal["auto"] = "auto"
class ResultadoNivel:     nivel: Nivel | None                 # None si el idioma no se puede estimar (RF-09)
                          vecinos: list[Nivel]
                          probabilidades: dict[Nivel, float]  # vacío si nivel es None
                          nivel_esperado: float | None; palabras: int
                          idioma: CodigoIdioma | None; idioma_detectado: CodigoIdioma | None
                          confianza_idioma: float | None
                          estimador: str                      # "xlm-r" | "roberta (solo inglés)" | "falso"
                          avisos: list[str]; aviso_estimacion: str = AVISO_ESTIMACION

class ResultadoVoz:       transcripcion: contratos.Transcripcion   # palabras con es_muletilla marcado
                          fluidez: contratos.MedidasFluidez | None
                          idiomas_por_tiempo: dict[str, float]
                          nivel: ResultadoNivel | None; avisos: list[str]

class SolicitudPractica:  categorias: list[Categoria] = Field(min_length=1, max_length=3)  # sin repetidos
                          nivel: Nivel; modo: ModoPractica = "personalizado"
class SolicitudPracticaMotor: perfil: contratos.PerfilDebilidades; modo: ModoPractica

class SolicitudCalificar: ejercicio: contratos.Ejercicio; respuesta: str = Field(max_length=500)

class TrabajoCreado:      id: str; tipo: TipoTrabajo; estado: EstadoDeTrabajo; posicion: int
class EstadoTrabajo:      id: str; tipo: TipoTrabajo; estado: EstadoDeTrabajo
                          posicion: int | None; progreso: str | None; segundos: float
                          error: ErrorApi | None
                          voz: ResultadoVoz | None              # según tipo, cuando estado == "listo"
                          practica: contratos.Practica | None

# Solo motor -> pasarela
class EstadoModelo:       cargado: bool; nombre: str | None; detalle: str | None
class EstadoMotor:        clasificador: EstadoModelo; idiomas_clasificador: list[CodigoIdioma]
                          voz: EstadoModelo; practica: EstadoModelo; calificacion: EstadoModelo
                          en_cola: int; procesando: TipoTrabajo | None; version: str
```

**Por qué el navegador envía `SolicitudPractica` y no un perfil.** La pasarela arma el `PerfilDebilidades`
(RF-06) y así el cliente no puede inyectar `evidencias`, `frases_del_usuario` ni `tema` en el prompt de
Qwen3:

```python
PerfilDebilidades(id="web-" + uuid4().hex[:12], nivel_estimado=s.nivel, nivel_objetivo=s.nivel,
                  debilidades=[Debilidad(categoria=c, conteo=0, por_100_palabras=0.0, evidencias=[])
                               for c in s.categorias],
                  frases_del_usuario=[], tema=None, fuente="manual", num_palabras=0)
```

El frontend elige el `nivel`: el del último texto analizado en la sesión (estado de React) o, si no hay,
el que escoge el usuario (RF-06).

---

## 3. Pasarela (lo que ve el navegador)

| Método y ruta | Sesión | Request | Response | Errores | RF |
|---|---|---|---|---|---|
| `POST /api/acceso` | no | `SolicitudAcceso` | `204` + `Set-Cookie` | 401 `codigo_invalido`, 429, 403 | RF-15 |
| `GET /api/sesion` | no | — | `EstadoSesion` | — | RF-15 |
| `POST /api/salir` | no | — | `204` (borra la cookie) | 403 | RF-15 |
| `GET /api/salud` | no | — | `EstadoServicio` (caché de 15 s; no despierta la GPU; nunca devuelve la URL) | — | RF-12, RF-13, RF-09 |
| `POST /api/motor/encender` | sí | — | `202 EstadoServicio` (`encendiendo`) o `200` si ya está `listo` | 401, 403, 503 `motor_apagado` (falta la URL) | RF-12, RF-13 |
| `GET /api/idiomas` | no | — | `list[IdiomaInfo]` (6) | — | RF-02 |
| `GET /api/debilidades` | no | — | `list[CategoriaInfo]` (9; `ortografia` y `puntuacion` desaconsejadas) | — | RF-06 |
| `GET /api/ejemplos` | no | — | `list[TextoEjemplo]` | — | RF-17 |
| `POST /api/nivel` | sí | `SolicitudNivel` | **`200 ResultadoNivel`** (síncrono) | 401, 403, 422, 503 `motor_encendiendo`/`motor_apagado`/`modelo_no_disponible`, 504, 502 | RF-01, RF-02, RF-05, RF-09, RF-14 |
| `POST /api/voz?idioma=auto&modo_mixto=false` | sí | cuerpo binario `audio/*` | `202 TrabajoCreado` (`tipo="voz"`) | 401, 403, 409, 413, 415, 503, 504, 502 | RF-03, RF-04, RF-18 |
| `POST /api/practica` | sí | `SolicitudPractica` | `202 TrabajoCreado` (`tipo="practica"`) | 401, 403, 409, 422, 503, 504, 502 | RF-06, RF-07, RF-16 |
| `GET /api/trabajos/{id}` | sí | — | `EstadoTrabajo` | 401, 404, 503, 504 | RF-03, RF-07, RF-13 |
| `POST /api/calificar` | sí | `SolicitudCalificar` | **`200 contratos.Resultado`** (síncrono) | 401, 403, 422, 503, 504, 502 | RF-08 |

Notas por endpoint:
- **`/api/nivel`:**
  - Puede devolver `nivel=null` con un aviso, por ejemplo con el idioma no admitido por RoBERTa
    (RF-09) o el idioma no reconocido (RF-02). **No es un error HTTP.**
  - Si el motor está en reposo, responde al momento `503 motor_encendiendo` y empieza a despertarlo
    (D6 de la arquitectura).
- **`/api/voz`:**
  - El cuerpo se lee en memoria con un tope de 10 MB (corta aunque `Content-Length` mienta) y se reenvía.
    La referencia se suelta en `finally`.
  - No hay archivos temporales ni `UploadFile`, y **ningún parámetro para conservar el audio** (RF-04).
  - En el OpenAPI se declara con `openapi_extra` (`audio/*`, `format: binary`). El cliente envía el `Blob`
    con su `Content-Type`.
- **`/api/practica`:** con `modo="generico"` las categorías se ignoran y se usan
  `CATEGORIAS_GENERICAS` (RF-16).
- **`/api/trabajos/{id}`:**
  - Sondeo cada 2 s; se detiene en `listo` o `error`, o al pasar el plazo total.
  - El `id` es aleatorio de 128 bits, y el motor comprueba además que pertenezca a la sesión (si no,
    `404`).
  - Si `Practica.metadatos.errores` no está vacío, la UI lo muestra como aviso (práctica parcial).

---

## 4. Motor (lo que ve solo la pasarela)

- **Autenticación:** todas las rutas exigen `X-Gapwise-Secreto`, comparado con `hmac.compare_digest`. Si
  falta o no coincide: **`401 firma_invalida` sin procesar nada** (RF-11).
- **Parámetro `sesion`:** identificador opaco de 32 caracteres hex que deriva la pasarela.
- **Modelos:** si el modelo que necesita una ruta no está cargado (su carga falló en `@modal.enter`),
  responde `503 modelo_no_disponible`.
- **Desarrollo y pruebas:** con `GAPWISE_MOTOR_FALSO=1`, la misma app corre en CPU sin Modal, con
  `EstimadorFijo`, `TranscriptorFalso` y `LLMFalso`.

| Método y ruta | Request | Response | Errores | Llama a | RF |
|---|---|---|---|---|---|
| `GET /motor/salud` | — | `EstadoMotor` | 401 | — | RF-09, RF-11, RF-12 |
| `POST /motor/nivel` | `SolicitudNivel` | `200 ResultadoNivel` | 401, 422, 503 | `clasificar_multilingue` (fuera de la cola, límite de 15 s) | RF-01, RF-02, RF-09, RF-14 |
| `POST /motor/calificar` | `SolicitudCalificar` | `200 contratos.Resultado` | 401, 422, 503 | `calificar` (fuera de la cola) | RF-08 |
| `POST /motor/trabajos/voz?sesion=&idioma=&modo_mixto=` | binario `audio/*` ≤ 10 MB | `202 TrabajoCreado` | 401, 409, 413, 415, 503 | `audio.decodificar` (memoria) → `analizar_audio(..., borrar_audio=True)` → `clasificar_multilingue` | RF-03, RF-04, RF-18 |
| `POST /motor/trabajos/practica?sesion=` | `SolicitudPracticaMotor` | `202 TrabajoCreado` | 401, 409, 422, 503 | `Generador(llm_envuelto, estimador=…).generar(perfil, modo)` | RF-07, RF-16 |
| `GET /motor/trabajos/{id}?sesion=` | — | `EstadoTrabajo` | 401, 404 | — | RF-13 |

### Garantías de borrado en el motor (RF-04)
- Los bytes del audio solo viven en RAM, dentro del trabajo. `trabajo.entrada = None` en `finally`, ya
  termine en `listo`, en `error` o por tiempo agotado.
- No se escribe nada a disco.
- **Prueba automática:** con `TMPDIR=tmp_path`, se procesan un audio válido, uno ilegible y uno que agota
  el tiempo, y se comprueba que `tmp_path` queda vacío, que la entrada es `None` y que `caplog` no contiene
  ni la transcripción ni los bytes.
- **Prueba automática sobre `app.openapi()`** (pasarela y motor): ningún parámetro tipo `borrar_audio`,
  `conservar` o `guardar`.

---

## 5. Correspondencia de RF con endpoints

| RF | Endpoint / mecanismo |
|---|---|
| RF-01 | `POST /api/nivel` → `POST /motor/nivel` |
| RF-02 | `SolicitudNivel.idioma`, `GET /api/idiomas`, `ResultadoNivel.idioma*` |
| RF-03 | `POST /api/voz` + `GET /api/trabajos/{id}` |
| RF-04 | Binario en memoria en ambos lados; sin parámetro para conservar; pruebas de §4 |
| RF-05 | `ResultadoNivel.aviso_estimacion` + componente fijo en la UI |
| RF-06 | `GET /api/debilidades`; `SolicitudPractica` → `PerfilDebilidades` armado en la pasarela |
| RF-07 | `POST /api/practica` (`personalizado`) + sondeo |
| RF-08 | `POST /api/calificar` (síncrono) |
| RF-09 | `EstadoServicio.idiomas_nivel`, `ResultadoNivel.estimador`, `nivel=null` + aviso |
| RF-10 | `GAPWISE_MOTOR_URL` en Render (URL estable de Modal) |
| RF-11 | `X-Gapwise-Secreto` en todo `/motor/*` |
| RF-12 | `GET /api/salud` (sondeo de 15 s), `POST /api/motor/encender` |
| RF-13 | `503 motor_encendiendo`/`motor_apagado`, timeouts de §1, `EstadoServicio.funciones` |
| RF-14 | `ResultadoNivel.avisos`, `ResultadoVoz.avisos` |
| RF-15 | `POST /api/acceso` + cookie; 401 en rutas que usan el motor |
| RF-16 | `SolicitudPractica.modo="generico"` |
| RF-17 | `GET /api/ejemplos` |
| RF-18 | `modo_mixto` en `POST /api/voz` |
| RF-19 | Página estática del frontend |
| RF-20 | Sin endpoint en v1 (Could; se recorta primero) |
