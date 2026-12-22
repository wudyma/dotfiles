# Keep child processes (including AI shell commands) free of interactive hooks.
$shellArguments = [Environment]::GetCommandLineArgs()
if ($shellArguments -match '^-(NonInteractive|NonI)$' -or
    ($shellArguments -notcontains '-NoExit' -and $shellArguments -match '^-(Command|c|EncodedCommand|File|f)$')) {
    return
}

& (Join-Path $PSScriptRoot 'Path.ps1')
$localProfile = Join-Path $PSScriptRoot 'Profile.local.ps1'
if (Test-Path -LiteralPath $localProfile -PathType Leaf) { . $localProfile }

. (Join-Path $PSScriptRoot 'Shortcuts.ps1')
. (Join-Path $PSScriptRoot 'KeyBindings.ps1')
$colorsFile = Join-Path $PSScriptRoot 'Colors.ps1'
if (Test-Path -LiteralPath $colorsFile -PathType Leaf) { . $colorsFile }
$zoxideFile = Join-Path $PSScriptRoot 'Zoxide.ps1'
if (Test-Path -LiteralPath $zoxideFile -PathType Leaf) { . $zoxideFile }
if ((Get-Command nvim -CommandType Application -ErrorAction SilentlyContinue) -and
    (Test-Path -LiteralPath (Join-Path $HOME '.config/project-env/shell.lua'))) {
    . (Join-Path $PSScriptRoot 'Project.ps1')
}
if (Get-Command starship -ErrorAction SilentlyContinue) {
    . (Join-Path $PSScriptRoot 'Pulse.ps1')
}
