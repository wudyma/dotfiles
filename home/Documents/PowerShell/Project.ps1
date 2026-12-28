# Only remove bins that the resolver added. Keep manual environments and any
# paths that other tools added after activation.
function Clear-DotfilesProject {
    if ($env:DOT_PROJECT_PATH) {
        $separator = [IO.Path]::PathSeparator
        $paths = [Collections.Generic.List[string]]::new($env:PATH.Split($separator))
        foreach ($bin in $env:DOT_PROJECT_PATH.Split($separator)) { [void]$paths.Remove($bin) }
        $env:PATH = $paths -join $separator
    }
    if ($env:DOT_PROJECT_VENV -and $env:VIRTUAL_ENV -ceq $env:DOT_PROJECT_VENV) {
        $env:VIRTUAL_ENV = $null
    }
    $env:DOT_PROJECT_PATH = $env:DOT_PROJECT_VENV = $env:PULSE_PROJECT = $null
}

# A nested shell may inherit project-local binaries ahead of the real Neovim.
$script:projectNvim = $null
function project-env([ValidateSet('trust', 'untrust')][string]$Action) {
    $previousExitCode = $global:LASTEXITCODE
    try {
        $directory = if ($PWD.Provider.Name -eq 'FileSystem') { $PWD.ProviderPath } else { $HOME }
        # project.lua stops before scanning HOME. Still run detach for nested
        # shells and when leaving a project, and always honor explicit actions.
        if (!$Action -and $directory -ceq $HOME -and !$env:DOT_PROJECT_PATH -and
            !$env:DOT_PROJECT_VENV -and !$env:PULSE_PROJECT) { return }
        Clear-DotfilesProject
        if (!$script:projectNvim) {
            $script:projectNvim = Get-Command nvim -CommandType Application,Function -ErrorAction Stop |
                Select-Object -First 1
        }
        $lines = & $script:projectNvim -l "$HOME/.config/project-env/shell.lua" $directory $Action
        if ($LASTEXITCODE -ne 0) {
            if ($Action) { throw "project-env $Action failed" }
            return
        }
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
