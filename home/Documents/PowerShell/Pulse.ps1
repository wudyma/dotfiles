# Starship's PowerShell integration preserves $? and LASTEXITCODE and owns Enter.
$PulseHome = Join-Path $env:USERPROFILE '.config'
$PulseDefault = Join-Path $PulseHome 'starship.toml'
$PulseNarrow = Join-Path $PulseHome 'starship/pulse-narrow.toml'
$PulseMedium = Join-Path $PulseHome 'starship/pulse-medium.toml'
$PulseMediumSession = Join-Path $PulseHome 'starship/pulse-medium-session.toml'
$PulseSession = Join-Path $PulseHome 'starship/pulse-session.toml'
if (!$env:STARSHIP_CONFIG -or $env:STARSHIP_CONFIG -in @($PulseDefault, $PulseNarrow, $PulseMedium, $PulseMediumSession, $PulseSession)) {
    $env:STARSHIP_CONFIG = $PulseDefault
}
if (!(Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue)) { return }
Invoke-Expression (& starship init powershell | Out-String)
if ($env:STARSHIP_CONFIG -ne $PulseDefault -or !(Test-Path -LiteralPath $PulseDefault)) { return }

# Rex can connect to a Windows host without any SSH environment variables.
$env:PULSE_HOST = if ($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK -or
    $env:SSH_CONNECTION -or $env:SSH_CLIENT -or $env:SSH_TTY) { '◆' } else { $null }

function Update-PulseLayout([string]$CommandLine, [int]$Columns, [int]$Rows) {
    $interactive = $CommandLine -match '^\s*(nvim|vi|vim|lazygit|cmg|yazi|claude|claude-yolo|c|codex)(\.exe)?(\s|$)' -and
        $CommandLine -notmatch '^\s*(codex(\.exe)?\s+(exec|e|review)|(c|claude|claude-yolo)(\.exe)?\s+(-p|--print)|nvim(\.exe)?\s+--headless)(\s|$)'
    $env:PULSE_GAP = if ($CommandLine -and !$interactive -and $Rows -ge 20) { "`n" } else { $null }
    $medium = if ($interactive) { $PulseMediumSession } else { $PulseMedium }
    $env:STARSHIP_CONFIG = if ($Columns -gt 0 -and $Columns -lt 72 -and (Test-Path -LiteralPath $PulseNarrow)) {
        $PulseNarrow
    } elseif ($Columns -ge 72 -and $Columns -lt 100 -and (Test-Path -LiteralPath $medium)) {
        $medium
    } elseif ($interactive -and (Test-Path -LiteralPath $PulseSession)) {
        $PulseSession
    } else {
        $PulseDefault
    }
}

function Invoke-Starship-PreCommand {
    $size = $Host.UI.RawUI.WindowSize
    Update-PulseLayout (Get-History -Count 1).CommandLine $size.Width $size.Height
}

function Invoke-Starship-TransientFunction {
    $leaf = if ($PWD.Path -eq $HOME) { '~' } else { Split-Path -Leaf $PWD.Path }
    $prefix = if ($env:PULSE_HOST) { '@' + [Environment]::MachineName.Split('.')[0] + ' ' }
    "$PulseHistoryColor$prefix$leaf ${PulseLineColor}› `e[0m"
}

if (Get-Command Enable-TransientPrompt -ErrorAction SilentlyContinue) { Enable-TransientPrompt }
