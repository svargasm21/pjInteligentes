<#
.SYNOPSIS
  Levanta la app Gapwise completa en tu PC (sin Render, sin commits): pasarela + frontend, con el motor en el PC o en Modal.

.DESCRIPTION
  - Genera en memoria un secreto (>= 32) y un codigo de acceso (>= 12) aleatorios. NO se guardan en archivos.
  - Compila el frontend (npm run build en frontend/) si hace falta.
  - Motor en 127.0.0.1:8001 y pasarela en 127.0.0.1:8000 (sirve frontend/dist).
  - Imprime el codigo de acceso y la URL. Ctrl+C (o cerrar la ventana) detiene los dos procesos.

.PARAMETER Modal
  Usa el motor desplegado en Modal (GPU) en vez de uno local. Requiere haber ejecutado antes
  scripts\desplegar_modal.ps1. Gasta creditos de Modal mientras el motor esta encendido.

.PARAMETER Llm
  "ejemplos" (por defecto): practica con los ejercicios escritos a mano (solo desarrollo, sin GPU).
  "qwen": Qwen3 real (necesita GPU con CUDA). "ninguno": sin practica.

.PARAMETER WhisperModelo
  Modelo de Whisper para la voz en CPU (por defecto "small"; "base" es mas rapido). Solo si existe .venv312.

.PARAMETER Falso
  Modelos falsos (sin cargar el clasificador real): arranca en segundos, para probar la interfaz.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1
#>
param(
    [ValidateSet("ejemplos", "qwen", "ninguno")][string]$Llm = "ejemplos",
    [int]$PuertoPasarela = 8000,
    [int]$PuertoMotor = 8001,
    [string]$WhisperModelo = "small",
    [switch]$Modal,
    [switch]$Falso,
    [switch]$ForzarCompilar
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
$python = Join-Path $raiz ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "No encuentro .venv. Crea el entorno: python -m venv .venv ; .venv\Scripts\python.exe -m pip install -e `"backend[dev,web]`"" }

# El motor usa .venv312 (Python 3.12, con faster-whisper y av) si existe; si no, .venv y la voz queda desactivada.
$pythonMotor = Join-Path $raiz ".venv312\Scripts\python.exe"
if (-not (Test-Path $pythonMotor)) {
    $pythonMotor = $python
    Write-Host "Aviso: no hay .venv312; el motor usa .venv (Python 3.15) y la voz queda desactivada."
}

# --- Frontend -------------------------------------------------------------------------------------
$indice = Join-Path $raiz "frontend\dist\index.html"
$hayQueCompilar = $ForzarCompilar -or -not (Test-Path $indice)
if (-not $hayQueCompilar) {
    $ultimo = (Get-Item $indice).LastWriteTime
    $fuentes = Get-ChildItem (Join-Path $raiz "frontend\src"), (Join-Path $raiz "frontend\index.html") -Recurse -File -ErrorAction SilentlyContinue
    if ($fuentes | Where-Object { $_.LastWriteTime -gt $ultimo }) { $hayQueCompilar = $true }
}
if ($hayQueCompilar) {
    Write-Host "Compilando el frontend (npm run build)..."
    Push-Location (Join-Path $raiz "frontend")
    try {
        if (-not (Test-Path "node_modules")) { npm ci }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "npm run build fallo." }
    } finally { Pop-Location }
}

# --- Secretos en memoria (nunca a disco) -----------------------------------------------------------
$secreto = (& $python -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
$codigo = (& $python -c "import secrets; print(secrets.token_urlsafe(12))").Trim()
if ($secreto.Length -lt 32 -or $codigo.Length -lt 12) { throw "No se pudieron generar los secretos." }

# Los procesos hijos heredan estas variables; solo viven en este proceso.
$env:GAPWISE_ENTORNO = "desarrollo"
$env:GAPWISE_MOTOR_SECRETO = $secreto
$env:GAPWISE_CODIGO_ACCESO = $codigo
$env:GAPWISE_MOTOR_URL = "http://127.0.0.1:$PuertoMotor"
$env:GAPWISE_LLM = $Llm
if (-not $env:GAPWISE_WHISPER_MODELO) { $env:GAPWISE_WHISPER_MODELO = $WhisperModelo }
if (-not $env:GAPWISE_WHISPER_DISPOSITIVO) { $env:GAPWISE_WHISPER_DISPOSITIVO = "cpu" }
$env:GAPWISE_WEB_DIST = Join-Path $raiz "frontend\dist"
if ($Modal) {
    # Secreto y URL que guardo desplegar_modal.ps1 (el secreto, cifrado para tu usuario de Windows).
    $carpetaModal = Join-Path $env:LOCALAPPDATA "gapwise"
    $archivoSecreto = Join-Path $carpetaModal "motor.secreto"
    $archivoUrl = Join-Path $carpetaModal "motor.url"
    if (-not (Test-Path $archivoSecreto) -or -not (Test-Path $archivoUrl)) {
        throw "Este PC no esta conectado a un motor. Ejecuta scripts\conectar_modal.ps1 (motor ya desplegado) o scripts\desplegar_modal.ps1"
    }
    $cifrado = Get-Content $archivoSecreto | ConvertTo-SecureString
    $env:GAPWISE_MOTOR_SECRETO = [System.Net.NetworkCredential]::new("", $cifrado).Password
    $env:GAPWISE_MOTOR_URL = (Get-Content $archivoUrl -TotalCount 1).Trim()
}
if ($Falso) { $env:GAPWISE_MOTOR_FALSO = "1" }

# Registros de los servidores (sin secretos ni contenido: el motor no registra accesos).
$carpetaLog = Join-Path $env:TEMP "gapwise-local"
New-Item -ItemType Directory -Force $carpetaLog | Out-Null

function Iniciar-Servidor($nombre, $modulo, $puerto, $extra, $interprete) {
    $argumentos = @("-m", "uvicorn", $modulo, "--host", "127.0.0.1", "--port", "$puerto", "--workers", "1") + $extra
    Start-Process -FilePath $interprete -ArgumentList $argumentos -WorkingDirectory $raiz -PassThru -NoNewWindow `
        -RedirectStandardOutput (Join-Path $carpetaLog "$nombre.out.log") `
        -RedirectStandardError (Join-Path $carpetaLog "$nombre.err.log")
}

function Detener-Todo($procesos) {
    foreach ($p in $procesos) {
        if ($p -and -not $p.HasExited) { & taskkill /PID $p.Id /T /F | Out-Null }
    }
}

$procesos = @()
try {
  $motor = $null
  if (-not $Modal) {
    Write-Host "Levantando el motor en 127.0.0.1:$PuertoMotor (carga el modelo; puede tardar 20-60 s)..."
    $motor = Iniciar-Servidor "motor" "gapwise.api.motor.app:app" $PuertoMotor @("--no-access-log") $pythonMotor
    $procesos += $motor

    $espera = [DateTime]::Now.AddSeconds(240)
    $listo = $false
    while ([DateTime]::Now -lt $espera) {
        if ($motor.HasExited) { throw "El motor se detuvo. Mira $carpetaLog\motor.err.log" }
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$PuertoMotor/motor/salud" `
                -Headers @{ "X-Gapwise-Secreto" = $secreto } -TimeoutSec 3
            if ($r.StatusCode -eq 200) { $listo = $true; break }
        } catch { Start-Sleep -Milliseconds 700 }
    }
    if (-not $listo) { throw "El motor no respondio a tiempo. Mira $carpetaLog\motor.err.log" }
    $estado = (Invoke-RestMethod -Uri "http://127.0.0.1:$PuertoMotor/motor/salud" -Headers @{ "X-Gapwise-Secreto" = $secreto })
    Write-Host ("Motor listo. Clasificador: {0} (idiomas: {1}) | voz: {2} | practica: {3} | calificacion: {4}" -f `
        $estado.clasificador.cargado, ($estado.idiomas_clasificador -join ","), $estado.voz.cargado, $estado.practica.cargado, $estado.calificacion.cargado)
  }

    Write-Host "Levantando la pasarela en 127.0.0.1:$PuertoPasarela ..."
    $pasarela = Iniciar-Servidor "pasarela" "gapwise.api.pasarela.app:app" $PuertoPasarela @("--proxy-headers", "--no-access-log") $python
    $procesos += $pasarela
    $espera = [DateTime]::Now.AddSeconds(60)
    $listo = $false
    while ([DateTime]::Now -lt $espera) {
        if ($pasarela.HasExited) { throw "La pasarela se detuvo. Mira $carpetaLog\pasarela.err.log" }
        try {
            $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$PuertoPasarela/api/salud" -TimeoutSec 3
            if ($r.StatusCode -eq 200) { $listo = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $listo) { throw "La pasarela no respondio a tiempo. Mira $carpetaLog\pasarela.err.log" }

    Write-Host ""
    Write-Host "==================================================================="
    Write-Host " Gapwise esta listo."
    Write-Host "   Abre:             http://127.0.0.1:$PuertoPasarela"
    Write-Host "   Codigo de acceso: $codigo"
    Write-Host " (el codigo cambia cada vez que ejecutas este script; no se guarda)"
    if ($Modal) { Write-Host " Motor: Modal. Pulsa Encender en la app; se apaga solo tras 10 min sin uso." }
    elseif ($Llm -eq "ejemplos") { Write-Host " Practica: ejercicios de EJEMPLO escritos a mano (modo desarrollo), no el LLM." }
    Write-Host " Para detener todo: Ctrl+C en esta ventana."
    Write-Host "==================================================================="

    while ($true) {
        Start-Sleep -Seconds 1
        if (($motor -and $motor.HasExited) -or $pasarela.HasExited) { throw "Uno de los servidores se detuvo. Mira $carpetaLog" }
    }
} finally {
    Write-Host "Deteniendo los servidores..."
    Detener-Todo $procesos
    Remove-Item Env:GAPWISE_MOTOR_SECRETO, Env:GAPWISE_CODIGO_ACCESO -ErrorAction SilentlyContinue
}
