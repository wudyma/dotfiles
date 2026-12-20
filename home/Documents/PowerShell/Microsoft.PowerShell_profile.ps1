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
if (Get-Command zoxide -ErrorAction SilentlyContinue) {
    # Let Starship own prompt. Track directory changes even when fzf changes
    # location without accepting the current command line.
    Invoke-Expression (& zoxide init powershell --hook none | Out-String)
    if (!$global:DotfilesZoxideHook) {
        $global:DotfilesZoxideHook = [EventHandler[System.Management.Automation.LocationChangedEventArgs]]{
            param($sender, $change)
            if ($change.NewPath.Provider.Name -ne 'FileSystem') { return }
            $previousExitCode = $global:LASTEXITCODE
            try { zoxide add -- $change.NewPath.ProviderPath }
            finally { $global:LASTEXITCODE = $previousExitCode }
        }
        $ExecutionContext.InvokeCommand.LocationChangedAction = [Delegate]::Combine(
            $ExecutionContext.InvokeCommand.LocationChangedAction, $global:DotfilesZoxideHook)
    }
}
if (Get-Command starship -ErrorAction SilentlyContinue) {
    . (Join-Path $PSScriptRoot 'Pulse.ps1')
}
