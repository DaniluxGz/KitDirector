# Local idempotent setup inside the kit folder. Messages stay ASCII for Windows PowerShell 5.1.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

function Check($what) { if ($LASTEXITCODE -ne 0) { throw "Fallo: $what" } }

Write-Host "1. Entorno de Python del kit"
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
Check "se necesita Python 3.11 o superior"
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    python -m venv .venv
    Check "crear .venv"
}

$global:LASTEXITCODE = $null
& $py -c "import mcp, requests, dotenv, PySide6" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $py -m pip install --disable-pip-version-check -r apps\requirements.txt
    Check "instalar dependencias"
} else {
    Write-Host "Dependencias Python ya instaladas."
}

Write-Host "2. Carpetas de trabajo"
foreach ($d in "apps\autoedit\recursos", "apps\autoedit\renders", "apps\autoedit\models",
               "apps\motion\componentes", "apps\motion\renders", "proyectos", ".codex") {
    New-Item -ItemType Directory -Force (Join-Path $root $d) | Out-Null
}

Write-Host "3. Modelo de transcripcion (unos 490 MB, una sola vez)"
$model = Join-Path $root "apps\autoedit\models\ggml-small.bin"
if (-not (Test-Path -LiteralPath $model)) {
    $part = "$model.part"
    curl.exe -L --fail -o $part "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin"
    Check "descargar el modelo"
    Move-Item -LiteralPath $part -Destination $model
} else {
    Write-Host "Modelo Whisper ya presente."
}

Write-Host "4. Configuracion MCP opcional para agentes (agy, Claude Code, Codex)"
$mcpScript = Join-Path $root "apps\automatizacion\mcp_server.py"
$serverObj = [pscustomobject]@{
    command = $py
    args    = @("-X", "utf8", $mcpScript)
}

foreach ($cfgPath in (Join-Path $root ".agents\mcp_config.json"), (Join-Path $root ".mcp.json")) {
    $data = [pscustomobject]@{ mcpServers = [pscustomobject]@{} }
    if (Test-Path -LiteralPath $cfgPath) {
        $data = [IO.File]::ReadAllText($cfgPath) | ConvertFrom-Json
    }
    $data.mcpServers | Add-Member -NotePropertyName kitplugtoplay -NotePropertyValue $serverObj -Force
    [IO.File]::WriteAllText($cfgPath, ($data | ConvertTo-Json -Depth 6))
}

$codexToml = Join-Path $root ".codex\config.toml"
$pyEsc = $py.Replace("\", "\\")
$mcpEsc = $mcpScript.Replace("\", "\\")
$tomlBlock = "[mcp_servers.kitplugtoplay]`r`ncommand = `"$pyEsc`"`r`nargs = [`"-X`", `"utf8`", `"$mcpEsc`"]`r`n"
if (Test-Path -LiteralPath $codexToml) {
    $existing = [IO.File]::ReadAllText($codexToml)
    if ($existing -notmatch "\[mcp_servers\.kitplugtoplay\]") {
        [IO.File]::AppendAllText($codexToml, "`r`n" + $tomlBlock)
    }
} else {
    [IO.File]::WriteAllText($codexToml, $tomlBlock)
}

Write-Host "5. Comprobaciones"
$filters = (ffmpeg -hide_banner -filters) -join "`n"
if ($filters -notmatch "\bwhisper\b") {
    Write-Host "AVISO: este FFmpeg no incluye el filtro whisper. La transcripcion no funcionara."
}
if (Get-Command node -ErrorAction SilentlyContinue) {
    node (Join-Path $root "apps\motion\motion\setup.cjs")
    Check "verificar recursos de Motion"
}
if (-not (Get-Command hyperframes -ErrorAction SilentlyContinue)) {
    Write-Host "AVISO: no se encontro hyperframes. El renderizado de Motion requiere instalar HyperFrames CLI."
}
& $py -c "import mcp, requests, dotenv, PySide6"
Check "importar dependencias"
Write-Host "Listo. Configuracion local y MCP opcional preparados."
