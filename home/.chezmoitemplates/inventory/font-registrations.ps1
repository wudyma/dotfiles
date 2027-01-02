$key = Get-Item -LiteralPath 'HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts' -ErrorAction SilentlyContinue
if ($key) {
    $dir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
    foreach ($name in $key.GetValueNames()) {
        if ($name -like 'MapleMono-*' -and $key.GetValue($name) -eq (Join-Path $dir $name)) { $name }
    }
}
