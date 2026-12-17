function copypath --description 'Copy an absolute path, defaulting to the current directory'
    set -l dest "$PWD"
    if set -q argv[1]
        set dest (path resolve -- "$argv[1]" | string collect); or return
    end
    printf '%s' "$dest" | fish_clipboard_copy
end
