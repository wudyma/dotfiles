# Loaded by tests/test_windows.ps1 with a temporary profile.
# Render a real withdrawal and check that the command rechecks local edits.
if (Get-Command chezmoi -CommandType Application -ErrorAction SilentlyContinue) {
    & {
        $destination = Join-Path $testRoot 'withdraw test'
        $config = Join-Path $testRoot 'withdraw.toml'
        $batch = Join-Path $testRoot 'withdraw.cmd'
        New-Item -ItemType Directory -Path $destination | Out-Null
        New-Item -ItemType File -Path $config | Out-Null
        $options = @('--source', $DotfilesDir, '--destination', $destination,
            '--config', $config, '--persistent-state', (Join-Path $testRoot 'withdraw.boltdb'),
            '--cache', (Join-Path $testRoot 'withdraw-cache'), '--no-pager', '--no-tty')
        $saved = @{}
        foreach ($name in 'DOTFILES_SKIP_PDFJS','DOTFILES_WITHDRAW','CHEZMOI_DEST_DIR','PSExecutionPolicyPreference') {
            $saved[$name] = [Environment]::GetEnvironmentVariable($name)
        }
        try {
            $env:DOTFILES_SKIP_PDFJS = '1'
            chezmoi @options apply --include=dirs,files "$destination/.pi" "$destination/.codex"
            Assert (!$LASTEXITCODE) 'failed to deploy withdrawal fixture'
            $template = '{{ $_ := set .chezmoi `os` `windows` }}{{ includeTemplate `.chezmoiscripts/run_after_withdraw.cmd.tmpl` (set . `disabledTools` (list `pi` `codex`)) }}'
            $lines = chezmoi @options execute-template $template
            Assert (!$LASTEXITCODE -and $lines[-1] -match 'Pulse.json' -and $lines[-1] -match 'Pulse.tmTheme') 'incomplete withdrawal plan'
            $lines | Set-Content -LiteralPath $batch -Encoding utf8NoBOM
            $edited = Join-Path $destination '.codex/themes/Pulse.tmTheme'
            Add-Content -LiteralPath $edited -Value 'local edit'
            $env:CHEZMOI_DEST_DIR = $destination
            if ($IsWindows) {
                $env:PSExecutionPolicyPreference = 'Restricted'
                & $batch
            } else {
                # Exercise the same command arguments without a native cmd.exe.
                $env:DOTFILES_WITHDRAW = $batch
                $segments = foreach ($line in $lines) {
                    if ($line -match '^\s+"([^"]*)"(?: \^)?$') { $Matches[1] }
                }
                & (Get-Process -Id $PID).Path -NoProfile -NonInteractive -Command @segments
            }
            Assert (!$LASTEXITCODE) 'withdrawal command failed'
            Assert (Test-Path -LiteralPath $edited) 'withdrew a locally edited file'
            Assert (!(Test-Path -LiteralPath "$destination/.pi")) 'unchanged theme was left behind'
            Assert (Test-Path "$destination/.local/state/dotfiles/disabled-*/.pi/agent/themes/Pulse.json") 'missing theme backup'
        } finally {
            foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name, $saved[$name]) }
        }
    }
}
