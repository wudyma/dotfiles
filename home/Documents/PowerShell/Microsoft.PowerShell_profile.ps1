# Keep child processes (including AI shell commands) free of interactive hooks.
$shellArguments = [Environment]::GetCommandLineArgs()
if ($shellArguments -match '^-(NonInteractive|NonI)$' -or
    ($shellArguments -notcontains '-NoExit' -and $shellArguments -match '^-(Command|c|EncodedCommand|File|f)$')) {
    return
}

if ($env:TERM_PROGRAM -eq 'rex' -or $env:REX_BLOCK) {
    & "$PSScriptRoot/Path.ps1"
}
$localProfile = "$PSScriptRoot/Profile.local.ps1"
if ([IO.File]::Exists($localProfile)) { . $localProfile }

. "$PSScriptRoot/Shortcuts.ps1"
. "$PSScriptRoot/KeyBindings.ps1"
if ([IO.File]::Exists("$PSScriptRoot/Colors.ps1")) { . "$PSScriptRoot/Colors.ps1" }
if ('zoxide' -notin $dotfilesDisabled -and [IO.File]::Exists("$PSScriptRoot/Zoxide.ps1")) { . "$PSScriptRoot/Zoxide.ps1" }
if ('project-env' -notin $dotfilesDisabled -and $dotfilesNvim -and
    [IO.File]::Exists("$PSScriptRoot/Project.ps1") -and [IO.File]::Exists("$HOME/.config/project-env/shell.lua")) {
    . "$PSScriptRoot/Project.ps1"
}
if ('starship' -notin $dotfilesDisabled) { . "$PSScriptRoot/Pulse.ps1" }
