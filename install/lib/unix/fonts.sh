# shellcheck shell=bash
# ─── Nerd Font ───────────────────────────────────────────────────────────────
font_sha256() {
    if command -v sha256sum >/dev/null; then
        sha256sum < "$1"
    else
        shasum -a 256 < "$1"
    fi | cut -d ' ' -f 1
}

install_nerd_font() (
    if $NO_FONTS; then return; fi
    if [ "$OS" = linux ] && ! $FONTS_ONLY && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        info "Skipping fonts on headless Linux. Set the font on the Rex client."
        return
    fi
    if $DRY_RUN; then
        info "[dry-run] would verify and upgrade Maple Mono NF CN VF for the current user"
        return
    fi

    local manifest="$DOTFILES_DIR/install/packages/maple-mono.json" version archive digest legacy
    local font_dir="$HOME/.local/share/fonts" file name expected work backup='' replace=false
    local -a faces=() previous=() installed=()
    if [ "$OS" = macos ]; then font_dir="$HOME/Library/Fonts"; fi
    version=$(jq -er .version "$manifest")
    archive=$(jq -er .archive "$manifest")
    digest=$(jq -er .sha256 "$manifest")
    legacy=$(jq -er .legacy "$manifest")
    header "Maple Mono NF CN VF $version"
    while read -r name expected; do
        faces+=("$name")
        file="$font_dir/$name"
        if [ -L "$file" ] || { [ -e "$file" ] && [ ! -f "$file" ]; }; then
            err "Expected a regular font file: $file"
            return 1
        fi
        if [ ! -f "$file" ] || [ "$(font_sha256 "$file")" != "$expected" ]; then replace=true; fi
    done < <(jq -r '.files | to_entries[] | [.key, .value] | @tsv' "$manifest")
    [ "${#faces[@]}" -eq 2 ] || { err "Invalid font manifest"; return 1; }

    for file in "$font_dir"/MapleMono-NF-CN-*.ttf; do
        [[ -f $file && ${file##*/} =~ $legacy ]] || continue
        if [ -L "$file" ]; then err "Check linked font before upgrading: $file"; return 1; fi
        previous+=("$file")
    done
    if ! $replace && [ "${#previous[@]}" -eq 0 ]; then info "Already verified"; return; fi

    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
    if $replace; then
        curl -fsSL "https://github.com/subframe7536/maple-font/releases/download/v$version/$archive" -o "$work/$archive"
        if [ "$(font_sha256 "$work/$archive")" != "$digest" ]; then err "Maple Mono archive checksum mismatch"; return 1; fi
        unzip -q "$work/$archive" '*.ttf' -d "$work"
        for name in "${faces[@]}"; do
            expected=$(jq -er --arg name "$name" '.files[$name]' "$manifest")
            if [ "$(font_sha256 "$work/$name")" != "$expected" ]; then err "Checksum mismatch for $name"; return 1; fi
            if [ -f "$font_dir/$name" ]; then previous+=("$font_dir/$name"); fi
        done
    fi

    mkdir -p "$font_dir"
    if [ "${#previous[@]}" -gt 0 ]; then
        local root="${XDG_STATE_HOME:-$HOME/.local/state}/dotfiles/fonts"
        mkdir -p "$root"
        backup=$(mktemp -d "$root/maple.XXXXXXXX")
        info "Previous fonts saved in $backup"
    fi
    # Roll back a partial upgrade, including a failure between the two faces.
    rollback_fonts() {
        local path
        if [ "${#installed[@]}" -gt 0 ]; then
            for path in "${installed[@]}"; do rm -f "$path"; done
        fi
        if [ -n "$backup" ]; then
            for path in "$backup"/*.ttf; do
                if [ -f "$path" ]; then mv "$path" "$font_dir/"; fi
            done
        fi
    }
    trap 'rollback_fonts; rm -rf "$work"' EXIT
    if [ -n "$backup" ]; then
        for file in "${previous[@]}"; do mv "$file" "$backup/"; done
    fi
    if $replace; then
        for name in "${faces[@]}"; do
            installed+=("$font_dir/$name")
            cp "$work/$name" "$font_dir/$name"
        done
    fi
    trap 'rm -rf "$work"' EXIT
    if [ "$OS" = linux ] && command -v fc-cache >/dev/null; then fc-cache -f "$font_dir"; fi
    ok
)
