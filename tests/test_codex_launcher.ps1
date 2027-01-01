# Exercise the actual .cmd chain without invoking Codex or the user's config.
$ErrorActionPreference = 'Stop'
$root = Join-Path ([IO.Path]::GetTempPath()) ('codex test ' + [guid]::NewGuid())
$profileBefore = $env:USERPROFILE
$homeBefore = $env:CODEX_HOME
try {
    $env:USERPROFILE = $root
    $env:CODEX_HOME = $null
    $config = Join-Path $root '.codex/config.toml'
    New-Item -ItemType Directory -Path (Split-Path $config) -Force | Out-Null
    $cmd = Join-Path $root 'codex.cmd'
    Copy-Item (Join-Path $PSScriptRoot '../home/AppData/Local/dotfiles/bin/codex.cmd') $cmd
    Set-Content -Encoding Ascii (Join-Path $root 'codex-winget.cmd') @'
@echo args: %*
@exit /b 17
'@
    function Test-Launch([string]$Name, [string[]]$Arguments, [string[]]$Expected, [string[]]$Absent) {
        $output = & $cmd @Arguments
        if ($LASTEXITCODE -ne 17) { throw "$Name lost the exit code" }
        foreach ($flag in $Expected) {
            if ([regex]::Matches($output, [regex]::Escape($flag)).Count -ne 1) {
                throw "$Name expected one '$flag' in '$output'"
            }
        }
        foreach ($flag in $Absent) {
            if ($output.Contains($flag)) { throw "$Name unexpectedly passed '$flag' in '$output'" }
        }
    }
    $plain = @('--no-daemon', '-c ')
    Test-Launch 'no config' @('resume','--last') @('resume --last') $plain
    $missing = 'C:\Program Files\WindowsApps\OpenAI.Codex_0.0.0.0_test\app\resources\cua_node\bin'
    $notify = 'notify = [ "' + $missing.Replace('\','\\') + '\\node_modules\\@oai\\sky\\bin\\windows\\codex-computer-use.exe", "turn-ended" ]'
    $node = "command = '$missing\node_repl.exe'"
    Set-Content -Encoding Ascii $config $notify
    Test-Launch 'notify only' @() @('--no-daemon','notify=[]') @('node_repl','plugins.')
    Set-Content -Encoding Ascii $config $node
    Test-Launch 'node only' @('fork','--last') @('--no-daemon','node_repl.enabled=false','fork --last') @('notify=')
    Set-Content -Encoding Ascii $config @($notify,$node)
    Test-Launch 'resume' @('resume','--last','some text!') @('--no-daemon','notify=[]','resume --last "some text!"',
        'plugins.browser@openai-bundled.enabled=false','plugins.computer-use@openai-bundled.enabled=false',
        'plugins.unified-computer-use@openai-bundled.enabled=false') @()
    Test-Launch 'explicit mode' @('--no-daemon','resume','--last') @('--no-daemon','resume --last') @()
    Test-Launch 'remote' @('--remote','ws://localhost:1234') @('--remote ws://localhost:1234') $plain
    Test-Launch 'remote equals' @('--remote=ws://localhost:1234') @('--remote=ws://localhost:1234') $plain
    $env:CODEX_HOME = Join-Path $root 'other'
    Test-Launch 'custom home' @('resume') @('resume') $plain
    $env:CODEX_HOME = $null
    Set-Content -Encoding Ascii $config 'notify = ["custom"]'
    Test-Launch 'unrelated config' @('--version') @('--version') $plain
    if (Get-Command chezmoi -CommandType Application -ErrorAction SilentlyContinue) {
        # Use a separate destination and state. Never apply to the real profile.
        $destination = Join-Path $root 'destination'
        $bin = Join-Path $destination 'AppData/Local/dotfiles/bin'
        $launcher = Join-Path $bin 'codex.cmd'
        New-Item -ItemType Directory -Path $bin -Force | Out-Null
        $configFile = Join-Path $root 'chezmoi.toml'
        New-Item -ItemType File -Path $configFile | Out-Null
        $options = @('--source', (Split-Path $PSScriptRoot -Parent), '--destination', $destination,
            '--config', $configFile, '--persistent-state', (Join-Path $root 'state.boltdb'), '--no-pager', '--no-tty')
        $managed = chezmoi @options managed --include=files
        if ($LASTEXITCODE -or ($managed -match 'dotfiles[/\\]bin[/\\]codex[.]cmd$')) {
            throw 'Fallback launcher selected before WinGet setup'
        }
        New-Item -ItemType File -Path (Join-Path $bin 'codex-winget.cmd') | Out-Null
        Copy-Item -LiteralPath $cmd -Destination $launcher
        $clean = chezmoi @options diff --include=files $launcher
        if ($LASTEXITCODE -or $clean) { throw 'Managed launcher should match the source' }
        Add-Content -Encoding Ascii -LiteralPath $launcher -Value 'rem local edit'
        $diff = chezmoi @options diff --include=files $launcher
        if ($LASTEXITCODE -or !($diff -match 'local edit')) { throw 'Missing local launcher diff' }
    }
    Write-Host 'Codex launcher tests passed.'
} finally {
    $env:USERPROFILE = $profileBefore
    $env:CODEX_HOME = $homeBefore
    $resolved = (Resolve-Path -LiteralPath $root).ProviderPath
    if ($resolved -eq $root -and (Split-Path $resolved -Parent) -eq ([IO.Path]::GetTempPath()).TrimEnd('\')) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
