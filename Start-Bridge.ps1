<#
.SYNOPSIS
Starts the Civ 7 Ollama Opponent bridge (the helper program).

.DESCRIPTION
Run this before each game and leave the window open while you play. It checks
that the Python environment and config exist, confirms the Ollama server is
reachable and the configured model is installed, then starts the bridge in
this window. The bridge waits on its own until a hotseat game is running, so
it can be started before Civ VII.

Needs no administrator rights. Run install.ps1 first if the environment or
the model is missing.

.PARAMETER Config
Path to the config file (default: config.json in the project folder).

.PARAMETER Stub
Run with the deterministic rule-based stub instead of a model, for testing
the bridge without Ollama.

.PARAMETER MaxTurns
Stop after this many completed turns (mainly for testing).

.PARAMETER NoWaitForOllama
Skip the preflight Ollama check and start the bridge anyway. The bridge
still waits for Ollama before playing, but it will not stop at startup.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\Start-Bridge.ps1

.EXAMPLE
.\Start-Bridge.ps1 -Stub -MaxTurns 3
#>
[CmdletBinding()]
param(
    [string]$Config = 'config.json',
    [switch]$Stub,
    [int]$MaxTurns,
    [switch]$NoWaitForOllama
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$venvPython = Join-Path $root '.venv\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "The Python environment is missing ($venvPython). Run install.ps1 first."
}
if (-not (Test-Path -LiteralPath $Config)) {
    throw "Cannot find the config file: $Config"
}
$Config = (Resolve-Path -LiteralPath $Config).Path

# Quick config check, so a typo stops here instead of after the model loads.
Push-Location -LiteralPath $root
try {
    $ErrorActionPreference = 'Continue'
    & $venvPython -c 'import pathlib, sys; from bridge.config import load_config; load_config(pathlib.Path(sys.argv[1]))' $Config
    if ($LASTEXITCODE -ne 0) { throw "The config file $Config is not valid. Fix it, then run this again." }
} finally {
    Pop-Location
}

if (-not $Stub -and -not $NoWaitForOllama) {
    $cfg = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    $baseUrl = $cfg.ollama.base_url.TrimEnd('/')
    $model = $cfg.ollama.model
    try {
        $tags = Invoke-RestMethod -Uri "$baseUrl/api/tags" -TimeoutSec 10
    } catch {
        throw "Ollama is not reachable at $baseUrl. Start the Ollama app, then run this again (or pass -NoWaitForOllama to start anyway)."
    }
    if ($model -notin @($tags.models | ForEach-Object { $_.name })) {
        $listing = @($tags.models | ForEach-Object { $_.name }) -join "`n  "
        throw "Model '$model' is not installed in Ollama. Run 'ollama pull $model' or pick one of:`n  $listing"
    }
    Write-Host "Ollama is up; model $model is installed."
}

$bridgeArgs = @('-m', 'bridge.main', '--config', $Config)
if ($Stub) { $bridgeArgs += '--stub' }
if ($MaxTurns -gt 0) { $bridgeArgs += @('--max-turns', $MaxTurns) }

Write-Host 'Starting the bridge. Leave this window open while you play; close it to stop.'
Push-Location -LiteralPath $root
try {
    & $venvPython @bridgeArgs
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
