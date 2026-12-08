<#
.SYNOPSIS
  Despliega el motor de Gapwise en Modal. GASTA CREDITOS de tu cuenta.

.DESCRIPTION
  1. Genera una vez el secreto pasarela-motor y lo guarda cifrado (solo tu usuario de Windows puede
     leerlo) en %LOCALAPPDATA%\gapwise, fuera del repositorio; lo registra como Secret de Modal.
  2. Sube tu clasificador (modelos\clasificador_multilingue, ~1,1 GB) a un Volume de Modal.
  3. Descarga Whisper large-v3 y Qwen3-8B dentro de Modal (no pasan por tu PC).
  4. Despliega el motor y guarda su URL.
  Despues: scripts\levantar_local.ps1 -Modal

  Para dejar de usarlo: .venv\Scripts\modal.exe app stop gapwise-motor

.PARAMETER NuevaClave
  Crea una clave nueva aunque Modal ya tenga una. Los demas PC conectados (y Render) dejaran de
  funcionar hasta que reciban la clave nueva.

.PARAMETER SoloCodigo
  Solo vuelve a desplegar el codigo (sin subir pesos ni descargar modelos).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\desplegar_modal.ps1
#>
param([switch]$SoloCodigo, [switch]$NuevaClave)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$python = Join-Path $raiz ".venv\Scripts\python.exe"
$modal = Join-Path $raiz ".venv\Scripts\modal.exe"
if (-not (Test-Path $modal)) { throw "No encuentro Modal. Instala con: .venv\Scripts\python.exe -m pip install modal ; .venv\Scripts\modal.exe setup" }
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONWARNINGS = "ignore"
$archivo = "backend\src\gapwise\api\motor\modal_app.py"
$pesos = "modelos\clasificador_multilingue"

function Confirm-Exito($paso) { if ($LASTEXITCODE -ne 0) { throw "Fallo el paso: $paso" } }

# --- 1. Secreto ------------------------------------------------------------------------------------
$carpeta = Join-Path $env:LOCALAPPDATA "gapwise"
New-Item -ItemType Directory -Force $carpeta | Out-Null
$archivoSecreto = Join-Path $carpeta "motor.secreto"
if (-not (Test-Path $archivoSecreto)) {
    $existentes = (& $modal secret list --json) | Out-String
    if ($existentes -match '"name":\s*"gapwise-motor"' -and -not $NuevaClave) {
        throw ("Modal ya tiene una clave (gapwise-motor) y este PC no la conoce. Conectate primero con " +
            "scripts\conectar_modal.ps1 usando la clave del otro PC, o usa -NuevaClave para reemplazarla " +
            "(los demas PC y Render dejaran de conectarse).")
    }
    $nuevo = (& $python -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
    ConvertTo-SecureString $nuevo -AsPlainText -Force | ConvertFrom-SecureString | Set-Content $archivoSecreto
}
$secreto = [System.Net.NetworkCredential]::new("", (Get-Content $archivoSecreto | ConvertTo-SecureString)).Password
$temporal = Join-Path $carpeta "secreto.tmp.env"
try {
    [System.IO.File]::WriteAllText($temporal, "GAPWISE_MOTOR_SECRETO=$secreto")
    & $modal secret create gapwise-motor --from-dotenv $temporal --force
    Confirm-Exito "crear el secreto en Modal"
} finally {
    Remove-Item $temporal -ErrorAction SilentlyContinue
}

if (-not $SoloCodigo) {
    # --- 2. Pesos propios ----------------------------------------------------------------------------
    if (-not (Test-Path (Join-Path $pesos "model.safetensors"))) { throw "No encuentro los pesos en $pesos" }
    & $modal volume create gapwise-modelos
    # Si el volumen ya existe, el comando anterior falla y se puede continuar.
    Write-Host "Subiendo tu clasificador (~1,1 GB; depende de tu internet)..."
    & $modal volume put --force gapwise-modelos $pesos /nivel/xlmr
    Confirm-Exito "subir los pesos"
    & $modal volume ls gapwise-modelos /nivel/xlmr
    Confirm-Exito "comprobar los pesos subidos"

    # --- 3. Modelos publicos -------------------------------------------------------------------------
    Write-Host "Descargando Whisper y Qwen3 dentro de Modal (la primera vez tarda varios minutos)..."
    & $modal run "${archivo}::preparar_modelos"
    Confirm-Exito "descargar los modelos"
}

# --- 4. Despliegue --------------------------------------------------------------------------------
& $modal deploy $archivo
Confirm-Exito "desplegar"
$url = (& $python -c "import modal; print(modal.Cls.from_name('gapwise-motor', 'Motor')().web.get_web_url())" | Select-Object -Last 1)
Confirm-Exito "obtener la URL"
if ($url -notmatch '^https://\S+\.modal\.run/?$') { throw "No reconozco la URL del motor: $url" }
Set-Content (Join-Path $carpeta "motor.url") $url.Trim()

Write-Host ""
Write-Host "Motor desplegado en $url"
Write-Host "Ahora ejecuta:  powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1 -Modal"
