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

function Test-PulseRemoteSession {
    if ($env:SSH_CONNECTION -or $env:SSH_CLIENT -or $env:SSH_TTY) { return $true }
    if (!$env:REX_BLOCK -and $env:TERM_PROGRAM -ne 'rex') { return $false }
    if ($env:PULSE_REX_REMOTE -in '0','1') { return $env:PULSE_REX_REMOTE -eq '1' }
    if (!$env:REX_BLOCK) { return $false }

    # A Rex block identifies a pane, not its location. Query only its attached apps.
    $savedExitCode = $global:LASTEXITCODE
    try {
        $json = rex --autostart=false --timeout 300ms client ls -s $env:REX_BLOCK --json 2>$null
        if ($LASTEXITCODE -ne 0 -or !$json) { return $false }
        $clients = ($json | ConvertFrom-Json -ErrorAction Stop).clients
        $remote = $false
        foreach ($client in $clients) {
            if ($client.info.kind -ne 'app' -or $client.connection_state -eq 'lost') { continue }
            $transport = $client.principal.transport
            if ($transport -in 'tailscale','pairing' -or
                ($transport -eq 'tcp' -and $client.principal.remote_addr -notmatch '^(127\.|\[::1\]|localhost:)') -or
                ($IsWindows -and $client.info.platform -in 'macos','ios','linux','freebsd')) {
                $remote = $true
            } elseif ($transport -in 'named_pipe','unix','tcp') {
                return $false
            }
        }
        return $remote
    } catch {
        # No reachable Rex server or an older CLI. Keep the local prompt usable.
        return $false
    } finally {
        $global:LASTEXITCODE = $savedExitCode
    }
}

$env:PULSE_HOST = if (Test-PulseRemoteSession) { '◆' } else { $null }
# Pair the transient prompt on Enter with the next prompt. Let Rex choose the shape.
$script:PulseCursorSaved = $false
$PulseRexCursor = ($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK -or $env:TERM -eq 'xterm-rex') -and
    !$env:TMUX -and !$env:STY -and !$env:ZELLIJ -and !$env:NVIM -and $env:TERM -notmatch '^(screen|tmux)' -and
    $Host.UI.SupportsVirtualTerminal -and ![Console]::IsOutputRedirected

function Update-PulseLayout([string]$CommandLine, [int]$Columns, [int]$Rows) {
    $interactive = $CommandLine -match '^\s*(nvim|vi|vim|lazygit|cmg|yazi|claude|claude-yolo|c|codex|pi|dsh-tui|dst)(\.exe)?(\s|$)' -and
        $CommandLine -notmatch '^\s*(codex(\.exe)?\s+(exec|e|review)|(c|claude|claude-yolo|pi)(\.exe)?\s+(-p|--print)|(dsh-tui|dst)(\.exe)?\s+(run|cli|-p)|nvim(\.exe)?\s+--headless)(\s|$)'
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
    if ($script:PulseCursorSaved) {
        $script:PulseCursorSaved = $false
        [Console]::Write("`e[?12;25r")
    }
    $size = $Host.UI.RawUI.WindowSize
    Update-PulseLayout (Get-History -Count 1).CommandLine $size.Width $size.Height
}

function Invoke-Starship-TransientFunction {
    if ($PulseRexCursor) {
        $script:PulseCursorSaved = $true
        [Console]::Write("`e[?12;25s")
    }
    $leaf = if ($PWD.Path -eq $HOME) { '~' } else { Split-Path -Leaf $PWD.Path }
    $prefix = if ($env:PULSE_HOST) { '@' + [Environment]::MachineName.Split('.')[0] + ' ' }
    "$PulseHistoryColor$prefix$leaf ${PulseLineColor}› `e[0m"
}

if (Get-Command Enable-TransientPrompt -ErrorAction SilentlyContinue) { Enable-TransientPrompt }
