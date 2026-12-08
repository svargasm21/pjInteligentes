# Verificaciones de la fase F0

Fecha: 2026-12-08. Medido con `scripts/modal_hola.py` (FastAPI en `@modal.asgi_app`, `gpu="T4"`,
`max_containers=1`, `@modal.concurrent(max_inputs=8)`, `scaledown_window=60`), cliente Modal 1.7.0,
región us-east. La app quedó detenida (`modal app stop gapwise-hola`).

## V-05: Modal

| Punto | Resultado | Fuente |
|---|---|---|
| GPU | `Tesla T4, 15360 MiB` (nvidia-smi dentro del contenedor) | Medido |
| Nombres de la API | `App`, `Image.debian_slim(python_version=…)`, `pip_install`, `app.cls(gpu, image, max_containers, scaledown_window, timeout)`, `@modal.concurrent`, `@modal.enter`, `@modal.asgi_app` funcionan en 1.7.0 | Medido (despliegue correcto) |
| Pendientes de probar en F3 | `Volume.from_name`, `Secret.from_name`, `add_local_python_source`, `pip_install_from_pyproject`, `min_containers` | — |
| Timeout de una petición HTTP | A los **150 s** Modal responde **303 See Other** hacia la misma ruta con `__modal_attempt_token`; el trabajo sigue en curso y el cliente puede seguir esperando. No es un corte. El diseño (peticiones ≤ 45 s) queda holgado. La pasarela no debe seguir redirecciones a ciegas. | Medido (`/dormir?s=170` → 303 en 150,3 s) |
| Tamaño del cuerpo | 12 MB binarios aceptados (HTTP 200). Cubre el tope de 10 MB del audio. Límite máximo no medido. | Medido |
| Concurrencia con `max_containers=1` | Con una petición de 20 s en curso, otra petición entra y responde en **0,53 s**. | Medido |
| Arranque en frío (imagen mínima, sin modelos) | **3,7 s** hasta la primera respuesta. **No representa el motor real**: falta la carga de XLM-R, Whisper y Qwen3, que se mide en V-02 (F3). | Medido |
| Créditos ($30/mes) y precio T4 (~$0,59/h) | Sin confirmar en fuente oficial: solo fuentes secundarias. Revisar en modal.com › Settings › Usage and Billing y configurar el límite de gasto. | Pendiente (usuario) |

## Otras
- **V-01** (Kaggle/Colab con túnel): cerrada negativa, ver `requisitos.md`.
- **V-03** (Render Free): verificada, ver `requisitos.md`.
- **Entorno local**: Python 3.15.2, `.venv` con `[dev]` y `[web]`; Smart App Control desactivado
  porque bloqueaba DLL de spaCy. Suite: 237 passed, 8 skipped tras F1.

## V-02: motor real en Modal (2026-12-08)

T4, XLM-R (sin inglés) + Whisper large-v3 + Qwen3-8B en 4 bits. Medido a través de la pasarela local.

| Punto | Resultado |
|---|---|
| Arranque en frío hasta "listo" | 170 s (primer encendido) |
| Memoria de GPU tras voz y práctica | 11.033 de 15.360 MiB |
| Nivel de un texto | 1,1 s |
| Voz (audio sintético corto en inglés) | 2,4 s |
| Práctica | 35 a 37 s |
| Petición sin secreto | 401 |
| Calidad de la práctica | 2 de 8 ejercicios con respuesta incorrecta (muestra mínima, revisión manual) |

### Ejercicios y modelo con inglés (2026-12-08)

| Punto | Resultado |
|---|---|
| Ejercicios mal, antes de los cambios | 5 de 40 |
| Con instrucción mejorada y segunda revisión | 2 de 36 (la nota de tiempos verbales se corrigió después; sin volver a medir) |
| Práctica de 1 tema / 3 temas, sin regenerar por nivel | 128 s / 223 s (10 de 12 ejercicios) |
| Límite de proceso de práctica | 420 s (antes 180) |
| Nivel de los ejercicios según el clasificador | 0,17 a 0,58 (A1) aunque se pidió B1: no es fiable con frases sueltas |

Revisión manual de una sola persona sobre una muestra pequeña.
