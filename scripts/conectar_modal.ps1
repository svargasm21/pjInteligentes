<#
.SYNOPSIS
  Conecta este PC a un motor de Gapwise que ya esta desplegado en Modal. No necesita modelos ni cuenta de Modal.

.DESCRIPTION
  Pide la URL del motor y la clave secreta, y las guarda en %LOCALAPPDATA%\gapwise (la clave, cifrada para tu
  usuario de Windows). Despues: scripts\levantar_local.ps1 -Modal

  Para obtener la URL y la clave, en el PC que desplego el motor:
    powershell -ExecutionPolicy Bypass -File scripts\conectar_modal.ps1 -Mostrar

  Pasa la clave por un medio privado. Nunca la subas al repositorio.

.PARAMETER Url
  URL del motor (https://...modal.run). Si no se da, se pide.

.PARAMETER Mostrar
  Muestra la URL y la clave guardadas en este PC, para conectar otro.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\conectar_modal.ps1
#>
param([string]$Url, [switch]$Mostrar)

$ErrorActionPreference = "Stop"
$carpeta = Join-Path $env:LOCALAPPDATA "gapwise"
$archivoSecreto = Join-Path $carpeta "motor.secreto"
$archivoUrl = Join-Path $carpeta "motor.url"

if ($Mostrar) {
    if (-not (Test-Path $archivoSecreto) -or -not (Test-Path $archivoUrl)) { throw "Este PC no esta conectado a ningun motor." }
    $clave = [System.Net.NetworkCredential]::new("", (Get-Content $archivoSecreto | ConvertTo-SecureString)).Password
    Write-Host "URL:   $((Get-Content $archivoUrl -TotalCount 1).Trim())"
    Write-Host "Clave: $clave"
    Write-Host "(pasala por un medio privado y cierra esta ventana despues)"
    return
}

if (-not $Url) { $Url = Read-Host "URL del motor (https://...modal.run)" }
$Url = $Url.Trim().TrimEnd("/")
if ($Url -notmatch '^https://[A-Za-z0-9.-]+\.modal\.run$') { throw "La URL no parece de Modal: $Url" }

$segura = Read-Host "Clave secreta (no se muestra al escribir)" -AsSecureString
$clave = [System.Net.NetworkCredential]::new("", $segura).Password.Trim()
if ($clave.Length -lt 32) { throw "La clave debe tener al menos 32 caracteres; revisa que la copiaste completa." }

if ((Test-Path $archivoSecreto) -and (Read-Host "Este PC ya tiene una clave guardada. ¿Reemplazarla? (s/n)") -ne "s") {
    Write-Host "Sin cambios."
    return
}
New-Item -ItemType Directory -Force $carpeta | Out-Null
ConvertTo-SecureString $clave -AsPlainText -Force | ConvertFrom-SecureString | Set-Content $archivoSecreto
Set-Content $archivoUrl $Url
Write-Host "Conectado. Ahora ejecuta:  powershell -ExecutionPolicy Bypass -File scripts\levantar_local.ps1 -Modal"
Write-Host "Si la app dice que el motor rechaza la clave, la clave no coincide con la de Modal."
