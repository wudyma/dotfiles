# Starship's PowerShell integration preserves $? and LASTEXITCODE and owns Enter.
$PulseHome = Join-Path $env:USERPROFILE '.config'
$PulseDefault = Join-Path $PulseHome 'starship.toml'
$PulseNarrow = Join-Path $PulseHome 'starship/pulse-narrow.toml'
$PulseSession = Join-Path $PulseHome 'starship/pulse-session.toml'
if (!$env:STARSHIP_CONFIG -or $env:STARSHIP_CONFIG -in @($PulseDefault, $PulseNarrow, $PulseSession)) {
    $env:STARSHIP_CONFIG = $PulseDefault
}
if (!(Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue)) { return }
Invoke-Expression (& starship init powershell | Out-String)
if ($env:STARSHIP_CONFIG -ne $PulseDefault -or !(Test-Path -LiteralPath $PulseDefault)) { return }

# Rex can connect to a Windows host without any SSH environment variables.
$env:PULSE_HOST = if ($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK -or
    $env:SSH_CONNECTION -or $env:SSH_CLIENT -or $env:SSH_TTY) { '◆' } else { $null }

function Update-PulseLayout([string]$CommandLine, [int]$Columns, [int]$Rows) {
    $interactive = $CommandLine -match '^\s*(nvim|vi|vim|lazygit|cmg|yazi|claude|c|codex)(\.exe)?(\s|$)' -and
        $CommandLine -notmatch '^\s*(codex(\.exe)?\s+(exec|e|review)|(c|claude)(\.exe)?\s+(-p|--print)|nvim(\.exe)?\s+--headless)(\s|$)'
    $env:PULSE_GAP = if ($CommandLine -and !$interactive -and $Rows -ge 20) { "`n" } else { $null }
    $env:STARSHIP_CONFIG = if ($Columns -gt 0 -and $Columns -lt 72 -and (Test-Path -LiteralPath $PulseNarrow)) {
        $PulseNarrow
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
    "`e[38;2;137;158;180m$prefix$leaf `e[38;2;97;140;168m› `e[0m"
}

if (Get-Command Enable-TransientPrompt -ErrorAction SilentlyContinue) { Enable-TransientPrompt }
