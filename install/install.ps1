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

. "$PSScriptRoot/lib/windows/Codex.ps1"
. "$PSScriptRoot/lib/windows/Fonts.ps1"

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
    if (!(Get-Command ghq -CommandType Application -ErrorAction SilentlyContinue)) {
        Write-Warning 'ghq not found on PATH. Check winget list --id x-motemen.ghq --exact.'
        return
    }
    try {
        $root = ghq root
        if ($LASTEXITCODE -ne 0 -or !$root) { throw 'Could not resolve ghq root.' }
        $default = Join-Path $env:USERPROFILE 'repos'
        if ([IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($root)) -eq $default) {
            New-Item -ItemType Directory -Path $default -Force | Out-Null
        }
        Write-Host "ghq root: $root"
    } catch { Write-Warning "Skipped ghq root setup. $_" }
}

function Install-Dotfiles {
    if ($DryRun) {
        Write-Host '[dry-run] check the WinGet Codex CLI and repair its user PATH if needed'
        Write-Host "[dry-run] check chezmoi config, apply $DotfilesDir and check redirected PowerShell profile"
        return
    }
    & (Join-Path $DotfilesDir 'home/Documents/PowerShell/Path.ps1')
    try {
        Repair-CodexPath
        $codex = Get-Command codex -CommandType Application -ErrorAction SilentlyContinue
        if ($codex) {
            Write-Host "Codex CLI: $($codex.Path)"
        } elseif (!$LinksOnly) {
            Register-Failure 'Codex CLI was not found. Check winget list --id OpenAI.Codex --exact.'
        }
    } catch { Register-Failure "Could not repair Codex. $_" }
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
        try { Install-NerdFont }
        catch { Register-Failure "Font setup failed. Close apps using the font and retry with -FontsOnly. $_" }
    }
    Install-Dotfiles
    Write-PostInstall
}

if ($MyInvocation.InvocationName -ne '.') { Main }
