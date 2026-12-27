# A long-running Rex server can pass an older PATH to a new shell.
# Keep process-specific entries first and never copy them into the registry.
param([string[]]$AdditionalPaths)
if (!$AdditionalPaths) {
    if (!$IsWindows) { return }
    $AdditionalPaths = @([Environment]::GetEnvironmentVariable('Path', 'Machine'),
                         [Environment]::GetEnvironmentVariable('Path', 'User'))
}
$seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
$entries = foreach ($entry in (@($env:Path) + $AdditionalPaths) -split ';') {
    if ($entry -and $seen.Add($entry.Replace('/', '\').TrimEnd('\'))) { $entry }
}
$env:Path = $entries -join ';'
