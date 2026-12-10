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

    # Profile wrappers must forward paths and flags rather than discard them.
    & {
        function eza { $script:EzaArguments = @($args) }
        function starship { '$null = 0' }
        function zoxide { '$null = 0' }
        # Profile startup must tolerate PSReadLine being unavailable.
        function Set-PSReadLineKeyHandler { }
        . (Join-Path $PSScriptRoot '../home/Documents/PowerShell/Microsoft.PowerShell_profile.ps1')
        eza_ll '--all' 'directory with spaces'
        Assert ($script:EzaArguments[-2] -eq '--all') 'eza option was discarded'
        Assert ($script:EzaArguments[-1] -eq 'directory with spaces') 'eza path was split or discarded'
        $previousLocation = Get-Location
        function ghq { 'unused' }
        function peco { $null }
        peco_src
        Assert ((Get-Location).Path -eq $previousLocation.Path) 'cancelled directory picker changed location'
    }
    Write-Host 'Windows installer helper tests passed.'
} finally {
    $env:USERPROFILE = $originalUserProfile
    Remove-Item -LiteralPath $testRoot -Recurse -Force
}
