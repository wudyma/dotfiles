if (!(Get-Command Set-PSReadLineOption -ErrorAction SilentlyContinue)) { return }
Set-PSReadLineOption -EditMode Emacs -BellStyle None
if ((Get-Command Set-PSReadLineOption).Parameters.ContainsKey('PredictionViewStyle') -and
    $Host.UI.SupportsVirtualTerminal -and ![Console]::IsOutputRedirected) {
    Set-PSReadLineOption -PredictionSource History -PredictionViewStyle InlineView
}
Set-PSReadLineKeyHandler -Chord Ctrl+a -Function BeginningOfLine
Set-PSReadLineKeyHandler -Chord Ctrl+e -Function EndOfLine
Set-PSReadLineKeyHandler -Chord Ctrl+d -Function DeleteChar
Set-PSReadLineKeyHandler -Chord Ctrl+l -Function ClearScreen
Set-PSReadLineKeyHandler -Chord RightArrow -Function ForwardChar

$fzfFile = "$PSScriptRoot/Fzf.ps1"
if ('fzf' -notin $dotfilesDisabled -and [IO.File]::Exists($fzfFile)) { . $fzfFile }
