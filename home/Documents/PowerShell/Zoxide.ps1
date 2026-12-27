if (!${function:Find-DotfilesTool}) { . "$PSScriptRoot/Startup.ps1" }
$zoxideCommand = Find-DotfilesTool zoxide
if ($zoxideCommand) {
    # Let Starship own prompt. Track directory changes even when fzf changes
    # location without accepting the current command line.
    $zoxideInit = Get-DotfilesInit $zoxideCommand @('init', 'powershell', '--hook', 'none')
    if (!$zoxideInit) { return }
    Invoke-Expression $zoxideInit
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
