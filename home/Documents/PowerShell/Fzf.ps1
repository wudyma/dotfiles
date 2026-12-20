function Select-DotfilesProject {
    $directory = & (Join-Path $env:USERPROFILE '.config/ghq/pick.ps1')
    if ($directory -and (Test-Path -LiteralPath $directory -PathType Container)) {
        Set-Location -LiteralPath $directory
    }
}

if (!(Get-Command fzf -ErrorAction SilentlyContinue)) { return }
if (Get-Module -ListAvailable -Name PSFzf) {
    try {
        Import-Module PSFzf -ErrorAction Stop
        Set-PsFzfOption -PSReadlineChordProvider 'Ctrl+t' -PSReadlineChordReverseHistory 'Ctrl+r'
    } catch {
        Write-Warning "PSFzf unavailable. $_"
    }
}
if (Get-Command fd -ErrorAction SilentlyContinue) {
    Set-PSReadLineKeyHandler -Chord Alt+c -ScriptBlock {
        $directory = fd --type directory --hidden --exclude .git --color never |
            fzf --no-multi --height=45% --layout=reverse --prompt='cd › '
        if ($directory -and (Test-Path -LiteralPath $directory -PathType Container)) {
            Set-Location -LiteralPath $directory
            [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
        }
    }
}
if ((Get-Command ghq -ErrorAction SilentlyContinue) -and
    (Test-Path -LiteralPath (Join-Path $env:USERPROFILE '.config/ghq/pick.ps1') -PathType Leaf)) {
    Set-PSReadLineKeyHandler -Chord Ctrl+f,Ctrl+] -ScriptBlock {
        Select-DotfilesProject
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
}
