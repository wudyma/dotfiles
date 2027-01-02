# Loaded by tests/test_windows.ps1 with a temporary profile.
& {
    # Use a local archive and an in-memory HKCU font key on every platform.
    $root = Join-Path $testRoot 'font upgrade'
    $local = $env:LOCALAPPDATA
    $env:LOCALAPPDATA = Join-Path $root 'local'
    try {
        $src = Join-Path $PSScriptRoot '../../install'
        $spec = Get-Content -Raw (Join-Path $src 'packages/maple-mono.json') | ConvertFrom-Json -AsHashtable
        New-Item -ItemType Directory -Path "$root/packages","$root/faces","$root/lib" -Force | Out-Null
        Copy-Item -LiteralPath "$src/install.ps1" -Destination $root
        Copy-Item -LiteralPath "$src/lib/windows" -Destination "$root/lib" -Recurse
        . "$root/install.ps1"
        $zip = Join-Path $root $spec.archive
        foreach ($name in @($spec.files.Keys)) {
            $file = Join-Path "$root/faces" $name
            Set-Content -LiteralPath $file -Value $name
            $spec.files[$name] = (Get-FileHash -LiteralPath $file).Hash
        }
        [IO.Compression.ZipFile]::CreateFromDirectory("$root/faces", $zip)
        $spec.sha256 = (Get-FileHash -LiteralPath $zip).Hash
        $spec | ConvertTo-Json | Set-Content "$root/packages/maple-mono.json"
        $dir = Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/Fonts'
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        $static = Join-Path $dir 'MapleMono-NF-CN-Bold.ttf'
        Set-Content $static 'static'
        $rawFont = $static.Replace($env:LOCALAPPDATA, '%LOCALAPPDATA%')
        $store = [pscustomobject]@{
            Values = @{old = $rawFont; other = 'unrelated.ttf'}
            Kinds = @{old = [Microsoft.Win32.RegistryValueKind]::ExpandString}
            FailWrite = $true
        }
        $store | Add-Member ScriptMethod GetValueNames { @($this.Values.Keys) }
        $store | Add-Member ScriptMethod GetValueKind { param($n) $this.Kinds[$n] }
        $store | Add-Member ScriptMethod GetValue {
            param($n, $default, $options)
            if (!$options -and $this.Kinds[$n] -eq 'ExpandString') {
                return [Environment]::ExpandEnvironmentVariables($this.Values[$n])
            }
            $this.Values[$n]
        }
        $store | Add-Member ScriptMethod SetValue {
            param($n,$v,$kind)
            if ($this.FailWrite -and $n -like '*Italic*') { throw 'simulated registration error' }
            $this.Values[$n] = $v
            $this.Kinds[$n] = $kind
        }
        $store | Add-Member ScriptMethod DeleteValue { param($n) $this.Values.Remove($n); $this.Kinds.Remove($n) }
        $store | Add-Member ScriptMethod Dispose {}
        function Open-UserFontKey { $store }
        function Invoke-WebRequest($Uri, $OutFile) { Copy-Item -LiteralPath "$root/$($spec.archive)" -Destination $OutFile }
        $failed = $false
        try { Install-NerdFont } catch { $failed = $_.Exception.Message -match 'simulated registration error' }
        Assert ($failed -and $store.Values.old -eq $rawFont -and $store.Values.Count -eq 2) 'registry rollback'
        Assert ($store.Kinds.old -eq 'ExpandString' -and $store.GetValue('old') -eq $static) 'lost registration type'
        Assert ((Test-Path $static) -and @(Get-ChildItem $dir).Count -eq 1) 'font file rollback'
        $store.FailWrite = $false
        Install-NerdFont
        Assert (!(Test-Path $static) -and !$store.Values.old -and $store.Values.other) 'static font migration'
        Assert (Test-Path "$env:LOCALAPPDATA/dotfiles/font-backups/*/MapleMono-NF-CN-Bold.ttf") 'missing backup'
        $registryFiles = Get-ChildItem "$env:LOCALAPPDATA/dotfiles/font-backups/*/registry.json"
        Assert ($registryFiles.Count -eq 2) 'missing registry backup on upgrade or rollback'
        foreach ($registryFile in $registryFiles) {
            $saved = Get-Content -Raw -LiteralPath $registryFile.FullName | ConvertFrom-Json
            Assert ($saved.old.value -ceq $rawFont -and $saved.old.kind -eq 'ExpandString') 'lost raw registration in backup'
        }
        function Invoke-WebRequest { throw 'downloaded an installed font again' }
        $store.Values.Remove('MapleMono-NF-CN[wght].ttf')
        Install-NerdFont
        foreach ($name in $spec.files.Keys) {
            Assert ($store.Values[$name] -eq (Join-Path $dir $name)) 'font registration'
            Assert ((Get-FileHash -LiteralPath $store.Values[$name]).Hash -eq $spec.files[$name]) 'font digest'
        }
        & {
            function Get-Item($LiteralPath) {
                Assert ($LiteralPath -eq 'HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts') 'font registry path'
                $store
            }
            $query = Join-Path $PSScriptRoot '../../home/.chezmoitemplates/inventory/font-registrations.ps1'
            $registered = @(& $query)
            Assert ($registered.Count -eq 2) 'expected two user font registrations'
            foreach ($name in $spec.files.Keys) { Assert ($name -in $registered) 'missing registered face' }
            $store.Values[$name] = 'elsewhere.ttf'
            Assert ($name -notin @(& $query)) 'accepted a registration in a different folder'
        }
    } finally { $env:LOCALAPPDATA = $local }
}

& {
    function Install-Packages {}
    function Install-PromptModules {}
    function Install-NerdFont { throw 'simulated lock' }
    function Install-Dotfiles { $script:Applied = $true }
    $script:Applied = $false
    $failed = $false
    try { Main } catch { $failed = $_ -match 'installation incomplete' }
    Assert ($script:Applied -and $failed) 'font failure skipped deployment or went unreported'
    $script:InstallFailures.Clear()
    $script:Applied = $false
    $FontsOnly = $true
    $failed = $false
    try { Main } catch { $failed = $_ -match 'simulated lock' }
    Assert (!$script:Applied -and $failed) 'fonts-only failure did not stop'
}
