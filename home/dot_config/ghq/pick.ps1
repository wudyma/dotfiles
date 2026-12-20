# Match the Unix picker. Windows Git may return / where ghq uses \.
$seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$roots = @(ghq root --all | ForEach-Object { $_.Replace('\', '/').TrimEnd('/') + '/' })
$rows = @(
    if (Get-Command chezmoi -ErrorAction SilentlyContinue) {
        $dots = chezmoi git -- rev-parse --show-toplevel 2>$null
        if ($LASTEXITCODE -eq 0 -and $dots -and $seen.Add($dots.Replace('\', '/'))) {
            "$dots`t  dotfiles`tchezmoi"
        }
    }
    foreach ($directory in (ghq list -p)) {
        $relative = $directory.Replace('\', '/')
        if (!$seen.Add($relative)) { continue }
        foreach ($root in $roots) {
            if ($relative.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) {
                $relative = $relative.Substring($root.Length)
                break
            }
        }
        $name = [IO.Path]::GetFileName($relative)
        $owner = [IO.Path]::GetDirectoryName($relative).Replace('\', '/') -replace '^github\.com/', ''
        "$directory`t  $name`t$owner"
    }
)
if (!$rows.Count) { return }
$selection = $rows | fzf --delimiter='\t' --with-nth=2.. --no-multi --height=45% --layout=reverse `
    --tabstop=24 --border --header-first --header='◇  Projects' --prompt='❯ '
if ($LASTEXITCODE -eq 0 -and $selection) { ($selection -split "`t", 2)[0] }
