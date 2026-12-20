function Select-DotfilesProject {
    $directory = ghq list -p | fzf --no-multi --height=45% --layout=reverse --prompt='repo › '
    if ($directory -and (Test-Path -LiteralPath $directory -PathType Container)) {
        Set-Location -LiteralPath $directory
    }
}

if (!(Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue)) { return }
Set-PSReadLineOption -EditMode Emacs -BellStyle None -Colors @{
    Command = '#95D9B4'
    Parameter = '#B6DCFA'
    String = '#F2C681'
    Operator = '#60E1EE'
    Comment = '#899EB4'
    Error = '#FF889B'
}
if ((Get-Command Set-PSReadLineOption).Parameters.ContainsKey('PredictionViewStyle') -and
    $Host.UI.SupportsVirtualTerminal -and ![Console]::IsOutputRedirected) {
    Set-PSReadLineOption -PredictionSource History -PredictionViewStyle InlineView -Colors @{
        InlinePrediction = '#71849B'
    }
}
Set-PSReadLineKeyHandler -Chord Ctrl+a -Function BeginningOfLine
Set-PSReadLineKeyHandler -Chord Ctrl+e -Function EndOfLine
Set-PSReadLineKeyHandler -Chord Ctrl+d -Function DeleteChar
Set-PSReadLineKeyHandler -Chord Ctrl+l -Function ClearScreen
Set-PSReadLineKeyHandler -Chord RightArrow -Function ForwardChar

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
if (Get-Command ghq -ErrorAction SilentlyContinue) {
    Set-PSReadLineKeyHandler -Chord Ctrl+f,Ctrl+] -ScriptBlock {
        Select-DotfilesProject
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
}
