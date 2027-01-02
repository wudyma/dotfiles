#Requires -Version 7.2
<#
.SYNOPSIS
    Install Windows tools with WinGet and deploy the shared chezmoi tree.
.DESCRIPTION
    Use PowerShell 7 as the destination user. Rex is managed separately.
    Enable Developer Mode for the Neovim directory symlink.
#>
param(
    [switch]$NoFonts,
    [switch]$FontsOnly,
    [switch]$DryRun,
    [switch]$LinksOnly
)

$ErrorActionPreference = 'Stop'
$DotfilesDir = Split-Path $PSScriptRoot -Parent
$script:InstallFailures = [System.Collections.Generic.List[string]]::new()

function Register-Failure($message) {
    $script:InstallFailures.Add($message)
    Write-Warning $message
}

function Install-Packages {
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'packages/winget.json') | ConvertFrom-Json
    $packages = $manifest.core + $manifest.development + $manifest.utilities
    if (!(Get-Command gcc, cl.exe -ErrorAction SilentlyContinue)) { $packages += $manifest.compiler }
    foreach ($id in $packages) {
        if ($DryRun) {
            Write-Host "[dry-run] winget install --id $id --exact --source winget"
            continue
        }
        winget list --id $id --exact --source winget --accept-source-agreements | Out-Null
        if ($LASTEXITCODE -eq 0) { continue }
        Write-Host "Installing $id"
        winget install --id $id --exact --source winget --silent --accept-package-agreements --accept-source-agreements
        if ($LASTEXITCODE -ne 0) { Register-Failure "WinGet failed for $id ($LASTEXITCODE)" }
    }
}

function Get-UpdatedPath([string]$PathValue, [string]$Directory, [string]$MachinePath = '') {
    $entries = ([Environment]::ExpandEnvironmentVariables($PathValue) + ';' + $MachinePath) -split ';'
    if ($Directory -in $entries.TrimEnd('\', '/')) { return $PathValue }
    if (!$PathValue) { return $Directory }
    return $PathValue.TrimEnd(';') + ';' + $Directory
}

function Add-UserPath([string]$Directory) {
    # Read the unexpanded value so existing %VARIABLE% references survive.
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    try {
        $raw = $key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        $updated = Get-UpdatedPath $raw $Directory $machine
        if ($updated -ne $raw) {
            $kind = if ($raw) { $key.GetValueKind('Path') } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
            $key.SetValue('Path', $updated, $kind)
            Write-Host "Added to user PATH: $Directory"
        }
    } finally {
        $key.Dispose()
    }
    $env:Path = Get-UpdatedPath $env:Path $Directory
}

function Repair-CodexPath {
    $current = Get-Command codex -CommandType Application -ErrorAction SilentlyContinue
    $bin = Join-Path $env:LOCALAPPDATA 'dotfiles/bin'
    $shim = Join-Path $bin 'codex.cmd'
    $target = Join-Path $bin 'codex-winget.cmd'
    $roots = [ordered]@{ LOCALAPPDATA = 'Microsoft/WinGet'; ProgramFiles = 'WinGet' }
    foreach ($scope in $roots.Keys) {
        $base = [Environment]::GetEnvironmentVariable($scope)
        if (!$base) { continue }
        $root = Join-Path $base $roots[$scope]
        $links = Join-Path $root 'Links'
        $aliasPath = Join-Path $links 'codex.exe'
        if ((!$current -or $current.Path -eq $aliasPath) -and (Test-Path -LiteralPath $aliasPath -PathType Leaf)) {
            Add-UserPath $links
            return
        }
    }
    # Revisit the old one-line launcher even when it is already on PATH.
    if ($current -and $current.Path -ne $shim) { return }

    # WinGet can unpack the CLI without creating its portable command alias.
    # Keep the executable next to its helpers and delegate to it by exact name.
    foreach ($scope in $roots.Keys) {
        $base = [Environment]::GetEnvironmentVariable($scope)
        if (!$base) { continue }
        $packages = Join-Path (Join-Path $base $roots[$scope]) 'Packages'
        $dirs = Get-ChildItem -LiteralPath $packages -Filter 'OpenAI.Codex_*' -Directory -ErrorAction SilentlyContinue
        foreach ($dir in $dirs) {
            if ($dir.Name -notmatch '^OpenAI\.Codex_[a-zA-Z0-9_.-]+$') { continue }
            foreach ($exe in 'codex.exe','codex-x86_64-pc-windows-msvc.exe','codex-aarch64-pc-windows-msvc.exe') {
                if (!(Test-Path -LiteralPath (Join-Path $dir.FullName $exe) -PathType Leaf)) { continue }
                if ($exe -eq 'codex.exe') {
                    Add-UserPath $dir.FullName
                    return
                }
                $relative = ($roots[$scope] + '/Packages/' + $dir.Name + '/' + $exe).Replace('/', '\')
                $content = '@"%' + $scope + '%\' + $relative + '" %*' + "`r`n"
                # Only the WinGet target is machine-specific. Let chezmoi update the wrapper.
                $source = Join-Path $DotfilesDir 'home/AppData/Local/dotfiles/bin/codex.cmd'
                $installed = Get-Item -LiteralPath $shim -Force -ErrorAction SilentlyContinue
                $delegate = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
                if ($delegate -and ($delegate.LinkType -or $delegate.PSIsContainer -or
                    [IO.File]::ReadAllText($target) -cne $content)) {
                    throw "Keeping existing $target. Check its target before retrying."
                }
                if ($installed -and ($installed.LinkType -or $installed.PSIsContainer)) {
                    throw "Keeping existing $shim. Expected a regular file."
                }
                $legacy = $installed -and [IO.File]::ReadAllText($shim) -ceq $content
                if ($installed -and !$delegate -and !$legacy -and
                    [IO.File]::ReadAllText($shim) -cne [IO.File]::ReadAllText($source)) {
                    throw "Keeping existing $shim. Check its target before retrying."
                }
                New-Item -ItemType Directory -Path $bin -Force | Out-Null
                if (!$delegate) { [IO.File]::WriteAllText($target, $content) }
                if (!$installed -or $legacy) { Copy-Item -LiteralPath $source -Destination $shim }
                Add-UserPath $bin
                return
            }
        }
    }
}

function Install-PromptModules {
    foreach ($module in 'PSReadLine', 'PSFzf') {
        if ($DryRun) { Write-Host "[dry-run] check $module (PSGallery, CurrentUser)"; continue }
        $available = Get-Module -ListAvailable $module | Sort-Object Version -Descending | Select-Object -First 1
        if ($available -and ($module -ne 'PSReadLine' -or $available.Version -ge [version]'2.2.2')) { continue }
        try {
            Install-Module -Name $module -Scope CurrentUser -Repository PSGallery -ErrorAction Stop
        } catch {
            Register-Failure "Could not install $module. $_"
        }
    }
}

function Open-UserFontKey {
    [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts')
}

function Install-NerdFont {
    if ($NoFonts) { return }
    $spec = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'packages/maple-mono.json') | ConvertFrom-Json -AsHashtable
    $label = "Maple Mono NF CN VF $($spec.version)"
    if ($DryRun) { Write-Host "[dry-run] verify and upgrade $label for the current user"; return }

    $fontDir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
    $previous = @(Get-ChildItem -LiteralPath $fontDir -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match $spec.legacy })
    $replace = $false
    foreach ($name in $spec.files.Keys) {
        $file = Get-Item -LiteralPath (Join-Path $fontDir $name) -ErrorAction SilentlyContinue
        if ($file.LinkType -or $file.PSIsContainer) { throw "Expected a regular font file: $name" }
        if (!$file -or (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $spec.files[$name]) {
            $replace = $true
        }
    }
    if ($replace) {
        foreach ($name in $spec.files.Keys) {
            $previous += @(Get-Item -LiteralPath (Join-Path $fontDir $name) -ErrorAction SilentlyContinue)
        }
    }
    if ($previous | Where-Object LinkType) { throw "Check linked fonts before upgrading $label" }

    $temp = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-font-' + [guid]::NewGuid())
    $registry = Open-UserFontKey
    try {
        if ($replace) {
            New-Item -ItemType Directory -Path $temp | Out-Null
            $zip = Join-Path $temp $spec.archive
            $url = "https://github.com/subframe7536/maple-font/releases/download/v$($spec.version)/$($spec.archive)"
            Invoke-WebRequest -Uri $url -OutFile $zip
            if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $spec.sha256) {
                throw "$label archive checksum mismatch"
            }
            Expand-Archive -LiteralPath $zip -DestinationPath $temp
            foreach ($name in $spec.files.Keys) {
                if ((Get-FileHash -LiteralPath (Join-Path $temp $name) -Algorithm SHA256).Hash -ne $spec.files[$name]) {
                    throw "Checksum mismatch for $name"
                }
            }
        }

        # Keep unrelated registrations, even if their display names are similar.
        $oldValues = @{}
        foreach ($key in $registry.GetValueNames()) {
            $value = $registry.GetValue($key)
            if ($value -in $previous.FullName) { $oldValues[$key] = $value }
            if ($key -in $spec.files.Keys -and $value -ne (Join-Path $fontDir $key)) {
                throw "Check the existing font registration for $key"
            }
        }
        $installed = @()
        $registered = @()
        $moved = @()
        try {
            if ($previous.Count) {
                $backup = Join-Path $env:LOCALAPPDATA "dotfiles/font-backups/$([guid]::NewGuid())"
                New-Item -ItemType Directory -Path $backup -Force | Out-Null
                $oldValues | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $backup 'registry.json')
                Write-Host "Previous fonts saved in $backup"
                foreach ($file in $previous) {
                    Move-Item -LiteralPath $file.FullName -Destination $backup
                    $moved += $file.Name
                }
                foreach ($key in $oldValues.Keys) { $registry.DeleteValue($key) }
            }
            if ($replace) {
                New-Item -ItemType Directory -Path $fontDir -Force | Out-Null
                foreach ($name in $spec.files.Keys) {
                    $dest = Join-Path $fontDir $name
                    [IO.File]::Move((Join-Path $temp $name), $dest)
                    $installed += $dest
                }
            }
            foreach ($name in $spec.files.Keys) {
                $dest = Join-Path $fontDir $name
                if ($registry.GetValue($name) -ne $dest) {
                    $registry.SetValue($name, $dest)
                    $registered += $name
                }
            }
        } catch {
            foreach ($name in $registered) { $registry.DeleteValue($name) }
            foreach ($path in $installed) { Remove-Item -LiteralPath $path }
            foreach ($name in $moved) { Move-Item -LiteralPath (Join-Path $backup $name) -Destination $fontDir }
            foreach ($key in $oldValues.Keys) { $registry.SetValue($key, $oldValues[$key]) }
            throw
        }
        Write-Host "$label verified. Restart terminal clients after an upgrade."
    } finally {
        $registry.Dispose()
        if ($replace) { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
    }
}

function Initialize-ChezmoiConfig {
    $config = chezmoi execute-template '{{ .chezmoi.configFile }}'
    if ($LASTEXITCODE -ne 0 -or !$config) { throw 'Could not locate the chezmoi configuration' }
    if (Test-Path -LiteralPath $config) {
        # Compare checkout roots. source-path also resolves .chezmoiroot (home/).
        $source = chezmoi execute-template '{{ .chezmoi.config.sourceDir }}'
        if ($LASTEXITCODE -ne 0) { throw 'Cannot read the existing chezmoi source' }
        if (!$source -or [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($source)) -ne $DotfilesDir) {
            $expected = $DotfilesDir.Replace('\', '/') | ConvertTo-Json -Compress
            Write-Warning "Keeping $config. Current sourceDir is '$source'. For cm and cmg set sourceDir = $expected at the top of that file."
        }
        return
    }
    $sourceDir = $DotfilesDir.Replace('\', '/') | ConvertTo-Json -Compress
    $settings = @("sourceDir = $sourceDir", '', '[edit]', 'command = "nvim"')
    if (Get-Command delta -ErrorAction SilentlyContinue) {
        $settings += @('', '[diff]', 'pager = "delta"', 'pagerArgs = ["--line-numbers"]')
    }
    New-Item -ItemType Directory -Path (Split-Path -Parent $config) -Force | Out-Null
    Set-Content -LiteralPath $config -Value $settings -Encoding utf8NoBOM
}

function Connect-PowerShellProfile([string]$Destination) {
    # OneDrive and folder redirection can move the real profile out of ~/Documents.
    $managed = Join-Path $env:USERPROFILE 'Documents/PowerShell/Microsoft.PowerShell_profile.ps1'
    if (!$Destination -or $Destination -eq $managed -or !(Test-Path -LiteralPath $managed)) { return }
    $loader = @'
$dotfilesProfile = Join-Path $env:USERPROFILE 'Documents/PowerShell/Microsoft.PowerShell_profile.ps1'
if (Test-Path -LiteralPath $dotfilesProfile) { . $dotfilesProfile }
'@
    if (Test-Path -LiteralPath $Destination) {
        if ((Get-Content -Raw -LiteralPath $Destination) -ne $loader) {
            Write-Warning "Kept existing redirected profile $Destination. To opt in, add the following lines`n$loader"
        }
        return
    }
    New-Item -ItemType Directory -Path (Split-Path -Parent $Destination) -Force | Out-Null
    New-Item -ItemType File -Path $Destination -Value $loader | Out-Null
}

function Initialize-Ghq {
    if (!(Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.config/ghq/gitconfig') -PathType Leaf)) { return }
    New-Item -ItemType Directory -Path (Join-Path $env:USERPROFILE 'repos') -Force | Out-Null
    if (!(Get-Command ghq -CommandType Application -ErrorAction SilentlyContinue)) {
        $message = 'ghq not found on PATH. Check winget list --id x-motemen.ghq --exact.'
        if ($LinksOnly) { Write-Warning $message } else { Register-Failure $message }
        return
    }
    $root = ghq root
    if ($LASTEXITCODE -ne 0 -or !$root) { Register-Failure 'Could not resolve ghq root.'; return }
    Write-Host "ghq root: $root"
}

function Install-Dotfiles {
    if ($DryRun) {
        Write-Host '[dry-run] check the WinGet Codex CLI and repair its user PATH if needed'
        Write-Host "[dry-run] check chezmoi config, apply $DotfilesDir and check redirected PowerShell profile"
        return
    }
    & (Join-Path $DotfilesDir 'home/Documents/PowerShell/Path.ps1')
    Repair-CodexPath
    $codex = Get-Command codex -CommandType Application -ErrorAction SilentlyContinue
    if ($codex) {
        Write-Host "Codex CLI: $($codex.Path)"
    } elseif (!$LinksOnly) {
        Register-Failure 'Codex CLI was not found. Check winget list --id OpenAI.Codex --exact.'
    }
    if (!(Get-Command chezmoi -ErrorAction SilentlyContinue)) { throw 'chezmoi is required for configuration' }
    Initialize-ChezmoiConfig
    # Prompt on file conflicts, not on regenerated after-scripts.
    chezmoi --source $DotfilesDir --less-interactive apply --exclude=scripts
    if ($LASTEXITCODE -ne 0) { throw 'chezmoi apply failed' }
    chezmoi --source $DotfilesDir apply --include=scripts
    if ($LASTEXITCODE -ne 0) { throw 'chezmoi after-scripts failed' }
    Initialize-Ghq
    Connect-PowerShellProfile $PROFILE.CurrentUserCurrentHost
}

function Write-PostInstall {
    if ($script:InstallFailures.Count) {
        $script:InstallFailures | ForEach-Object { Write-Warning $_ }
        throw 'Dotfiles installation incomplete'
    }
    if ($DryRun) { Write-Host 'Preview complete. No changes made.'; return }
    Write-Host 'Open a new PowerShell 7 session in Rex or Windows Terminal.'
}

function Main {
    if ($FontsOnly -and ($NoFonts -or $LinksOnly)) { throw 'Incompatible installer modes' }
    if (!$DryRun -and !$IsWindows) { throw 'Use this installer on Windows or pass -DryRun' }
    if ($FontsOnly) { Install-NerdFont; return }
    if (!$LinksOnly) {
        if (!$DryRun -and !(Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'Install App Installer from the Microsoft Store to get WinGet.'
        }
        Install-Packages
        Install-PromptModules
        Install-NerdFont
    }
    Install-Dotfiles
    Write-PostInstall
}

if ($MyInvocation.InvocationName -ne '.') { Main }
