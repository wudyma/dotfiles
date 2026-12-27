function project-env([ValidateSet('trust', 'untrust')][string]$Action) {
    $previousExitCode = $global:LASTEXITCODE
    try {
        $directory = if ($PWD.Provider.Name -eq 'FileSystem') { $PWD.ProviderPath } else { $HOME }
        # project.lua stops before scanning HOME. Still run detach for nested
        # shells and when leaving a project, and always honor explicit actions.
        if (!$Action -and $directory -ceq $HOME -and !$env:DOT_PROJECT_PATH -and
            !$env:DOT_PROJECT_VENV -and !$env:PULSE_PROJECT) { return }
        $lines = & nvim -l "$HOME/.config/project-env/shell.lua" $directory $Action
        if ($LASTEXITCODE -ne 0) { return }
        foreach ($line in $lines) {
            $key, $value = $line -split '=', 2
            if ($key -in 'PATH', 'VIRTUAL_ENV', 'DOT_PROJECT_VENV', 'DOT_PROJECT_PATH', 'PULSE_PROJECT') {
                if (!$value) { $value = $null }
                [Environment]::SetEnvironmentVariable($key, $value, 'Process')
            }
        }
    } finally { $global:LASTEXITCODE = $previousExitCode }
}

if (!$global:DotfilesProjectHook) {
    $global:DotfilesProjectHook = [EventHandler[System.Management.Automation.LocationChangedEventArgs]]{
        project-env
    }
    $ExecutionContext.InvokeCommand.LocationChangedAction = [Delegate]::Combine(
        $ExecutionContext.InvokeCommand.LocationChangedAction, $global:DotfilesProjectHook)
}
project-env
