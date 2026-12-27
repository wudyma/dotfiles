# Cache only filenames, never executable paths. A directory timestamp change
# invalidates its row, and PATH order is applied afresh in every shell.
function Get-DotfilesTools([string]$CacheDirectory = [Environment]::GetFolderPath('LocalApplicationData')) {
    $names = 'nvim','eza','bat','claude','fzf','fd','ghq','zoxide','starship'
    $cache = [IO.Path]::Combine($CacheDirectory, 'dotfiles', 'powershell', 'tools.txt')
    $known = @{}
    $tools = @{}
    $rows = [Collections.Generic.List[string]]::new()
    $rows.Add("v1 $names")
    if ($CacheDirectory -and [IO.File]::Exists($cache)) {
        try {
            $lines = [IO.File]::ReadAllLines($cache)
            if ($lines[0] -eq $rows[0]) {
                foreach ($line in $lines) {
                    $key, $files = $line.Split('|', 2)
                    $known[$key] = $files
                }
            }
        } catch { Write-Verbose "Cannot read $cache. $_" }
    }
    $dirty = $false
    foreach ($dir in $env:Path.Split(';')) {
        if (!$dir -or ![IO.Path]::IsPathFullyQualified($dir)) { continue }
        try { $info = [IO.DirectoryInfo]::new($dir) } catch { continue }
        if (!$info.Exists) { continue }
        $key = "$($info.LastWriteTimeUtc.Ticks) $dir"
        if (!$known.ContainsKey($key)) {
            $dirty = $true
            $found = foreach ($name in $names) {
                foreach ($ext in '.ps1', '.exe', '.cmd', '.bat', '.com') {
                    if ([IO.File]::Exists([IO.Path]::Combine($dir, "$name$ext"))) {
                        "$name$ext"
                        break
                    }
                }
            }
            $known[$key] = $found -join ' '
        }
        $rows.Add("$key|$($known[$key])")
        if (!$known[$key]) { continue }
        foreach ($file in $known[$key].Split(' ')) {
            if ($file -notmatch '^([a-z]+)\.(ps1|exe|cmd|bat|com)$') { continue }
            $name = $Matches[1]
            $path = [IO.Path]::Combine($dir, $file)
            if (!$tools.ContainsKey($name) -and [IO.File]::Exists($path)) { $tools[$name] = $path }
        }
    }
    if ($dirty -and $CacheDirectory) {
        $temp = "$cache.$PID.tmp"
        try {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($cache))
            [IO.File]::WriteAllLines($temp, $rows)
            [IO.File]::Move($temp, $cache, $true)
        } catch { Write-Verbose "Cannot update $cache. $_" }
        finally { if ([IO.File]::Exists($temp)) { Remove-Item -LiteralPath $temp -ErrorAction Ignore } }
    }
    return $tools
}

if ($IsWindows) { $dotfilesTools = Get-DotfilesTools }

function Find-DotfilesTool([string]$Name) {
    if (!$IsWindows) {
        if (Get-Command $Name -ErrorAction Ignore) { return $Name }
        return
    }
    $items = $ExecutionContext.SessionState.InvokeProvider.Item
    if ($items.Exists("Function:$Name") -or $items.Exists("Alias:$Name")) {
        return $Name
    }
    return $dotfilesTools[$Name]
}

function Get-DotfilesInit([string]$Command, [string[]]$Arguments) {
    if (!$Command.EndsWith('.exe', [StringComparison]::OrdinalIgnoreCase)) {
        return (& $Command @Arguments | Out-String)
    }

    # Store only full initialization scripts. Starship's short form would
    # launch a second process every time the cached script was evaluated.
    $exe = [IO.FileInfo]::new($Command)
    $local = [Environment]::GetFolderPath('LocalApplicationData')
    if (!$local) { return (& $Command @Arguments | Out-String) }
    $dir = [IO.Path]::Combine($local, 'dotfiles', 'powershell')
    $cache = [IO.Path]::Combine($dir, "$($exe.Name).ps1")
    $key = "v1|$($exe.FullName)|$($exe.Length)|$($exe.LastWriteTimeUtc.Ticks)|$Arguments"
    if ($exe.Name -eq 'zoxide.exe') {
        $vars = [Environment]::GetEnvironmentVariables()
        $options = @($vars.Keys -like '_ZO_*')
        [Array]::Sort($options)
        foreach ($option in $options) {
            $key += "|$option=$($vars[$option])"
        }
    }
    $header = '# ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($key)) + [Environment]::NewLine
    if ([IO.File]::Exists($cache)) {
        try {
            $saved = [IO.File]::ReadAllText($cache)
            if ($saved.Length -gt $header.Length -and $saved.StartsWith($header, [StringComparison]::Ordinal)) {
                return $saved.Substring($header.Length)
            }
        } catch { Write-Verbose "Cannot read $cache. $_" }
    }
    $code = & $Command @Arguments | Out-String
    if ($LASTEXITCODE -ne 0 -or !$code.Trim()) { return }
    $temp = "$cache.$PID.tmp"
    try {
        [void][IO.Directory]::CreateDirectory($dir)
        [IO.File]::WriteAllText($temp, $header + $code)
        [IO.File]::Move($temp, $cache, $true)
    } catch { Write-Verbose "Cannot update $cache. $_" }
    finally { if ([IO.File]::Exists($temp)) { Remove-Item -LiteralPath $temp -ErrorAction Ignore } }
    return $code
}
