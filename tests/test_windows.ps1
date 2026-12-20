# Dependency-free tests; run with pwsh -NoProfile -File tests/test_windows.ps1.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../install/install.ps1')
$testRoot = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles test ' + [guid]::NewGuid())
$originalUserProfile = $env:USERPROFILE
New-Item -ItemType Directory -Path $testRoot | Out-Null
function Assert($condition, $message) { if (-not $condition) { throw $message } }
try {
    Register-Failure 'simulated package failure'
    $DryRun = $true
    $failed = $false
    try { Write-PostInstall } catch { $failed = $true }
    Assert $failed 'partial installation reported success'
    $script:InstallFailures.Clear()
    $env:USERPROFILE = Join-Path $testRoot 'fresh profile'
    Main
    Assert (-not (Test-Path -LiteralPath $env:USERPROFILE)) 'full dry run created profile files'

    $LinksOnly = $true
    $preview = Main 6>&1 | Out-String
    Assert ($preview -notmatch 'winget install|PSGallery') 'links-only installs tools'
    $manifest = Get-Content -Raw (Join-Path $PSScriptRoot '../install/packages/winget.json') | ConvertFrom-Json
    $packages = $manifest.core + $manifest.development + $manifest.utilities
    foreach ($id in 'Microsoft.WindowsTerminal','Microsoft.PowerShell','OpenAI.Codex','Anthropic.ClaudeCode',
                    'astral-sh.uv','Oven-sh.Bun','junegunn.fzf','Starship.Starship','dandavison.delta') {
        Assert ($id -in $packages) "missing package $id"
    }
    Assert (($packages | Sort-Object -Unique).Count -eq $packages.Count) 'duplicate package'

    $profileDir = Join-Path $PSScriptRoot '../home/Documents/PowerShell'
    $managedDir = Join-Path $env:USERPROFILE 'Documents/PowerShell'
    $redirected = Join-Path $testRoot 'OneDrive/Documents/PowerShell/Microsoft.PowerShell_profile.ps1'
    Connect-PowerShellProfile $redirected
    Assert (!(Test-Path $redirected)) 'redirect created when PowerShell disabled'
    New-Item -ItemType Directory -Path $managedDir -Force | Out-Null
    Set-Content (Join-Path $managedDir 'Microsoft.PowerShell_profile.ps1') '$script:Loaded = $true'
    Connect-PowerShellProfile $redirected
    . $redirected
    Assert $script:Loaded 'redirected profile not loaded'
    Set-Content $redirected '# personal'
    Connect-PowerShellProfile $redirected -WarningAction SilentlyContinue
    Assert ((Get-Content $redirected) -eq '# personal') 'overwrote personal profile'

    & {
        $file = Join-Path $env:USERPROFILE '.config/chezmoi/chezmoi.toml'
        function chezmoi {
            $global:LASTEXITCODE = 0
            if ($args[0] -eq 'source-path') { Join-Path $DotfilesDir 'home' } else { $file }
        }
        function delta {}
        Initialize-ChezmoiConfig
        $settings = Get-Content -Raw $file
        Assert ($settings -match 'sourceDir =' -and $settings -match 'command = "nvim"' -and
                $settings -match 'pager = "delta"') 'missing chezmoi defaults'
        Set-Content $file '# keep'
        Initialize-ChezmoiConfig
        Assert ((Get-Content $file) -eq '# keep') 'replaced existing chezmoi config'
    }

    & {
        function eza { $script:EzaArguments = @($args) }
        function git { $script:GitArguments = @($args) }
        function chezmoi {
            $script:CmArguments = @($args)
            $global:LASTEXITCODE = 0
            if ($args[0] -eq 'git') { 'repo with spaces' }
        }
        function lazygit { $script:LazyArguments = @($args) }
        function ghq { 'unused' }
        function fzf { $null }
        function fd {}
        function Get-Module { $null }
        function Set-PSReadLineOption {}
        $script:Chords = @()
        function Set-PSReadLineKeyHandler($Chord) { $script:Chords += $Chord }
        . (Join-Path $profileDir 'Shortcuts.ps1')
        . (Join-Path $profileDir 'KeyBindings.ps1')
        eza_ll '--all' 'directory with spaces'
        Assert ($script:EzaArguments[-2] -eq '--all') 'eza option was discarded'
        Assert ($script:EzaArguments[-1] -eq 'directory with spaces') 'eza path was split or discarded'
        ga 'file with spaces'
        Assert (($script:GitArguments -join '|') -eq 'add|file with spaces') 'git arguments changed'
        Assert ((Get-Alias gc).Definition -eq 'Get-Content') 'overrode gc'
        cm tools
        Assert ($script:CmArguments[0] -eq 'execute-template') 'cm tools missing'
        cm diff 'some file'
        Assert (($script:CmArguments -join '|') -eq 'diff|some file') 'cm arguments changed'
        cmg '--debug'
        Assert (($script:LazyArguments -join '|') -eq '-p|repo with spaces|--debug') 'cmg path changed'
        foreach ($key in 'Ctrl+f','Ctrl+d','Alt+c','RightArrow') {
            Assert ($key -in $script:Chords) "missing binding $key"
        }
        $previousLocation = Get-Location
        Select-DotfilesProject
        Assert ((Get-Location).Path -eq $previousLocation.Path) 'cancelled picker changed location'
    }

    & {
        function starship { '$null = 0' }
        function Set-PSReadLineOption {}
        function Enable-TransientPrompt { $script:Enabled = $true }
        $env:TERM_PROGRAM = 'rex'
        $env:STARSHIP_CONFIG = $null
        $cfg = Join-Path $env:USERPROFILE '.config'
        New-Item -ItemType Directory -Path (Join-Path $cfg 'starship') -Force | Out-Null
        foreach ($name in 'starship.toml','starship/pulse-narrow.toml','starship/pulse-session.toml') {
            New-Item -ItemType File -Path (Join-Path $cfg $name) | Out-Null
        }
        . (Join-Path $profileDir 'Pulse.ps1')
        Assert ($script:Enabled -and $env:PULSE_HOST -eq '◆') 'missing Rex prompt'
        Assert ((Invoke-Starship-TransientFunction) -match '@.+›') 'missing transient host'
        foreach ($line in 'nvim app.py','cmg','codex','claude','yazi') {
            Update-PulseLayout $line 90 30
            Assert (!$env:PULSE_GAP -and $env:STARSHIP_CONFIG -eq $PulseSession) "timed $line"
        }
        foreach ($line in 'codex exec test','claude -p test','uv run pytest','nvim --headless') {
            Update-PulseLayout $line 90 30
            Assert ($env:PULSE_GAP -eq "`n" -and $env:STARSHIP_CONFIG -eq $PulseDefault) "skipped $line"
        }
        Update-PulseLayout 'git status' 48 18
        Assert (!$env:PULSE_GAP -and $env:STARSHIP_CONFIG -eq $PulseNarrow) 'narrow layout missing'
        $env:STARSHIP_CONFIG = 'custom.toml'
        . (Join-Path $profileDir 'Pulse.ps1')
        Assert ($env:STARSHIP_CONFIG -eq 'custom.toml') 'custom theme overridden'
    }
    # The profile skips -File and non-interactive AI commands. Exercise the
    # interactive startup path twice with an existing location listener.
    $env:DOTFILES_TEST_PROFILE = Join-Path $profileDir 'Microsoft.PowerShell_profile.ps1'
    $child = @'
try {
    $ErrorActionPreference = 'Stop'
    function Get-Module {}
    function starship { '$null = 0' }
    function zoxide {
        if ($args[0] -eq 'init') { return '$null = 0' }
        if ($args[0] -eq 'add') {
            $global:Recorded += @($args[-1])
            $global:LASTEXITCODE = 0
        }
    }
    $global:Recorded = @()
    $ExecutionContext.InvokeCommand.LocationChangedAction = { $global:OtherCalls += 1 }
    . $env:DOTFILES_TEST_PROFILE
    . $env:DOTFILES_TEST_PROFILE
    $global:LASTEXITCODE = 13
    Set-Location -LiteralPath $env:USERPROFILE
    if ($LASTEXITCODE -ne 13 -or $OtherCalls -ne 1 -or $Recorded.Count -ne 1 -or
        $Recorded[0] -ne $PWD.ProviderPath) { throw 'Location hook lost state or ran twice' }
    exit 0
} catch {
    Write-Host $_
    exit 1
}
'@
    & (Get-Process -Id $PID).Path -NoProfile -NoLogo -NoExit -Command $child
    Assert ($LASTEXITCODE -eq 0) 'interactive PowerShell profile startup failed'
    Write-Host 'Windows installer and profile tests passed.'
} finally {
    Remove-Item Env:DOTFILES_TEST_PROFILE -ErrorAction SilentlyContinue
    $env:USERPROFILE = $originalUserProfile
    Remove-Item -LiteralPath $testRoot -Recurse -Force
}
