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

    & {
        # Use a local archive and an in-memory HKCU font key on every platform.
        $root = Join-Path $testRoot 'font upgrade'
        $local = $env:LOCALAPPDATA
        $env:LOCALAPPDATA = Join-Path $root 'local'
        try {
            $src = Join-Path $PSScriptRoot '../install'
            $spec = Get-Content -Raw (Join-Path $src 'packages/maple-mono.json') | ConvertFrom-Json -AsHashtable
            New-Item -ItemType Directory -Path "$root/packages","$root/faces" -Force | Out-Null
            Copy-Item -LiteralPath "$src/install.ps1" -Destination $root
            . "$root/install.ps1"
            $zip = Join-Path $root $spec.archive
            foreach ($name in @($spec.files.Keys)) {
                $file = Join-Path "$root/faces" $name
                Set-Content -LiteralPath $file -Value $name
                $spec.files[$name] = (Get-FileHash -LiteralPath $file).Hash
            }
            [IO.Compression.ZipFile]::CreateFromDirectory("$root/faces", $zip)
            $spec.sha256 = (Get-FileHash -LiteralPath $zip).Hash
            $spec | ConvertTo-Json | Set-Content "$root/packages/maple-mono.json"
            $dir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
            New-Item -ItemType Directory -Path $dir -Force | Out-Null
            $static = Join-Path $dir 'MapleMono-NF-CN-Bold.ttf'
            Set-Content $static 'static'
            $store = [pscustomobject]@{ Values = @{old = $static; other = 'unrelated.ttf'}; FailWrite = $true }
            $store | Add-Member ScriptMethod GetValueNames { @($this.Values.Keys) }
            $store | Add-Member ScriptMethod GetValue { param($n) $this.Values[$n] }
            $store | Add-Member ScriptMethod SetValue {
                param($n,$v)
                if ($this.FailWrite -and $n -like '*Italic*') { throw 'simulated registration error' }
                $this.Values[$n] = $v
            }
            $store | Add-Member ScriptMethod DeleteValue { param($n) $this.Values.Remove($n) }
            $store | Add-Member ScriptMethod Dispose {}
            function Open-UserFontKey { $store }
            function Invoke-WebRequest($Uri, $OutFile) { Copy-Item -LiteralPath "$root/$($spec.archive)" -Destination $OutFile }
            $failed = $false
            try { Install-NerdFont } catch { $failed = $_.Exception.Message -match 'simulated registration error' }
            Assert ($failed -and $store.Values.old -eq $static -and $store.Values.Count -eq 2) 'registry rollback'
            Assert ((Test-Path $static) -and @(Get-ChildItem $dir).Count -eq 1) 'font file rollback'
            $store.FailWrite = $false
            Install-NerdFont
            Assert (!(Test-Path $static) -and !$store.Values.old -and $store.Values.other) 'static font migration'
            Assert (Test-Path "$env:LOCALAPPDATA/dotfiles/font-backups/*/MapleMono-NF-CN-Bold.ttf") 'missing backup'
            function Invoke-WebRequest { throw 'downloaded an installed font again' }
            $store.Values.Remove('MapleMono-NF-CN[wght].ttf')
            Install-NerdFont
            foreach ($name in $spec.files.Keys) {
                Assert ($store.Values[$name] -eq (Join-Path $dir $name)) 'font registration'
                Assert ((Get-FileHash -LiteralPath $store.Values[$name]).Hash -eq $spec.files[$name]) 'font digest'
            }
        } finally { $env:LOCALAPPDATA = $local }
    }

    $LinksOnly = $true
    $preview = Main 6>&1 | Out-String
    Assert ($preview -notmatch 'winget install|PSGallery') 'links-only installs tools'
    $manifest = Get-Content -Raw (Join-Path $PSScriptRoot '../install/packages/winget.json') | ConvertFrom-Json
    $packages = $manifest.core + $manifest.development + $manifest.utilities
    foreach ($id in 'Microsoft.WindowsTerminal','Microsoft.PowerShell','OpenAI.Codex','Anthropic.ClaudeCode',
                    'astral-sh.uv','Oven-sh.Bun','junegunn.fzf','Starship.Starship','dandavison.delta') {
        Assert ($id -in $packages) "missing package $id"
    }
    Assert ('ZedIndustries.Zed' -notin $packages) 'retired editor still installed'
    Assert (($packages | Sort-Object -Unique).Count -eq $packages.Count) 'duplicate package'

    # Simulate WinGet layouts without touching the registry or starting Codex.
    & {
        $local = $env:LOCALAPPDATA
        $machine = $env:ProgramFiles
        $env:LOCALAPPDATA = Join-Path $testRoot 'local app data'
        $env:ProgramFiles = Join-Path $testRoot 'program files'
        function Get-Command { if ($available) { [pscustomobject]@{ Path = $available } } }
        function Add-UserPath($Directory) { $script:AddedPath = $Directory }
        try {
            $raw = '%LOCALAPPDATA%\tools;D:\My Tools'
            $updated = Get-UpdatedPath $raw 'C:\new'
            Assert ($updated -ceq "$raw;C:\new") 'expanded or replaced the original user PATH'
            Assert ((Get-UpdatedPath $raw "$env:LOCALAPPDATA\tools") -ceq $raw) 'duplicated a variable reference'
            Assert ((Get-UpdatedPath $raw 'C:\new' 'c:\NEW\') -ceq $raw) 'duplicated a machine PATH entry'
            Assert ((Get-UpdatedPath '' 'C:\new') -eq 'C:\new') 'unexpected empty PATH segment'
            $available = $false
            $script:AddedPath = $null
            Repair-CodexPath
            Assert (!$script:AddedPath) 'links-only created a PATH entry without Codex'
            $packagesDir = Join-Path $env:LOCALAPPDATA 'Microsoft/WinGet/Packages'
            $package = Join-Path $packagesDir 'OpenAI.Codex__DefaultSource'
            New-Item -ItemType Directory -Path $package -Force | Out-Null
            New-Item -ItemType File -Path (Join-Path $package 'codex-command-runner.exe') | Out-Null
            Repair-CodexPath
            Assert (!$script:AddedPath) 'selected a Codex helper as the CLI'
            foreach ($arch in 'x86_64','aarch64') {
                $exe = "codex-$arch-pc-windows-msvc.exe"
                $file = Join-Path $package $exe
                New-Item -ItemType File -Path $file | Out-Null
                Repair-CodexPath
                Repair-CodexPath
                $bin = Join-Path $env:LOCALAPPDATA 'dotfiles/bin'
                Assert ($script:AddedPath -eq $bin) 'missing WinGet fallback directory'
                $shim = Join-Path $bin 'codex.cmd'
                $expected = '@"%LOCALAPPDATA%\Microsoft\WinGet\Packages\OpenAI.Codex__DefaultSource\' + $exe + '" %*'
                $target = Join-Path $bin 'codex-winget.cmd'
                $wrapper = Get-Content -Raw (Join-Path $DotfilesDir 'home/AppData/Local/dotfiles/bin/codex.cmd')
                Assert ((Get-Content -Raw $shim) -ceq $wrapper) 'wrong shared launcher'
                Assert ((Get-Content $target) -ceq $expected) 'incorrect WinGet target'
                # Upgrade the exact legacy launcher even when it resolves through PATH.
                Remove-Item -LiteralPath $shim
                Rename-Item -LiteralPath $target -NewName 'codex.cmd'
                $available = $shim
                Repair-CodexPath
                Assert ((Get-Content -Raw $shim) -ceq $wrapper) 'legacy launcher was not migrated'
                Assert ((Get-Content $target) -ceq $expected) 'legacy target changed'
                $available = $false
                Set-Content -LiteralPath $target -Value 'personal'
                $blocked = $false
                try { Repair-CodexPath } catch { $blocked = $_ -match 'Keeping existing' }
                Assert ($blocked -and (Get-Content $target) -eq 'personal') 'overwrote personal target'
                Remove-Item -LiteralPath $target
                Set-Content -LiteralPath $shim -Value 'personal'
                $blocked = $false
                try { Repair-CodexPath } catch { $blocked = $_ -match 'Keeping existing' }
                Assert ($blocked -and (Get-Content $shim) -eq 'personal') 'overwrote existing launcher'
                Assert (!(Test-Path $target)) 'enrolled a personal launcher in chezmoi'
                Remove-Item -LiteralPath $file, $shim
            }
            $machinePackage = Join-Path $env:ProgramFiles 'WinGet/Packages/OpenAI.Codex_Machine'
            New-Item -ItemType Directory -Path $machinePackage -Force | Out-Null
            $machineExe = Join-Path $machinePackage 'codex-x86_64-pc-windows-msvc.exe'
            New-Item -ItemType File -Path $machineExe | Out-Null
            Repair-CodexPath
            Assert ((Get-Content $target) -ceq '@"%ProgramFiles%\WinGet\Packages\OpenAI.Codex_Machine\codex-x86_64-pc-windows-msvc.exe" %*') 'wrong machine target'
            Remove-Item -LiteralPath $machineExe, $shim, $target
            $links = Join-Path $env:ProgramFiles 'WinGet/Links'
            New-Item -ItemType Directory -Path $links -Force | Out-Null
            New-Item -ItemType File -Path (Join-Path $links 'codex.exe') | Out-Null
            Repair-CodexPath
            Assert ($script:AddedPath -eq $links) 'missing machine WinGet links'
            $links = Join-Path $env:LOCALAPPDATA 'Microsoft/WinGet/Links'
            New-Item -ItemType Directory -Path $links -Force | Out-Null
            New-Item -ItemType File -Path (Join-Path $links 'codex.exe') | Out-Null
            Repair-CodexPath
            Assert ($script:AddedPath -eq $links) 'missing user WinGet links'
            $available = 'C:\custom\codex.exe'
            $script:AddedPath = $null
            Repair-CodexPath
            Assert (!$script:AddedPath) 'changed a working Codex installation'
        } finally {
            $env:LOCALAPPDATA = $local
            $env:ProgramFiles = $machine
        }
    }

    if ($IsWindows) {
        & (Join-Path $PSScriptRoot 'test_codex_launcher.ps1')
    }
    $profileDir = Join-Path $PSScriptRoot '../home/Documents/PowerShell'
    & {
        $profileCopy = Join-Path $testRoot 'disabled profile'
        Copy-Item -Recurse $profileDir $profileCopy
        Set-Content (Join-Path $profileCopy 'Integrations.ps1') @'
$dotfilesDisabled = @('git','bat','eza','nvim','claude','starship')
'@
        function eza {}
        function bat {}
        function nvim {}
        function claude {}
        . (Join-Path $profileCopy 'Shortcuts.ps1')
        foreach ($name in 'ls','cat','vim','c','g') {
            $alias = Get-Alias $name -Scope Local -ErrorAction Ignore
            Assert (!$alias -or $alias.Definition -notin 'eza_ls','bat','nvim','claude','git') "enabled $name"
        }
        Assert (!(Test-Path Function:gst)) 'Git shortcuts still active'
        Assert ($dotfilesNvim -and (Test-Path Function:cm)) 'disabled independent project or chezmoi command'
    }
    if ($IsWindows) {
        & {
            . "$profileDir/Startup.ps1"
            $savedPath = $env:Path
            $first = "$testRoot\first"
            $second = "$testRoot\second"
            [void][IO.Directory]::CreateDirectory($first)
            [void][IO.Directory]::CreateDirectory($second)
            try {
                $env:Path = "$first;$second"
                [IO.File]::WriteAllText("$second\fd.cmd", '')
                Assert ((Get-DotfilesTools $testRoot).fd -eq "$second\fd.cmd") 'missing shim'
                $cache = "$testRoot\dotfiles\powershell\tools.txt"
                Assert ([IO.File]::Exists($cache)) 'missing tools cache'
                [IO.File]::WriteAllText("$first\fd.exe", '')
                [IO.Directory]::SetLastWriteTimeUtc($first, [datetime]::UtcNow.AddMinutes(-1))
                Assert ((Get-DotfilesTools $testRoot).fd -eq "$first\fd.exe") 'missed new install'
                $env:Path = "$second;$first"
                Assert ((Get-DotfilesTools $testRoot).fd -eq "$second\fd.cmd") 'ignored PATH order'
                [IO.File]::Delete("$second\fd.cmd")
                Assert ((Get-DotfilesTools $testRoot).fd -eq "$first\fd.exe") 'used removed shim'
            } finally { $env:Path = $savedPath }
        }
    }
    $previousPath = $env:Path
    try {
        $env:Path = 'D:\Session;C:\Old'
        $extra = @('C:\old\;C:\System', 'C:\WinGet\Links;D:/Session/')
        & (Join-Path $profileDir 'Path.ps1') -AdditionalPaths $extra
        & (Join-Path $profileDir 'Path.ps1') -AdditionalPaths $extra
        Assert ($env:Path -ceq 'D:\Session;C:\Old;C:\System;C:\WinGet\Links') 'lost PATH precedence or duplicated entries'
    } finally {
        $env:Path = $previousPath
    }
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
            if ($args[1] -match 'config.sourceDir') { $existingSource } else { $file }
        }
        function delta {}
        $existingSource = $DotfilesDir.Replace('\', '/') + '/'
        Initialize-ChezmoiConfig
        $settings = Get-Content -Raw $file
        Assert ($settings -match 'sourceDir =' -and $settings -match 'command = "nvim"' -and
                $settings -match 'pager = "delta"') 'missing chezmoi defaults'
        Set-Content $file '# keep'
        $messages = Initialize-ChezmoiConfig 3>&1
        Assert (!$messages) 'spurious sourceDir warning'
        $existingSource = $testRoot
        $messages = Initialize-ChezmoiConfig 3>&1
        Assert ("$messages" -match 'sourceDir = ') 'missing sourceDir mismatch warning'
        Assert ((Get-Content $file) -eq '# keep') 'replaced existing chezmoi config'
    }

    $ghqDir = Join-Path $env:USERPROFILE '.config/ghq'
    Copy-Item -Recurse (Join-Path $PSScriptRoot '../home/dot_config/ghq') -Destination $ghqDir
    & {
        function Get-Command { 'ghq.exe' }
        function ghq { $global:LASTEXITCODE = 0; Join-Path $env:USERPROFILE 'repos' }
        Initialize-Ghq
        Assert (Test-Path (Join-Path $env:USERPROFILE 'repos') -PathType Container) 'links-only skipped the ghq root'
    }
    & {
        function eza { $script:EzaArguments = @($args) }
        function git { $script:GitArguments = @($args) }
        function chezmoi {
            $script:CmArguments = @($args)
            $global:LASTEXITCODE = 0
            if ($args[0] -eq 'git') { $checkout }
        }
        $checkout = 'repo with spaces'
        function lazygit { $script:LazyArguments = @($args) }
        $root = Join-Path $env:USERPROFILE 'repos'
        $project = Join-Path $root 'github.com/team/project [中]'
        New-Item -ItemType Directory -Path $project -Force | Out-Null
        function ghq {
            if ($args[0] -eq 'root') { $root }
            else { $checkout.Replace('/', '\'); $project; $project }
        }
        function fzf {
            $global:LASTEXITCODE = 0
            $rows = @($input)
            Assert ($rows.Count -eq 2) 'duplicate ghq results'
            Assert ($rows[0].EndsWith("`t  dotfiles`tchezmoi")) 'missing dotfiles'
            Assert ($rows[1].EndsWith("`t  project [中]`tteam")) 'missing ghq project/owner'
            Assert ('--with-nth=2..' -in $args) 'picker displays absolute paths'
            if ($choose) { $rows[1] } else { $global:LASTEXITCODE = 130 }
        }
        function fd {}
        function Get-Module { throw 'PSFzf discovery should wait until first use' }
        function Import-Module { throw 'PSFzf should load on first use' }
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
        foreach ($mode in 'all','check') {
            cm tools "--$mode"
            Assert ($script:CmArguments[1] -match "toolsMode.*$mode") "cm tools --$mode missing"
        }
        cm diff 'some file'
        Assert (($script:CmArguments -join '|') -eq 'diff|some file') 'cm arguments changed'
        cmg '--debug'
        Assert (($script:LazyArguments -join '|') -eq '-p|repo with spaces|--debug') 'cmg path changed'
        foreach ($key in 'Ctrl+f','Ctrl+]','Ctrl+d','Alt+c','RightArrow','Ctrl+t','Ctrl+r') {
            Assert ($key -in $script:Chords) "missing binding $key"
        }
        $previousLocation = Get-Location
        $checkout = $env:USERPROFILE
        $choose = $false
        Select-DotfilesProject
        Assert ((Get-Location).Path -eq $previousLocation.Path) 'cancelled picker changed location'
        $choose = $true
        try {
            Select-DotfilesProject
            Assert ((Get-Location).Path -eq $project) 'project path changed'
        } finally { Set-Location -LiteralPath $previousLocation.Path }
    }

    & {
        function starship { '$null = 0' }
        function Set-PSReadLineOption {}
        function Enable-TransientPrompt { $script:Enabled = $true }
        function rex {
            $global:LASTEXITCODE = 0
            if (($args -join ' ') -notmatch 'client ls -s block:test --json') { throw 'wrong Rex session' }
            $rexReply
        }
        $env:SSH_CONNECTION = $env:SSH_CLIENT = $env:SSH_TTY = $env:PULSE_REX_REMOTE = $null
        $env:TERM_PROGRAM = 'rex'
        $env:REX_BLOCK = 'block:test'
        $env:PULSE_HOST = '◆'
        $rexReply = '{"clients":[{"info":{"kind":"app","platform":"windows"},"principal":{"transport":"named_pipe"}}]}'
        $env:STARSHIP_CONFIG = $null
        $cfg = Join-Path $env:USERPROFILE '.config'
        New-Item -ItemType Directory -Path (Join-Path $cfg 'starship') -Force | Out-Null
        foreach ($name in 'starship.toml','starship/pulse-narrow.toml','starship/pulse-medium.toml',
                          'starship/pulse-medium-session.toml','starship/pulse-session.toml') {
            New-Item -ItemType File -Path (Join-Path $cfg $name) | Out-Null
        }
        . (Join-Path $profileDir 'Pulse.ps1')
        Assert ($script:Enabled -and !$env:PULSE_HOST) 'local Rex inherited a remote marker'
        Assert ((Invoke-Starship-TransientFunction) -notmatch '@.+›') 'local transient host'
        $global:LASTEXITCODE = 13
        $rexReply = '{"clients":[{"info":{"kind":"app"},"principal":{"transport":"tailscale"}}]}'
        Assert (Test-PulseRemoteSession) 'missed remote Rex app'
        Assert ($LASTEXITCODE -eq 13) 'Rex probe lost last exit code'
        $rexReply = '{"clients":[{"info":{"kind":"app"},"principal":{"transport":"pairing"}},{"info":{"kind":"app"},"principal":{"transport":"named_pipe"}}]}'
        Assert (!(Test-PulseRemoteSession)) 'local app did not take precedence'
        $rexReply = '{"clients":[{"info":{"kind":"app"},"connection_state":"lost","principal":{"transport":"pairing"}},{"info":{"kind":"cli"},"principal":{"transport":"tcp"}}]}'
        Assert (!(Test-PulseRemoteSession)) 'counted a disconnected app or CLI'
        $rexReply = 'unavailable'
        Assert (!(Test-PulseRemoteSession)) 'invalid Rex response marked local session remote'
        $env:PULSE_REX_REMOTE = '1'
        Assert (Test-PulseRemoteSession) 'ignored explicit Rex override'
        $env:PULSE_REX_REMOTE = '0'
        $env:SSH_CONNECTION = 'test'
        . (Join-Path $profileDir 'Pulse.ps1')
        Assert ($env:PULSE_HOST -eq '◆') 'missed SSH prompt'
        Assert ((Invoke-Starship-TransientFunction) -match '@.+›') 'missing transient host'
        $env:SSH_CONNECTION = $env:REX_BLOCK = $env:PULSE_REX_REMOTE = $null
        Assert (!(Test-PulseRemoteSession)) 'TERM_PROGRAM alone marked local Rex remote'
        $env:TERM_PROGRAM = 'Windows_Terminal'
        Assert (!(Test-PulseRemoteSession)) 'ordinary terminal marked remote'
        foreach ($line in 'nvim app.py','cmg','codex','claude','c','claude-yolo','yazi','pi','dsh-tui.exe','dst') {
            Update-PulseLayout $line 100 30
            Assert (!$env:PULSE_GAP -and $env:STARSHIP_CONFIG -eq $PulseSession) "timed $line"
            Update-PulseLayout $line 72 30
            Assert (!$env:PULSE_GAP -and $env:STARSHIP_CONFIG -eq $PulseMediumSession) "timed medium $line"
        }
        foreach ($line in 'codex exec test','claude -p test','c --print test','claude-yolo -p test','uv run pytest','nvim --headless',
                          'dsh-tui run test','dst.exe -p test','dst cli','pi --print test') {
            Update-PulseLayout $line 100 30
            Assert ($env:PULSE_GAP -eq "`n" -and $env:STARSHIP_CONFIG -eq $PulseDefault) "skipped $line"
            Update-PulseLayout $line 99 30
            Assert ($env:PULSE_GAP -eq "`n" -and $env:STARSHIP_CONFIG -eq $PulseMedium) "skipped medium $line"
        }
        Update-PulseLayout 'git status' 71 18
        Assert (!$env:PULSE_GAP -and $env:STARSHIP_CONFIG -eq $PulseNarrow) 'narrow layout missing'
        $env:STARSHIP_CONFIG = 'custom.toml'
        . (Join-Path $profileDir 'Pulse.ps1')
        Assert ($env:STARSHIP_CONFIG -eq 'custom.toml') 'custom theme overridden'
    }
    & {
        function fzf {}
        function Get-Module {}
        function Import-Module { throw 'module unavailable' }
        $bindings = @{}
        function Set-PSReadLineKeyHandler($Chord, $Function) { $bindings["$Chord"] = $Function }
        . "$profileDir/Fzf.ps1"
        Assert (!(Initialize-DotfilesFzf)) 'accepted missing module'
        Assert ($bindings['Ctrl+t'] -eq 'SwapCharacters') 'lost Ctrl+t fallback'
        Assert ($bindings['Ctrl+r'] -eq 'ReverseSearchHistory') 'lost Ctrl+r fallback'
    }
    # The profile skips -File and non-interactive AI commands. Exercise the
    # interactive startup path twice with an existing location listener.
    $env:DOTFILES_TEST_PROFILE = Join-Path $profileDir 'Microsoft.PowerShell_profile.ps1'
    $child = @'
try {
    $ErrorActionPreference = 'Stop'
    function Get-Module {}
    function starship { '$null = 0' }
    function nvim { throw 'Invoked Neovim during startup or directory change' }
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
    $pathBefore = $env:PATH
    $venvBefore = $env:VIRTUAL_ENV
    Set-Location -LiteralPath $env:USERPROFILE
    if ($pathBefore -cne $env:PATH -or $venvBefore -cne $env:VIRTUAL_ENV) { throw 'Directory change altered project environment' }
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
