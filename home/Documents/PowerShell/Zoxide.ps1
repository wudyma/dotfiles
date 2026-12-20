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
