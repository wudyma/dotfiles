function which($command) {
    Get-Command -Name $command -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Path -ErrorAction SilentlyContinue
}
function ln($link, $target) { New-Item -ItemType SymbolicLink -Path $link -Target $target }

function cm {
    if ($args[0] -eq 'tools') {
        switch ($args -join ' ') {
            'tools'         { chezmoi execute-template '{{ template `tools` . }}' }
            'tools --all'   { chezmoi execute-template '{{ template `tools` (set . `toolsMode` `all`) }}' }
            'tools --check' { chezmoi execute-template '{{ template `tools` (set . `toolsMode` `check`) }}' }
            default { throw 'Usage: cm tools [--all | --check]' }
        }
    } elseif ($args[0] -eq 'fonts') {
        switch ($args -join ' ') {
            'fonts'         { chezmoi execute-template '{{ template `fonts` . }}' }
            'fonts --check' { chezmoi execute-template '{{ template `fonts` (set . `fontsMode` `check`) }}' }
            'fonts --update' {
                $repo = chezmoi execute-template '{{ .chezmoi.config.sourceDir }}'
                if ($LASTEXITCODE -ne 0 -or !$repo) { throw 'Cannot resolve the chezmoi source directory' }
                pwsh -NoProfile -File (Join-Path $repo 'install/install.ps1') -FontsOnly
            }
            default { throw 'Usage: cm fonts [--check | --update]' }
        }
    } elseif ($args[0] -eq 'diff' -and (chezmoi execute-template '{{ template `cm-diff` . }}') -eq 'plain') {
        chezmoi --no-pager @args
    } else {
        chezmoi @args
    }
}
function cmg {
    $repo = chezmoi git -- rev-parse --show-toplevel
    if ($LASTEXITCODE -eq 0 -and $repo) { lazygit -p $repo @args }
}

$dotfilesDisabled = @()
if ([IO.File]::Exists("$PSScriptRoot/Integrations.ps1")) { . "$PSScriptRoot/Integrations.ps1" }
. "$PSScriptRoot/Startup.ps1"
$dotfilesNvim = Find-DotfilesTool nvim
if ($dotfilesNvim) {
    if (!$env:EDITOR) { $env:EDITOR = 'nvim' }
    if (!$env:VISUAL) { $env:VISUAL = $env:EDITOR }
    if ('nvim' -notin $dotfilesDisabled) { Set-Alias vim nvim }
}
if ('eza' -notin $dotfilesDisabled -and (Find-DotfilesTool eza)) {
    function eza_ls  { eza --color=auto --icons=auto @args }
    function eza_la  { eza --color=auto --icons=auto -a @args }
    function eza_ll  { eza --color=auto --icons=auto -lg @args }
    function eza_lla { eza --color=auto --icons=auto -lag @args }
    Set-Alias ls eza_ls
    Set-Alias la eza_la
    Set-Alias ll eza_ll
    Set-Alias lla eza_lla
}
if ('bat' -notin $dotfilesDisabled -and (Find-DotfilesTool bat)) { Set-Alias cat bat }
if ('claude' -notin $dotfilesDisabled -and (Find-DotfilesTool claude)) { Set-Alias c claude }
if ($env:ProgramFiles) { Set-Alias grep findstr }
if ('git' -in $dotfilesDisabled) { return }
if ($env:ProgramFiles) {
    foreach ($tool in 'tig', 'less') {
        $toolPath = "$env:ProgramFiles\Git\usr\bin\$tool.exe"
        if ([IO.File]::Exists($toolPath)) { Set-Alias $tool $toolPath }
    }
}

# Keep PowerShell's gc, gl, gp, gm, gcm and gcb aliases intact.
Set-Alias g git
function gst   { git status @args }
function gss   { git status --short @args }
function gsb   { git status --short --branch @args }
function ga    { git add @args }
function gaa   { git add --all @args }
function gapa  { git add --patch @args }
function gb    { git branch @args }
function gba   { git branch --all @args }
function gco   { git checkout @args }
function gsw   { git switch @args }
function gswc  { git switch --create @args }
function gcommit { git commit --verbose @args }
function gcmsg { git commit --message @args }
function gcam  { git commit --all --message @args }
function gd    { git diff @args }
function gdca  { git diff --cached @args }
function gds   { git diff --staged @args }
function gf    { git fetch @args }
function gpull { git pull @args }
function gpr   { git pull --rebase @args }
function gpush { git push @args }
function gmerge { git merge @args }
function glo   { git log --oneline --decorate @args }
function glog  { git log --oneline --decorate --graph @args }
function grb   { git rebase @args }
function grv   { git remote --verbose @args }
function gsta  { git stash push @args }
function gstp  { git stash pop @args }
function gwt   { git worktree @args }
function grt {
    $root = git rev-parse --show-toplevel
    if ($LASTEXITCODE -eq 0 -and $root) { Set-Location -LiteralPath $root }
}
