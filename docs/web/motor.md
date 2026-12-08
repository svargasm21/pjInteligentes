# Motor: ejecución local y configuración

## Levantar la app completa en tu PC (sin Modal ni Render)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1        # -Llm ejemplos (defecto) | qwen | ninguno
#   -WhisperModelo base   (más rápido)      -Falso   (modelos falsos, arranca al instante)
```
El script genera en memoria el secreto del motor y el código de acceso (no se guardan), compila `frontend/` si hace
falta, levanta el motor (`127.0.0.1:8001`, con `.venv312` si existe; si no, con `.venv` y sin voz) y la pasarela
(`127.0.0.1:8000`, con `.venv`), e imprime el código y la URL. Ctrl+C detiene todo. Registros en `%TEMP%\gapwise-local`.

## Variables de entorno del motor
| Variable | Defecto | Uso |
|---|---|---|
| `GAPWISE_ENTORNO` | `produccion` | `desarrollo` es obligatorio para `GAPWISE_LLM=ejemplos` |
| `GAPWISE_MOTOR_SECRETO` | obligatoria | cabecera `X-Gapwise-Secreto` (>= 32 caracteres) |
| `GAPWISE_MODELO_NIVEL` | `modelos/clasificador_multilingue` | clasificador principal (XLM-R) |
| `GAPWISE_MODELO_NIVEL_RESPALDO` | `modelos/clasificador_nivel` | RoBERTa (solo inglés); solo si falta el principal |
| `GAPWISE_WHISPER_MODELO` / `_DISPOSITIVO` / `_PRECARGAR` | `large-v3` / `auto` / `1` | voz (local: el script usa `small` en `cpu`) |
| `GAPWISE_LLM` / `GAPWISE_LLM_MODELO` | `qwen` / `Qwen/Qwen3-8B` | `qwen` (GPU), `ejemplos` (desarrollo), `ninguno` |
| `GAPWISE_MOTOR_FALSO` | `0` | `1` = modelos falsos |
| `GAPWISE_LIMITE_TEXTO_S`, `_VOZ_S`, `_PRACTICA_S` | 15 / 120 / 180 | plazos de proceso |

Si un modelo no carga, el motor arranca igual: `GET /motor/salud` lo marca `cargado=false` con el motivo y su ruta
responde `503 modelo_no_disponible`.

## Motor en Modal con la web en tu PC

```powershell
powershell -ExecutionPolicy Bypass -File scripts\desplegar_modal.ps1        # una vez (gasta créditos)
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1 -Modal  # cada vez que la uses
.venv\Scripts\modal.exe app stop gapwise-motor                              # retirar el motor
```

El secreto y la URL quedan en `%LOCALAPPDATA%\gapwise` (el secreto, cifrado para tu usuario de Windows).
Tras cambiar código del backend: `desplegar_modal.ps1 -SoloCodigo`.
