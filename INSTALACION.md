# Instalar y desplegar Gapwise desde cero

Guía para poner a funcionar la app en otro computador con Windows. Todos los comandos son de **PowerShell**
y se ejecutan desde la carpeta raíz del proyecto, salvo que se diga otra cosa.

La app tiene tres piezas:

| Pieza | Qué es | Dónde puede correr |
|---|---|---|
| **Frontend** | La interfaz (React) | La sirve la pasarela; no se despliega aparte |
| **Pasarela (API)** | API ligera: código de acceso y reenvío al motor | Tu PC o Render |
| **Motor** | API con los modelos de IA | Tu PC (CPU, limitado) o Modal (GPU) |

Hay tres formas de usarla. Elige una y sigue solo sus secciones:

| Forma | Secciones | Práctica con IA | Costo |
|---|---|---|---|
| **A. Todo en tu PC** | 1, 2, 3, 4 | No (ejercicios de ejemplo) | Gratis |
| **B. Web en tu PC + motor en Modal** (la recomendada) | 1, 2, 3, 5 | Sí | Créditos de Modal |
| **C. Web en Render + motor en Modal** | 1, 2, 3, 5, 6 | Sí | Créditos de Modal |

Si el motor **ya está desplegado** en Modal desde otro PC, en este solo necesitas las secciones 1, 3 (sin
`.venv312`) y 5.3. No hacen falta los modelos, ni GPU, ni cuenta de Modal.

---

## 1. Programas necesarios

Instálalos una sola vez:

| Programa | Versión | Comando (`winget`) |
|---|---|---|
| Git | cualquiera reciente | `winget install Git.Git` |
| Git LFS | cualquiera reciente | `winget install GitHub.GitLFS` |
| Python | **3.12** | `winget install Python.Python.3.12` |
| Node.js | 24 | `winget install OpenJS.NodeJS.LTS` |

Cierra y vuelve a abrir PowerShell después de instalar. Comprueba:
```powershell
py -3.12 --version
node --version
git lfs version
```

Usa Python 3.12: `faster-whisper` (la voz) no tiene versión para Python más nuevo.

Si Windows bloquea librerías de spaCy al ejecutar las pruebas, desactiva *Control inteligente de aplicaciones*
(Seguridad de Windows › Control de aplicaciones y navegador).

---

## 2. Descargar el código y el modelo

```powershell
git lfs install
git clone https://github.com/svargasm21/pjInteligentes.git
cd pjInteligentes
```

**El modelo del clasificador** debe quedar en `modelos\clasificador_multilingue\` con estos 5 archivos:

```
config.json   gapwise_config.json   model.safetensors (~1,1 GB)   tokenizer.json   tokenizer_config.json
```

- Si el repositorio ya trae el modelo (Git LFS), `git clone` lo descarga. Compruébalo: `model.safetensors`
  debe pesar unos 1.100 MB, no unos pocos KB.
- Si no, pídele al equipo el archivo `clasificador_multilingue.zip` y descomprímelo en esa carpeta.

Los datos de entrenamiento (CSV y corpus FCE) **no** hacen falta para usar la app; solo para reentrenar.

---

## 3. Instalar las dependencias

La app usa dos entornos de Python, porque la pasarela es ligera y el motor es pesado:

```powershell
# Pasarela, pruebas y cliente de Modal
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -U pip
.venv\Scripts\python.exe -m pip install -e "backend[dev,web]" modal
.venv\Scripts\python.exe -m spacy download en_core_web_sm

# Motor local (solo para la forma A; tarda: descarga PyTorch)
py -3.12 -m venv .venv312
.venv312\Scripts\python.exe -m pip install -U pip
.venv312\Scripts\python.exe -m pip install -e "backend[gpu,voz,web]"
.venv312\Scripts\python.exe -m spacy download en_core_web_sm

# Frontend
cd frontend
npm ci
npm run build
cd ..
```

Comprueba que todo está bien:
```powershell
.venv\Scripts\python.exe -m pytest backend      # deben pasar todas (algunas se saltan)
cd frontend; npm test; cd ..
```

---

## 4. Forma A: todo en tu PC

```powershell
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1
```

El script:
- arranca el motor en `127.0.0.1:8001` y la pasarela en `127.0.0.1:8000`;
- compila el frontend si cambió;
- imprime el **código de acceso**, que cambia en cada ejecución.

Abre `http://127.0.0.1:8000` y escribe el código. Para detener todo: `Ctrl+C`.

| Opción | Para qué |
|---|---|
| `-WhisperModelo base` | Voz más rápida, menos precisa (por defecto `small`) |
| `-Falso` | Modelos falsos: arranca al instante, para probar la interfaz |
| `-Llm ninguno` | Sin práctica |

Limitaciones en CPU: la voz usa un Whisper pequeño y la práctica muestra **ejercicios de ejemplo** escritos a
mano, no generados por la IA. Los registros quedan en `%TEMP%\gapwise-local`.

---

## 5. Motor en Modal (formas B y C)

Modal da una GPU en la nube que se apaga sola cuando no se usa. El plan gratuito incluye créditos mensuales.

### 5.1 Cuenta (una vez)
1. Crea una cuenta en modal.com.
2. En *Settings › Usage and Billing*, pon un **límite de gasto**.
3. Conecta tu PC (abre el navegador para autorizar):
   ```powershell
   .venv\Scripts\modal.exe setup
   ```

### 5.2 Desplegar
```powershell
powershell -ExecutionPolicy Bypass -File scripts\desplegar_modal.ps1
```

El script, en este orden:
1. Crea la clave secreta entre pasarela y motor, la guarda **cifrada** en `%LOCALAPPDATA%\gapwise` y la
   registra en Modal (Secret `gapwise-motor`).
2. Sube tu clasificador al volumen `gapwise-modelos` (~1,1 GB).
3. Descarga Whisper `large-v3` y Qwen3-8B **dentro de Modal** (no pasan por tu PC).
4. Despliega el motor y guarda su URL en `%LOCALAPPDATA%\gapwise\motor.url`.

La primera vez tarda entre 10 y 20 minutos. Si solo cambiaste código del backend:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\desplegar_modal.ps1 -SoloCodigo
```
Si cambiaste el modelo, ejecuta el script completo, sin `-SoloCodigo`.

### 5.3 Conectar otro PC a un motor ya desplegado
En el PC que desplegó el motor, muestra la URL y la clave:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\conectar_modal.ps1 -Mostrar
```
En el otro PC (pide los dos datos; la clave no se ve al escribirla):
```powershell
powershell -ExecutionPolicy Bypass -File scripts\conectar_modal.ps1
```
Pasa la clave por un medio privado; nunca la subas al repositorio ni la pegues en un chat. Para volver a
desplegar desde ese otro PC, conéctalo primero así: si no, `desplegar_modal.ps1` se detiene para no reemplazar
la clave que usan los demás.

### 5.4 Forma B: usar la web en tu PC con el motor en Modal
```powershell
powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1 -Modal
```
Abre `http://127.0.0.1:8000`, escribe el código y pulsa **Encender**. El motor tarda unos **3 minutos** en
arrancar y se apaga solo tras 10 minutos sin uso. Para una presentación, enciéndelo 5 minutos antes.

### 5.5 Apagar y retirar
```powershell
.venv\Scripts\modal.exe container list                  # ¿hay algo encendido?
.venv\Scripts\modal.exe container stop <ID> --yes       # apagarlo ya
.venv\Scripts\modal.exe app stop gapwise-motor          # retirar el motor por completo
```

### Costos medidos (GPU T4)
| Acción | Tiempo |
|---|---|
| Encender | ~3 min |
| Nivel de un texto | ~1 s |
| Voz | segundos |
| Práctica de 1 tema / 3 temas | ~2 min / ~4 min |

Se cobra mientras el motor está encendido, incluidos los 10 minutos de espera antes de apagarse.

---

## 6. Forma C: publicar la web en Render

> **No probado.** Esta sección sigue el diseño de `docs/web/arquitectura.md`, pero la pasarela nunca se ha
> desplegado en Render. Revisa los registros de Render en el primer despliegue.

Render sirve la pasarela y el frontend en una dirección pública `https://<nombre>.onrender.com`. El plan
gratuito se duerme tras 15 minutos sin visitas y tarda cerca de 1 minuto en despertar.

**Requisito:** el motor ya debe estar desplegado en Modal (sección 5) y el código subido a GitHub.

### 6.1 Crear el servicio
En render.com: *New › Web Service*, conecta el repositorio y usa:

| Campo | Valor |
|---|---|
| Runtime | Python |
| Build Command | `pip install --no-deps ./backend && pip install -r backend/requisitos-pasarela.txt && cd frontend && npm ci && npm run build` |
| Start Command | `uvicorn gapwise.api.pasarela.app:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers` |
| Plan | Free |

Si el build falla porque no encuentra `npm`, el entorno de Python de Render no trae Node.js. En ese caso hay que
usar un `Dockerfile` (pendiente de hacer).

### 6.2 Variables de entorno
En *Environment* del servicio:

| Variable | Valor |
|---|---|
| `PYTHON_VERSION` | `3.12.10` |
| `GAPWISE_ENTORNO` | `produccion` |
| `GAPWISE_MOTOR_URL` | la URL del motor (ver abajo) |
| `GAPWISE_MOTOR_SECRETO` | la misma clave que tiene Modal (ver abajo) |
| `GAPWISE_CODIGO_ACCESO` | el código que darás a los usuarios (12 caracteres o más) |
| `GAPWISE_ORIGENES` | `https://<nombre>.onrender.com` (la dirección de tu servicio, sin `/` final) |

Para obtener la URL y la clave, en un PC conectado al motor:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\conectar_modal.ps1 -Mostrar
```
Pega la clave directamente en Render; no la guardes en archivos del proyecto ni la compartas por chat.

Si cambias la clave, la de Render y la de Modal deben coincidir: vuelve a ejecutar `desplegar_modal.ps1 -SoloCodigo`
en el mismo PC y actualiza la variable en Render.

### 6.3 Comprobar
Abre `https://<nombre>.onrender.com`, entra con el código y pulsa **Encender**. Si la pasarela no arranca, el
registro de Render dice qué variable falta: la pasarela se niega a arrancar con claves débiles o con una URL
del motor que no sea `https`.

---

## 7. Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `No encuentro .venv` | Falta la sección 3 |
| El motor local no responde a tiempo | Mira `%TEMP%\gapwise-local\motor.err.log`; casi siempre falta el modelo en `modelos\clasificador_multilingue` |
| "No pude estimar el nivel" | El modelo cargado no incluye ese idioma (revisa `idiomas` en `gapwise_config.json`) |
| `El motor aun no esta desplegado` con `-Modal` | Este PC no está conectado: sección 5.3 (o 5.2 si nadie lo ha desplegado) |
| `Modal ya tiene una clave` al desplegar | Conecta este PC con la clave existente (5.3) antes de desplegar |
| La app dice "motor apagado" | Pulsa **Encender** y espera unos 3 minutos |
| `401` del motor | La clave de la pasarela no coincide con la de Modal |
| `model.safetensors` pesa pocos KB | Git LFS no estaba instalado al clonar: `git lfs install` y `git lfs pull` |

## Más documentación
- `docs/GUIA_COMPLETA.md`: cómo funciona la app, archivo por archivo.
- `docs/web/`: requisitos, arquitectura, contrato de la API y mediciones.
- `DOCUMENTACION_PROYECTO.md`: decisiones, métricas y relación con el curso.
