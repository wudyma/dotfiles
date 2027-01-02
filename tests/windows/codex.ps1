# Loaded by tests/test_windows.ps1 with a temporary profile.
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
        $available = $shim
        Remove-Item -LiteralPath $machineExe
        $blocked = $false
        try { Repair-CodexPath } catch { $blocked = $_ -match 'no WinGet Codex executable' }
        Assert $blocked 'accepted a launcher with a missing executable'
        New-Item -ItemType File -Path $file | Out-Null
        Repair-CodexPath
        Assert ((Get-Content $target) -ceq $expected) 'stale target after switching from machine to user install'
        Remove-Item -LiteralPath $file
        $links = Join-Path $env:ProgramFiles 'WinGet/Links'
        New-Item -ItemType Directory -Path $links -Force | Out-Null
        New-Item -ItemType File -Path (Join-Path $links 'codex.exe') | Out-Null
        Repair-CodexPath
        Assert ((Get-Content $target) -ceq '@"%ProgramFiles%\WinGet\Links\codex.exe" %*') 'shim shadowed restored alias'
        Assert ((Get-Content -Raw $shim) -ceq $wrapper) 'replaced the shared launcher during migration'
        $custom = (Get-Content -Raw $target) + 'rem personal'
        [IO.File]::WriteAllText($target, $custom)
        $blocked = $false
        try { Repair-CodexPath } catch { $blocked = $_ -match 'Keeping existing' }
        Assert ($blocked -and (Get-Content -Raw $target) -ceq $custom) 'overwrote a customized delegate'
        $available = $false
        Remove-Item -LiteralPath $shim, $target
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
