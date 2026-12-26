# Messages stay ASCII: Windows PowerShell 5.1 misreads UTF-8 files without BOM.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Find-Agy {
    $cmd = Get-Command agy -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $local = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"
    if (Test-Path $local) { return $local }
    return $null
}

$agy = Find-Agy
if (-not $agy) {
    Write-Host "Falta Antigravity CLI (agy), el asistente que configura el kit."
    Write-Host "Se instala con el instalador oficial de Google (antigravity.google)."
    $answer = Read-Host "Quieres instalarlo ahora? (S/N)"
    if ($answer -notmatch '^[sS]') {
        Write-Host "No se instalo nada."
        exit
    }
    Invoke-RestMethod https://antigravity.google/cli/install.ps1 | Invoke-Expression
    $agy = Find-Agy
    if (-not $agy) {
        Write-Host "No encuentro agy. Cierra esta ventana y abre INICIAR.bat otra vez."
        exit 1
    }
}

# The kit tools call "agy" by name, so make its folder visible to this session only.
$env:PATH = (Split-Path -Parent $agy) + ";" + $env:PATH

Write-Host ""
Write-Host "Inicia sesion con tu cuenta de Google si te lo pide."
Write-Host "Cuando el asistente este listo, escribe: Configura mi kit"
Write-Host ""
& $agy
