<#
.SYNOPSIS
Installs the Civ 7 Ollama Opponent: Python environment, Ollama model and game mod.

.DESCRIPTION
Safe to run again, for example after updating the project. Needs no administrator
rights unless -BlockDebugPorts is used. Game settings files are never edited.

.PARAMETER Python
Python 3.11+ (the Windows build) to use instead of the one found automatically.

.PARAMETER SkipModel
Do not check for or download the Ollama model.

.PARAMETER BlockDebugPorts
Add a Windows Firewall rule that stops other devices reaching the game's debug
ports (4318 and 9444). Needs an administrator PowerShell.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\install.ps1
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$Python,
    [switch]$SkipModel,
    [switch]$BlockDebugPorts
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$modSource = Join-Path $root 'mod\ollama-opponent'
$gameData = Join-Path $env:LOCALAPPDATA "Firaxis Games\Sid Meier's Civilization VII"
$modTarget = Join-Path $gameData 'Mods\ollama-opponent'
$venv = Join-Path $root '.venv'
$venvPython = Join-Path $venv 'Scripts\python.exe'
$ruleName = 'Block Civ7 debug ports'
$ruleCommand = "New-NetFirewallRule -DisplayName `"$ruleName`" -Direction Inbound -Action Block -Protocol TCP -LocalPort 4318,9444"
# Prints "ok" only for a new enough Windows build of Python. MSYS2 and MinGW builds
# lay out virtual environments differently.
$probe = "import sys, sysconfig; print('ok' if sys.version_info >= (3, 11) and sysconfig.get_platform().startswith('win') else 'no')"

function Test-Python([string]$Exe, [string[]]$Prefix = @()) {
    if (-not (Get-Command $Exe -ErrorAction SilentlyContinue)) { return $false }
    # Windows PowerShell treats redirected stderr as an error under 'Stop'.
    $ErrorActionPreference = 'Continue'
    try { $answer = & $Exe @Prefix -c $probe 2>$null } catch { return $false }
    return "$answer" -eq 'ok'
}

function Invoke-Checked([string]$What, [scriptblock]$Command) {
    $ErrorActionPreference = 'Continue'
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE)." }
}

# ------------------------------------------------ checks, before changing anything
foreach ($needed in 'config.json', 'requirements.txt', 'mod\ollama-opponent\ollama-opponent.modinfo') {
    if (-not (Test-Path -LiteralPath (Join-Path $root $needed))) {
        throw "Missing $needed. Run install.ps1 from the complete project folder."
    }
}
$model = (Get-Content -LiteralPath (Join-Path $root 'config.json') -Raw -Encoding UTF8 | ConvertFrom-Json).ollama.model

if (Test-Path -LiteralPath $modTarget) {
    if ((Get-Item -LiteralPath $modTarget -Force).LinkType) {
        throw "$modTarget is a link. Remove it yourself, then run install.ps1 again."
    }
    $info = Join-Path $modTarget 'ollama-opponent.modinfo'
    $ours = (Test-Path -LiteralPath $info) -and ((Get-Content -LiteralPath $info -Raw) -match '<Mod\s+id="ollama-opponent"')
    if (-not $ours -and (Get-ChildItem -LiteralPath $modTarget -Force)) {
        throw "$modTarget exists but is not this mod. Move it away, then run install.ps1 again."
    }
}

$interpreter = $null
if (-not (Test-Python $venvPython)) {
    if ((Test-Path -LiteralPath $venv) -and -not (Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg'))) {
        throw "$venv exists but is not a Python environment. Move it away, then run install.ps1 again."
    }
    if ($Python) {
        $candidates = @(@{ Exe = $Python; Prefix = @() })
    } else {
        $candidates = @(
            @{ Exe = 'py'; Prefix = @('-3') },
            @{ Exe = 'python'; Prefix = @() },
            @{ Exe = 'python3'; Prefix = @() })
    }
    $interpreter = $candidates | Where-Object { Test-Python $_.Exe $_.Prefix } | Select-Object -First 1
    if (-not $interpreter) {
        throw 'No suitable Python found. Install Python 3.11 or newer from python.org, then run install.ps1 again (or pass -Python <path to python.exe>).'
    }
}

if (-not $SkipModel -and -not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    throw 'Ollama is not installed. Install it from ollama.com, then run install.ps1 again (or pass -SkipModel).'
}

$steam = Get-ItemProperty 'HKCU:\Software\Valve\Steam\Apps\1295660' -ErrorAction SilentlyContinue
if (-not $steam -or $steam.Installed -ne 1) {
    Write-Warning 'Steam does not list Civilization VII as installed. Installing anyway.'
}
$appOptions = Join-Path $gameData 'AppOptions.txt'
if ((Test-Path -LiteralPath $appOptions) -and (Select-String -LiteralPath $appOptions -Pattern '^\s*UIDebugger\s+0' -Quiet)) {
    Write-Warning "AppOptions.txt has 'UIDebugger 0', so the helper cannot reach the game. Change it to 'UIDebugger 1' in $appOptions"
}

# ------------------------------------------------ Python environment
if ($interpreter -and $PSCmdlet.ShouldProcess($venv, 'Create Python environment')) {
    Write-Host 'Creating the Python environment...'
    if (Test-Path -LiteralPath $venv) { Remove-Item -LiteralPath $venv -Recurse -Force }
    $exe = $interpreter.Exe
    $prefix = $interpreter.Prefix
    Invoke-Checked 'Creating the Python environment' { & $exe @prefix -m venv $venv }
}
if ($PSCmdlet.ShouldProcess($venv, 'Install Python packages')) {
    Write-Host 'Installing Python packages...'
    $hasPip = & { $ErrorActionPreference = 'Continue'; & $venvPython -m pip --version 2>$null | Out-Null; $LASTEXITCODE -eq 0 }
    if (-not $hasPip) { Invoke-Checked 'Adding pip' { & $venvPython -m ensurepip --upgrade | Out-Null } }
    Invoke-Checked 'Installing Python packages' {
        & $venvPython -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'requirements.txt')
    }
    Push-Location -LiteralPath $root
    try {
        Invoke-Checked 'Checking config.json' {
            & $venvPython -c 'import pathlib, sys; from bridge.config import load_config; load_config(pathlib.Path(sys.argv[1]))' (Join-Path $root 'config.json')
        }
    } finally {
        Pop-Location
    }
}

# ------------------------------------------------ model
if (-not $SkipModel) {
    $installed = & {
        $ErrorActionPreference = 'Continue'
        $lines = ollama list
        if ($LASTEXITCODE -ne 0) { throw 'Cannot talk to Ollama. Start the Ollama app, then run install.ps1 again.' }
        $lines | Select-Object -Skip 1 | ForEach-Object { ($_ -split '\s+')[0] }
    }
    if ($installed -contains $model) {
        Write-Host "Model $model is already downloaded."
    } elseif ($PSCmdlet.ShouldProcess($model, 'Download Ollama model')) {
        Write-Host "Downloading $model (the default is about 19 GB)..."
        Invoke-Checked "Downloading $model" { ollama pull $model }
    }
}

# ------------------------------------------------ mod
if ($PSCmdlet.ShouldProcess($modTarget, 'Install the game mod')) {
    Write-Host 'Installing the game mod...'
    New-Item -ItemType Directory -Force (Split-Path $modTarget) | Out-Null
    if (Test-Path -LiteralPath $modTarget) { Remove-Item -LiteralPath $modTarget -Recurse -Force }
    Copy-Item -LiteralPath $modSource -Destination $modTarget -Recurse
}

# ------------------------------------------------ firewall
$rule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if ($rule) {
    Write-Host 'The firewall rule for the debug ports is already there.'
} else {
    $admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
    if ($BlockDebugPorts -and $admin) {
        if ($PSCmdlet.ShouldProcess($ruleName, 'Add firewall rule')) {
            New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Action Block -Protocol TCP -LocalPort 4318, 9444 | Out-Null
            Write-Host 'Added a firewall rule so other devices cannot reach the debug ports.'
        }
    } else {
        Write-Warning "Civ VII accepts code from your network on port 9444 while it runs, with or without this mod."
        Write-Warning "To block that, run this in an administrator PowerShell: $ruleCommand"
    }
}

if (Get-Process -Name 'Civ7_*' -ErrorAction SilentlyContinue) {
    Write-Warning 'Civilization VII is running. Restart it to load the mod.'
}
if (-not $WhatIfPreference) {
    Write-Host ''
    Write-Host 'Installed. Before each game, start the helper from this folder and leave it open:'
    Write-Host '  .venv\Scripts\python -m bridge.main --config config.json'
}
