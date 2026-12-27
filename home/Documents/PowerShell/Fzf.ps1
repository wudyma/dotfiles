function Select-DotfilesProject {
    $directory = & (Join-Path $env:USERPROFILE '.config/ghq/pick.ps1')
    if ($directory -and (Test-Path -LiteralPath $directory -PathType Container)) {
        Set-Location -LiteralPath $directory
    }
}

if (!${function:Find-DotfilesTool}) { . "$PSScriptRoot/Startup.ps1" }
if (!(Find-DotfilesTool fzf)) { return }
# Resolve the module only on first use. Keep Emacs defaults if it is missing.
function Initialize-DotfilesFzf {
    if (Get-Module PSFzf) { return $true }
    try {
        Import-Module PSFzf -Global -ErrorAction Stop
        return $true
    } catch {
        Set-PSReadLineKeyHandler -Chord Ctrl+t -Function SwapCharacters
        Set-PSReadLineKeyHandler -Chord Ctrl+r -Function ReverseSearchHistory
        return $false
    }
}
Set-PSReadLineKeyHandler -Chord Ctrl+t -BriefDescription 'Fzf Provider Select' -ScriptBlock {
    if (Initialize-DotfilesFzf) { PSFzf\Invoke-FzfPsReadlineHandlerProvider }
    else { [Microsoft.PowerShell.PSConsoleReadLine]::SwapCharacters() }
}
Set-PSReadLineKeyHandler -Chord Ctrl+r -BriefDescription 'Fzf Reverse History Select' -ScriptBlock {
    if (Initialize-DotfilesFzf) { PSFzf\Invoke-FzfPsReadlineHandlerHistory }
    else { [Microsoft.PowerShell.PSConsoleReadLine]::ReverseSearchHistory() }
}
if (Find-DotfilesTool fd) {
    Set-PSReadLineKeyHandler -Chord Alt+c -ScriptBlock {
        $directory = fd --type directory --hidden --exclude .git --color never |
            fzf --no-multi --height=45% --layout=reverse --prompt='cd › '
        if ($directory -and (Test-Path -LiteralPath $directory -PathType Container)) {
            Set-Location -LiteralPath $directory
            [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
        }
    }
}
if ((Find-DotfilesTool ghq) -and
    [IO.File]::Exists("$env:USERPROFILE/.config/ghq/pick.ps1")) {
    Set-PSReadLineKeyHandler -Chord Ctrl+f,Ctrl+] -ScriptBlock {
        Select-DotfilesProject
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
}
