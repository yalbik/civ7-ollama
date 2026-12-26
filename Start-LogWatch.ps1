<#
.SYNOPSIS
Tails the latest game log from the bridge.

.DESCRIPTION
Finds the most recently modified ollama-<seat>-*.log file in the logs folder
and streams it, so the model's thinking and actions appear as they happen.
The debug JSONL siblings are skipped. Run it in its own window while playing.

Lines are colourised on display only (turn dividers bold, thinking dimmed,
warnings red, actions and stats in their own colours); the log file itself
stays plain text. Pass -NoColor to print the file verbatim instead.

.PARAMETER LogDir
Folder holding the log files (default: logs in the project folder).

.PARAMETER Tail
Number of existing lines to show before following new ones (default: 50).

.PARAMETER Seat
Only watch logs for this seat (default: 1, the default seat from
config.json). Pass -1 to watch the newest log for any seat.

.PARAMETER NoColor
Print the log file verbatim instead of colourising it for display.

.EXAMPLE
.\Start-LogWatch.ps1

.EXAMPLE
.\Start-LogWatch.ps1 -NoColor

.EXAMPLE
.\Start-LogWatch.ps1 -Tail 20 -Seat 1
#>
[CmdletBinding()]
param(
    [string]$LogDir = '',
    [int]$Tail = 50,
    [int]$Seat = 1,
    [switch]$NoColor
)

$ErrorActionPreference = 'Stop'
if (-not $LogDir) { $LogDir = Join-Path $PSScriptRoot 'logs' }
$pattern = if ($Seat -ge 0) { "ollama-$Seat-*.log" } else { 'ollama-*.log' }
$latest = Get-ChildItem -LiteralPath $LogDir -Filter $pattern -File -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $latest) {
    throw "No log matching $pattern in $LogDir yet. Start the bridge and play a turn first."
}
Write-Host "Watching $($latest.FullName) (last $Tail lines, then live)..." -ForegroundColor Cyan

# Display-only colour for the tail: the log file itself stays plain text.
# Turn dividers and the header stand out; thinking is dimmed so the human
# skims past it; actions, warnings and stats get their own quiet colours.
function Write-LogLine([string]$line) {
    if ($NoColor) { Write-Host $line; return }
    switch -Regex ($line) {
        '^=+$'                 { Write-Host $line -ForegroundColor DarkGray; return }
        '^Turn \d+ -'          { Write-Host $line -ForegroundColor Yellow; return }
        '^\s+Thinking:$'       { Write-Host $line -ForegroundColor Magenta; return }
        '^\s{4}\S'             { Write-Host $line -ForegroundColor DarkGray; return }
        'WARNING:'             { Write-Host $line -ForegroundColor Red; return }
        '^\s+Did:'             { Write-Host $line -ForegroundColor Green; return }
        '^\s+Says:'            { Write-Host $line -ForegroundColor Cyan; return }
        '^\s+Turn stats:|^  (elapsed|generated|prefill|context|session total):' {
            Write-Host $line -ForegroundColor DarkCyan; return }
        default                { Write-Host $line }
    }
}

if ($NoColor) {
    Get-Content -LiteralPath $latest.FullName -Wait -Tail $Tail
    return
}

# Print the existing tail, then keep reading until the file grows past
# what was seen, so new lines arrive as they are written. A partially
# written line is held back until its newline lands.
$seen = 0
$pending = ''
$firstRead = $true
try {
    while ($true) {
        $raw = Get-Content -LiteralPath $latest.FullName -Raw -ErrorAction Stop
        if ($null -eq $raw) { $raw = '' }
        if ($raw.Length -gt $seen) {
            $pending += $raw.Substring($seen)
            $seen = $raw.Length
            $parts = $pending -split "`r?`n"
            $pending = $parts[-1]  # last segment may be a partial line
            if ($parts.Count -gt 1) {
                $new = $parts[0..($parts.Count - 2)]
                if ($firstRead) {
                    $firstRead = $false
                    $new = @($new | Select-Object -Last $Tail)
                }
                foreach ($line in $new) { Write-LogLine $line }
            }
        }
        Start-Sleep -Milliseconds 250
    }
} catch {
    # Ctrl+C stops the loop; a vanished file is the only other way out.
}
