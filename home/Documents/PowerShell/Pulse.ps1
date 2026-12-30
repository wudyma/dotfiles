# Starship's PowerShell integration preserves $? and LASTEXITCODE and owns Enter.
if (!${function:Find-DotfilesTool}) { . "$PSScriptRoot/Startup.ps1" }
$pulseCommand = Find-DotfilesTool starship
if (!$pulseCommand) { return }
$PulseHome = [IO.Path]::Combine($env:USERPROFILE, '.config')
$PulseDefault = [IO.Path]::Combine($PulseHome, 'starship.toml')
$PulseNarrow = [IO.Path]::Combine($PulseHome, 'starship', 'pulse-narrow.toml')
$PulseMedium = [IO.Path]::Combine($PulseHome, 'starship', 'pulse-medium.toml')
$PulseMediumSession = [IO.Path]::Combine($PulseHome, 'starship', 'pulse-medium-session.toml')
$PulseSession = [IO.Path]::Combine($PulseHome, 'starship', 'pulse-session.toml')
if (!$env:STARSHIP_CONFIG -or $env:STARSHIP_CONFIG -in @($PulseDefault, $PulseNarrow, $PulseMedium, $PulseMediumSession, $PulseSession)) {
    $env:STARSHIP_CONFIG = $PulseDefault
}
if (!(Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue)) { return }
$pulseInit = Get-DotfilesInit $pulseCommand @('init', 'powershell', '--print-full-init')
if (!$pulseInit) { return }
Invoke-Expression $pulseInit
if ($env:STARSHIP_CONFIG -ne $PulseDefault -or ![IO.File]::Exists($PulseDefault)) { return }

# Rex can connect to a Windows host without any SSH environment variables.
$env:PULSE_HOST = if ($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK -or
    $env:SSH_CONNECTION -or $env:SSH_CLIENT -or $env:SSH_TTY) { '◆' } else { $null }

function Update-PulseLayout([string]$CommandLine, [int]$Columns, [int]$Rows) {
    $interactive = $CommandLine -match '^\s*(nvim|vi|vim|lazygit|cmg|yazi|claude|claude-yolo|c|codex)(\.exe)?(\s|$)' -and
        $CommandLine -notmatch '^\s*(codex(\.exe)?\s+(exec|e|review)|(c|claude|claude-yolo)(\.exe)?\s+(-p|--print)|nvim(\.exe)?\s+--headless)(\s|$)'
    $env:PULSE_GAP = if ($CommandLine -and !$interactive -and $Rows -ge 20) { "`n" } else { $null }
    $medium = if ($interactive) { $PulseMediumSession } else { $PulseMedium }
    $env:STARSHIP_CONFIG = if ($Columns -gt 0 -and $Columns -lt 72 -and [IO.File]::Exists($PulseNarrow)) {
        $PulseNarrow
    } elseif ($Columns -ge 72 -and $Columns -lt 100 -and [IO.File]::Exists($medium)) {
        $medium
    } elseif ($interactive -and [IO.File]::Exists($PulseSession)) {
        $PulseSession
    } else {
        $PulseDefault
    }
}

function Invoke-Starship-PreCommand {
    # Restore the Rex bar after a TUI has finished resetting the terminal.
    if (($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK -or $env:TERM -eq 'xterm-rex') -and
        ![Console]::IsOutputRedirected) {
        [Console]::Write("`e[5 q")
    }
    $size = $Host.UI.RawUI.WindowSize
    Update-PulseLayout (Get-History -Count 1).CommandLine $size.Width $size.Height
}

function Invoke-Starship-TransientFunction {
    $leaf = if ($PWD.Path -eq $HOME) { '~' } else { Split-Path -Leaf $PWD.Path }
    $prefix = if ($env:PULSE_HOST) { '@' + [Environment]::MachineName.Split('.')[0] + ' ' }
    "$PulseHistoryColor$prefix$leaf ${PulseLineColor}› `e[0m"
}

if (Get-Command Enable-TransientPrompt -ErrorAction SilentlyContinue) { Enable-TransientPrompt }
