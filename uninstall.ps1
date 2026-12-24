<#
.SYNOPSIS
Removes what install.ps1 added: the game mod and the Python environment.

.DESCRIPTION
Keeps config.json, your game logs, saved plans, the Ollama model, saved games
and the firewall rule unless a switch says otherwise.

.PARAMETER RemoveData
Also delete the game logs, debug files, saved plans and config.json.bak.

.PARAMETER RemoveFirewallRule
Also remove the debug port firewall rule. Needs an administrator PowerShell.
The game's debug port stays open to your network without it.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [switch]$RemoveData,
    [switch]$RemoveFirewallRule
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$modTarget = Join-Path $env:LOCALAPPDATA "Firaxis Games\Sid Meier's Civilization VII\Mods\ollama-opponent"
$venv = Join-Path $root '.venv'
$ruleName = 'Block Civ7 debug ports'

if (Get-Process -Name 'Civ7_*' -ErrorAction SilentlyContinue) {
    throw 'Close Civilization VII first.'
}
$helpers = Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith("$venv\", [StringComparison]::OrdinalIgnoreCase) }
if ($helpers) {
    throw "Close the helper program first (process id $($helpers.Id -join ', '))."
}

# ------------------------------------------------ mod
if (-not (Test-Path -LiteralPath $modTarget)) {
    Write-Host 'The game mod is not installed.'
} else {
    $info = Join-Path $modTarget 'ollama-opponent.modinfo'
    $ours = (-not (Get-Item -LiteralPath $modTarget -Force).LinkType) -and (Test-Path -LiteralPath $info) -and
        ((Get-Content -LiteralPath $info -Raw) -match '<Mod\s+id="ollama-opponent"')
    if (-not $ours) {
        Write-Warning "$modTarget is not a copy of this mod (or is a link). Left as it is."
    } elseif ($PSCmdlet.ShouldProcess($modTarget, 'Remove the game mod')) {
        Remove-Item -LiteralPath $modTarget -Recurse -Force
        Write-Host 'Removed the game mod.'
    }
}

# ------------------------------------------------ Python environment
if ((Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg')) -and
    $PSCmdlet.ShouldProcess($venv, 'Remove the Python environment')) {
    Remove-Item -LiteralPath $venv -Recurse -Force
    Write-Host 'Removed the Python environment.'
}

# ------------------------------------------------ data
if ($RemoveData) {
    $logDir = 'logs'
    $stateDir = 'state'
    $configPath = Join-Path $root 'config.json'
    if (Test-Path -LiteralPath $configPath) {
        $logging = (Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json).logging
        if ($logging.dir) { $logDir = $logging.dir }
        if ($logging.state_dir) { $stateDir = $logging.state_dir }
    }
    # Only files the helper writes: these folders are configurable and may hold other things.
    # The history file shares the plan's stem, so it is covered by the plan pattern above;
    # the second state pattern catches a history file left behind when the plan is gone.
    $targets = @(
        @{ Folder = $logDir; Pattern = '^ollama-\d+-\d{8}-\d{6}(\.log|-debug\.jsonl)$' },
        @{ Folder = $stateDir; Pattern = '-seat\d+\.(json|tmp)$' },
        @{ Folder = $stateDir; Pattern = '-seat\d+\.history\.json$' })
    foreach ($target in $targets) {
        $folder = $target.Folder
        if (-not [IO.Path]::IsPathRooted($folder)) { $folder = Join-Path $root $folder }
        if (-not (Test-Path -LiteralPath $folder)) { continue }
        Get-ChildItem -LiteralPath $folder -File | Where-Object { $_.Name -match $target.Pattern } | ForEach-Object {
            if ($PSCmdlet.ShouldProcess($_.FullName, 'Delete')) { Remove-Item -LiteralPath $_.FullName -Force }
        }
        if (-not (Get-ChildItem -LiteralPath $folder -Force) -and $PSCmdlet.ShouldProcess($folder, 'Remove empty folder')) {
            Remove-Item -LiteralPath $folder -Force
        }
    }
    $backup = Join-Path $root 'config.json.bak'
    if ((Test-Path -LiteralPath $backup) -and $PSCmdlet.ShouldProcess($backup, 'Delete')) {
        Remove-Item -LiteralPath $backup -Force
    }
    if (-not $WhatIfPreference) { Write-Host 'Removed game logs and saved plans.' }
}

# ------------------------------------------------ firewall
if (Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue) {
    if (-not $RemoveFirewallRule) {
        Write-Host "Kept the firewall rule '$ruleName': it protects the game even without this mod."
    } elseif (([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
            [Security.Principal.WindowsBuiltInRole]::Administrator)) {
        if ($PSCmdlet.ShouldProcess($ruleName, 'Remove firewall rule')) {
            Remove-NetFirewallRule -DisplayName $ruleName
            Write-Host 'Removed the firewall rule.'
        }
    } else {
        Write-Warning "Removing the firewall rule needs an administrator PowerShell: Remove-NetFirewallRule -DisplayName `"$ruleName`""
    }
}

if (-not $WhatIfPreference) {
    Write-Host ''
    Write-Host 'Uninstalled. Your saved games, config.json and the Ollama model are untouched.'
    Write-Host 'To delete the model too: ollama rm <model name>. Then you can delete this folder.'
}
