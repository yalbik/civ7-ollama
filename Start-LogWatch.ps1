<#
.SYNOPSIS
Tails the latest game log from the bridge.

.DESCRIPTION
Finds the most recently modified ollama-<seat>-*.log file in the logs folder
and streams it, so the model's thinking and actions appear as they happen.
The debug JSONL siblings are skipped. Run it in its own window while playing.

.PARAMETER LogDir
Folder holding the log files (default: logs in the project folder).

.PARAMETER Tail
Number of existing lines to show before following new ones (default: 50).

.PARAMETER Seat
Only watch logs for this seat (default: 1, the default seat from
config.json). Pass -1 to watch the newest log for any seat.

.EXAMPLE
.\Start-LogWatch.ps1

.EXAMPLE
.\Start-LogWatch.ps1 -Tail 20 -Seat 1
#>
[CmdletBinding()]
param(
    [string]$LogDir = '',
    [int]$Tail = 50,
    [int]$Seat = 1
)

$ErrorActionPreference = 'Stop'
if (-not $LogDir) { $LogDir = Join-Path $PSScriptRoot 'logs' }
$pattern = if ($Seat -ge 0) { "ollama-$Seat-*.log" } else { 'ollama-*.log' }
$latest = Get-ChildItem -LiteralPath $LogDir -Filter $pattern -File -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $latest) {
    throw "No log matching $pattern in $LogDir yet. Start the bridge and play a turn first."
}
Write-Host "Watching $($latest.FullName) (last $Tail lines, then live)..."
Get-Content -LiteralPath $latest.FullName -Wait -Tail $Tail
