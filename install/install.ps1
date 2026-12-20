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
    # New installers update the registry, not this PowerShell process.
    if (!$DryRun) {
        $paths = @($env:Path, [Environment]::GetEnvironmentVariable('Path', 'Machine'),
                   [Environment]::GetEnvironmentVariable('Path', 'User'))
        $env:Path = (($paths -split ';' | Where-Object { $_ } | Select-Object -Unique) -join ';')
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

function Install-NerdFont {
    if ($NoFonts) { return }
    if ($DryRun) { Write-Host '[dry-run] install Maple Mono NF CN for the current user'; return }
    $fontDir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
    if (Get-ChildItem -LiteralPath $fontDir -Filter 'MapleMono-NF-CN*.ttf' -ErrorAction SilentlyContinue) { return }

    $temp = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-font-' + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $temp | Out-Null
    try {
        $zip = Join-Path $temp 'MapleMono-NF-CN.zip'
        Invoke-WebRequest 'https://github.com/subframe7536/maple-font/releases/download/v7.9/MapleMono-NF-CN.zip' -OutFile $zip
        if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne
            'af913b6322905348b3f50e4397fedc35b3a880db5effcce7969003051dcd3e94') {
            throw 'Maple Mono NF CN checksum mismatch'
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $temp
        $fonts = Get-ChildItem -LiteralPath $temp -Filter '*.ttf' -File -Recurse
        if (!$fonts) { throw 'No font files in Maple Mono archive' }
        $registry = 'HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
        New-Item -ItemType Directory -Path $fontDir -Force | Out-Null
        if (!(Test-Path $registry)) { New-Item -Path $registry -Force | Out-Null }
        foreach ($font in $fonts) {
            $dest = Join-Path $fontDir $font.Name
            Copy-Item -LiteralPath $font.FullName -Destination $dest -Force
            New-ItemProperty -Path $registry -Name $font.Name -Value $dest -PropertyType String -Force | Out-Null
        }
    } finally {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}

function Initialize-ChezmoiConfig {
    $config = chezmoi execute-template '{{ .chezmoi.configFile }}'
    if ($LASTEXITCODE -ne 0 -or !$config) { throw 'Could not locate the chezmoi configuration' }
    if (Test-Path -LiteralPath $config) {
        $source = chezmoi source-path
        if ($LASTEXITCODE -ne 0) { throw 'Cannot read the existing chezmoi source' }
        if ($source -ne (Join-Path $DotfilesDir 'home')) {
            Write-Warning "Keeping your chezmoi config. Set sourceDir to $DotfilesDir in $config for cm and cmg."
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

function Install-Dotfiles {
    if ($DryRun) {
        Write-Host "[dry-run] check chezmoi config, apply $DotfilesDir and check redirected PowerShell profile"
        return
    }
    if (!(Get-Command chezmoi -ErrorAction SilentlyContinue)) { throw 'chezmoi is required for configuration' }
    Initialize-ChezmoiConfig
    chezmoi --source $DotfilesDir --less-interactive apply
    if ($LASTEXITCODE -ne 0) { throw 'chezmoi apply failed' }
    Connect-PowerShellProfile $PROFILE.CurrentUserCurrentHost
}

function Write-PostInstall {
    if ($script:InstallFailures.Count) {
        $script:InstallFailures | ForEach-Object { Write-Warning $_ }
        throw 'Dotfiles installation incomplete'
    }
    if ($DryRun) { Write-Host 'Preview complete. No changes made.'; return }
    if (!$LinksOnly) { New-Item -ItemType Directory -Path (Join-Path $env:USERPROFILE 'repos') -Force | Out-Null }
    Write-Host 'Open a new PowerShell 7 session in Rex or Windows Terminal.'
}

function Main {
    if (!$DryRun -and !$IsWindows) { throw 'Use this installer on Windows or pass -DryRun' }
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
