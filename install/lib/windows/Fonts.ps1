function Open-UserFontKey {
    [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts')
}

function Install-NerdFont {
    if ($NoFonts) { return }
    $spec = Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot '../../packages/maple-mono.json') | ConvertFrom-Json -AsHashtable
    $label = "Maple Mono NF CN VF $($spec.version)"
    if ($DryRun) { Write-Host "[dry-run] verify and upgrade $label for the current user"; return }

    $fontDir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
    $previous = @(Get-ChildItem -LiteralPath $fontDir -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match $spec.legacy })
    $replace = $false
    foreach ($name in $spec.files.Keys) {
        $file = Get-Item -LiteralPath (Join-Path $fontDir $name) -ErrorAction SilentlyContinue
        if ($file.LinkType -or $file.PSIsContainer) { throw "Expected a regular font file: $name" }
        if (!$file -or (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash -ne $spec.files[$name]) {
            $replace = $true
        }
    }
    if ($replace) {
        foreach ($name in $spec.files.Keys) {
            $previous += @(Get-Item -LiteralPath (Join-Path $fontDir $name) -ErrorAction SilentlyContinue)
        }
    }
    if ($previous | Where-Object LinkType) { throw "Check linked fonts before upgrading $label" }

    $temp = Join-Path ([IO.Path]::GetTempPath()) ('dotfiles-font-' + [guid]::NewGuid())
    $registry = Open-UserFontKey
    try {
        if ($replace) {
            New-Item -ItemType Directory -Path $temp | Out-Null
            $zip = Join-Path $temp $spec.archive
            $url = "https://github.com/subframe7536/maple-font/releases/download/v$($spec.version)/$($spec.archive)"
            Invoke-WebRequest -Uri $url -OutFile $zip
            if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $spec.sha256) {
                throw "$label archive checksum mismatch"
            }
            Expand-Archive -LiteralPath $zip -DestinationPath $temp
            foreach ($name in $spec.files.Keys) {
                if ((Get-FileHash -LiteralPath (Join-Path $temp $name) -Algorithm SHA256).Hash -ne $spec.files[$name]) {
                    throw "Checksum mismatch for $name"
                }
            }
        }

        # Keep unrelated registrations, even if their display names are similar.
        $oldValues = @{}
        foreach ($key in $registry.GetValueNames()) {
            $value = $registry.GetValue($key)
            if ($value -in $previous.FullName) {
                # Compare expanded paths, but keep the original type and variable references.
                $oldValues[$key] = @{
                    kind = $registry.GetValueKind($key).ToString()
                    value = $registry.GetValue($key, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
                }
            }
            if ($key -in $spec.files.Keys -and $value -ne (Join-Path $fontDir $key)) {
                throw "Check the existing font registration for $key"
            }
        }
        $installed = @()
        $registered = @()
        $moved = @()
        try {
            if ($previous.Count) {
                $backup = Join-Path $env:LOCALAPPDATA "dotfiles/font-backups/$([guid]::NewGuid())"
                New-Item -ItemType Directory -Path $backup -Force | Out-Null
                $oldValues | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $backup 'registry.json')
                Write-Host "Previous fonts saved in $backup"
                foreach ($file in $previous) {
                    Move-Item -LiteralPath $file.FullName -Destination $backup
                    $moved += $file.Name
                }
                foreach ($key in $oldValues.Keys) { $registry.DeleteValue($key) }
            }
            if ($replace) {
                New-Item -ItemType Directory -Path $fontDir -Force | Out-Null
                foreach ($name in $spec.files.Keys) {
                    $dest = Join-Path $fontDir $name
                    [IO.File]::Move((Join-Path $temp $name), $dest)
                    $installed += $dest
                }
            }
            foreach ($name in $spec.files.Keys) {
                $dest = Join-Path $fontDir $name
                if ($registry.GetValue($name) -ne $dest) {
                    $registry.SetValue($name, $dest)
                    $registered += $name
                }
            }
        } catch {
            foreach ($name in $registered) { $registry.DeleteValue($name) }
            foreach ($path in $installed) { Remove-Item -LiteralPath $path }
            foreach ($name in $moved) { Move-Item -LiteralPath (Join-Path $backup $name) -Destination $fontDir }
            foreach ($key in $oldValues.Keys) {
                $entry = $oldValues[$key]
                $registry.SetValue($key, $entry.value, [Microsoft.Win32.RegistryValueKind]$entry.kind)
            }
            throw
        }
        Write-Host "$label verified. Restart terminal clients after an upgrade."
    } finally {
        $registry.Dispose()
        if ($replace) { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
    }
}
