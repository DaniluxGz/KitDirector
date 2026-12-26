# Read-only check of the tools the kit needs. Installs and changes nothing.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot

function Check-Tool($tool, $label) {
    $cmd = Get-Command $tool -ErrorAction SilentlyContinue
    $path = $null
    if ($cmd) { $path = $cmd.Source }
    if (-not $path -and $tool -eq "agy") {
        $local = Join-Path $env:LOCALAPPDATA "agy\bin\agy.exe"
        if (Test-Path $local) { $path = $local }
    }
    if (-not $path) {
        Write-Output "$label : FALTA"
        return
    }
    $flag = "--version"
    if ($tool -like "ff*") { $flag = "-version" }
    $global:LASTEXITCODE = $null
    $output = @(& $path $flag 2>&1)
    $code = $LASTEXITCODE
    $version = $output | Select-Object -First 1
    if ($code -eq 0) {
        Write-Output "$label : OK - $version"
    } else {
        Write-Output "$label : REVISAR - $version"
    }
}

Write-Output "=== Herramientas base ==="
foreach ($tool in "python", "node", "npm", "ffmpeg", "ffprobe", "winget") {
    Check-Tool $tool $tool
}

Write-Output "=== Opcionales (render Motion y agentes) ==="
foreach ($tool in "hyperframes", "agy", "claude", "codex") {
    Check-Tool $tool $tool
}

Write-Output "=== Entorno local del kit ==="
$py = Join-Path $root ".venv\Scripts\python.exe"
if (Test-Path -LiteralPath $py) {
    Write-Output ".venv : OK"
} else {
    Write-Output ".venv : FALTA"
}
$model = Join-Path $root "apps\autoedit\models\ggml-small.bin"
if (Test-Path -LiteralPath $model) {
    Write-Output "whisper_model : OK"
} else {
    Write-Output "whisper_model : FALTA"
}
$perfil = Join-Path $root "perfil\canal.md"
if (Test-Path -LiteralPath $perfil) {
    Write-Output "perfil : OK"
} else {
    Write-Output "perfil : FALTA"
}
