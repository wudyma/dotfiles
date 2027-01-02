# shellcheck shell=bash
# No shell startup file downloads code. Bootstrap is always explicit.
install_plugins() {
    header "Installing Oh My Zsh and its plugins"
    local omz_dir="${ZSH:-${XDG_DATA_HOME:-$HOME/.local/share}/oh-my-zsh}"
    if [[ -z ${ZSH:-} && ! -d "$omz_dir" && -d "$HOME/.oh-my-zsh" ]]; then
        omz_dir="$HOME/.oh-my-zsh"
    fi
    local custom_dir="${ZSH_CUSTOM:-$omz_dir/custom}"
    clone_plugin https://github.com/ohmyzsh/ohmyzsh.git "$omz_dir" 3f84a2ae4ab63343890ff90efca6d18b7292dd0f
    # A failed fetch must leave the parent absent so the next run can retry.
    if ! $DRY_RUN && [ ! -f "$omz_dir/oh-my-zsh.sh" ]; then
        if [ -e "$omz_dir" ] || [ -L "$omz_dir" ]; then
            failure "Missing $omz_dir/oh-my-zsh.sh. Back up the existing path and move it aside before retrying."
        fi
        return 0
    fi
    clone_plugin https://github.com/zsh-users/zsh-autosuggestions.git "$custom_dir/plugins/zsh-autosuggestions" 85919cd1ffa7d2d5412f6d3fe437ebdbeeec4fc5
    clone_plugin https://github.com/zsh-users/zsh-syntax-highlighting.git "$custom_dir/plugins/zsh-syntax-highlighting" 2fc57d63067c18b1100ecdbf684fa5baf49459d1
}

clone_plugin() {
    local url="$1" dst="$2" revision="$3" staging
    if [ -e "$dst" ] || [ -L "$dst" ]; then
        info "keeping existing plugin checkout: $dst"
        return
    fi
    if $DRY_RUN; then
        info "[dry-run] install $url at $revision → $dst"
        return
    fi
    mkdir -p "$(dirname "$dst")"
    staging=$(mktemp -d "${dst}.tmp.XXXXXX")
    if git -C "$staging" init -q &&
        git -C "$staging" fetch --depth 1 "$url" "$revision" &&
        git -C "$staging" checkout -q --detach FETCH_HEAD; then
        mv "$staging" "$dst"
    else
        failure "failed to install $url at $revision"
        rm -rf "$staging"
    fi
}
