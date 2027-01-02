#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=false
LINKS_ONLY=false
PLUGINS_ONLY=false
FONTS_ONLY=false
NO_FONTS=false
ZSH_DISABLED=false
FISH_DISABLED=false
PREVIEW_DISABLED=false
FAILURES=()

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --dry-run|-n) DRY_RUN=true ;;
            --links-only) LINKS_ONLY=true ;;
            --plugins-only) PLUGINS_ONLY=true ;;
            --fonts-only) FONTS_ONLY=true ;;
            --no-fonts) NO_FONTS=true ;;
            --help|-h)
                echo "Usage: $0 [--dry-run|-n] [--links-only | --plugins-only | --fonts-only] [--no-fonts]"
                echo "  --links-only  Apply configs with chezmoi without installing tools or changing shells."
                echo "  --plugins-only  Install Oh My Zsh and its extra plugins."
                echo "  --fonts-only  Install or upgrade Maple Mono for this user, even on headless Linux."
                echo "  --no-fonts  Leave installed fonts alone."
                exit 0 ;;
            *) err "Unknown option: $1"; exit 2 ;;
        esac
        shift
    done
    if $LINKS_ONLY && $PLUGINS_ONLY; then
        err "Choose either --links-only or --plugins-only"
        exit 2
    fi
    if $FONTS_ONLY && { $LINKS_ONLY || $PLUGINS_ONLY || $NO_FONTS; }; then
        err "Incompatible installer modes"
        exit 2
    fi
    if $DRY_RUN || $LINKS_ONLY; then
        export DOTFILES_SKIP_PDFJS=1
    fi
    if $DRY_RUN; then
        echo "==> Dry-run mode — no changes will be made"
    fi
}

DOTFILES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ─── detect OS ───────────────────────────────────────────────────────────────
detect_os() {
    case "$(uname -s)" in
        Darwin) OS="macos" ;;
        Linux)  OS="linux" ;;
        *)      echo "Unsupported OS: $(uname -s)"; exit 1 ;;
    esac
    case "$(uname -m)" in
        x86_64)        ARCH="x86_64" ;;
        aarch64|arm64) ARCH="arm64" ;;
        *)             ARCH="$(uname -m)" ;;
    esac
}

# ─── helpers ─────────────────────────────────────────────────────────────────
header()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
step()    { printf '  \033[1;33m→\033[0m %s\n' "$*"; }
ok()      { printf '    \033[32m✓\033[0m\n'; }
info()    { printf '    \033[37m%s\033[0m\n' "$*"; }
warn()    { printf '    \033[33m⚠ %s\033[0m\n' "$*"; }
err()     { printf '    \033[31m✗ %s\033[0m\n' "$*"; }

maybe() { if $DRY_RUN; then info "[dry-run] $*"; else "$@"; fi }

failure() {
    FAILURES+=("$*")
    warn "$*"
}

finish() {
    if [ "${#FAILURES[@]}" -gt 0 ]; then
        err "Setup completed with ${#FAILURES[@]} failure(s):"
        printf '  - %s\n' "${FAILURES[@]}"
        return 1
    fi
    if $DRY_RUN; then info "Preview complete; no changes made."
    else info "Requested setup completed successfully."; fi
}

# ─── Homebrew ────────────────────────────────────────────────────────────────
ensure_homebrew() {
    local brew_bin brew_env installer
    # An installed brew may be absent from PATH in a fresh or non-login shell.
    if ! command -v brew &>/dev/null; then
        for brew_bin in /opt/homebrew/bin/brew /usr/local/bin/brew \
            /home/linuxbrew/.linuxbrew/bin/brew "$HOME/.linuxbrew/bin/brew"; do
            if [ -x "$brew_bin" ]; then
                if ! $DRY_RUN; then
                    brew_env=$("$brew_bin" shellenv bash) || return 1
                    eval "$brew_env"
                    command -v brew &>/dev/null || return 1
                fi
                info "homebrew already installed: $brew_bin"
                return
            fi
        done
    fi
    if command -v brew &>/dev/null; then
        info "homebrew already installed: $(brew --prefix)"
        return
    fi

    header "Installing Homebrew"
    if $DRY_RUN; then
        info "[dry-run] would install and activate Homebrew"
        return
    fi
    installer=$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh) || {
        err "Failed to download the Homebrew installer"
        return 1
    }
    /bin/bash -c "$installer"

    # Activate for the current shell session
    if [ "$OS" = "macos" ]; then
        if [ -f /opt/homebrew/bin/brew ]; then
            eval "$(/opt/homebrew/bin/brew shellenv bash)"
        elif [ -f /usr/local/bin/brew ]; then
            eval "$(/usr/local/bin/brew shellenv bash)"
        fi
    else
        if [ -f /home/linuxbrew/.linuxbrew/bin/brew ]; then
            eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv bash)"
        elif [ -f "$HOME/.linuxbrew/bin/brew" ]; then
            eval "$("$HOME/.linuxbrew/bin/brew" shellenv bash)"
        fi
    fi

    if ! command -v brew &>/dev/null; then
        err "Homebrew installed but brew not found in PATH. Restart your shell and re-run."
        exit 1
    fi
    ok
}

# ─── packages (Homebrew on both macOS and Linux) ─────────────────────────────
install_packages() {
    header "Installing packages via Homebrew"

    if command -v chezmoi >/dev/null 2>&1; then
        local disabled
        disabled=$(chezmoi --source "$DOTFILES_DIR" execute-template '{{ get . "disabledTools" | default list | join " " }}') || return 1
        case " $disabled " in *" zsh "*) ZSH_DISABLED=true ;; esac
        case " $disabled " in *" fish "*) FISH_DISABLED=true ;; esac
        case " $disabled " in *" remote-preview "*) PREVIEW_DISABLED=true ;; esac
    fi
    install_package_manifest --formula "$DOTFILES_DIR/install/packages/formulae.txt"
    if [ "$OS" = linux ]; then
        install_package_manifest --formula "$DOTFILES_DIR/install/packages/linux-formulae.txt"
    fi
}

install_package_manifest() {
    local kind="$1" manifest="$2" pkg
    while IFS= read -r pkg || [ -n "$pkg" ]; do
        case "$pkg" in ''|\#*) continue ;; esac
        if [[ "$pkg" == zsh ]] && $ZSH_DISABLED; then continue; fi
        if [[ "$pkg" == fish ]] && $FISH_DISABLED; then continue; fi
        if $DRY_RUN; then
            info "[dry-run] brew install $kind $pkg"
        elif brew list "$kind" "$pkg" &>/dev/null; then
            info "already installed: $pkg"
        else
            brew install "$kind" "$pkg" || failure "brew install $kind $pkg"
        fi
    done < "$manifest"
}

# ─── extra tools (bun, uv, claude) ───────────────────────────────────────────
install_extra_tools() {
    header "Installing extra tools (bun, uv, Claude Code)"

    # bun — fast JS runtime
    if command -v bun &>/dev/null; then
        info "bun already installed"
    else
        step "installing bun"
        if $DRY_RUN; then
            info "[dry-run] curl -fsSL https://bun.sh/install | bash"
        else
            curl -fsSL https://bun.sh/install | bash || failure "failed to install bun"
        fi
    fi

    # uv — fast Python package manager
    if command -v uv &>/dev/null; then
        info "uv already installed"
    else
        step "installing uv"
        if $DRY_RUN; then
            info "[dry-run] curl -LsSf https://astral.sh/uv/install.sh | sh"
        else
            curl -LsSf https://astral.sh/uv/install.sh | sh || failure "failed to install uv"
        fi
    fi

    if [ "$OS" = linux ] && ! $PREVIEW_DISABLED; then
        if $DRY_RUN; then
            info "[dry-run] ensure Python 3.11+ for remote previews"
        else
            export PATH="$HOME/.local/bin:$PATH"
            if ! uv python find --no-project --offline '>=3.11' >/dev/null 2>&1; then
                uv python install 3.12 || failure "failed to install Python for remote previews"
            fi
        fi
    fi

    # claude — Claude Code CLI
    if command -v claude &>/dev/null; then
        info "claude already installed"
    else
        step "installing Claude Code CLI"
        if $DRY_RUN; then
            info "[dry-run] would install @anthropic-ai/claude-code"
        else
            if command -v bun &>/dev/null; then
                bun add -g @anthropic-ai/claude-code || failure "failed to install claude"
            else
                npm install -g @anthropic-ai/claude-code || failure "failed to install claude"
            fi
        fi
    fi
}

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

# ─── recommended tools ───────────────────────────────────────────────────────
install_recommended_tools() {
    if $DRY_RUN; then
        info "[dry-run] would install recommended CLI tools"
        return
    fi
    header "Installing recommended CLI tools"

    local recs=()
    command -v delta &>/dev/null || recs+=("git-delta")
    command -v dust  &>/dev/null || recs+=("dust")
    command -v duf   &>/dev/null || recs+=("duf")
    command -v btm   &>/dev/null || recs+=("bottom")
    command -v xh    &>/dev/null || recs+=("xh")

    if [ ${#recs[@]} -eq 0 ]; then
        info "all recommended tools already installed"
        return
    fi

    for pkg in "${recs[@]}"; do
        step "brew install $pkg"
        brew install "$pkg" || failure "failed to install $pkg"
    done
}

initialize_chezmoi_config() {
    local config source quoted
    if $DRY_RUN; then
        info "[dry-run] check chezmoi source directory and initialize missing config"
        return
    fi
    config=$(chezmoi execute-template '{{ .chezmoi.configFile }}')
    if [ -e "$config" ] || [ -L "$config" ]; then
        source=$(chezmoi execute-template '{{ .chezmoi.config.sourceDir }}')
        if ! [ "$source" -ef "$DOTFILES_DIR" ]; then
            warn "Keeping $config. For cm and cmg, set sourceDir to $DOTFILES_DIR."
        fi
        return 0
    fi
    # A JSON string is also a quoted TOML string, including paths with spaces.
    quoted=$(chezmoi --source "$DOTFILES_DIR" execute-template '{{ .chezmoi.config.sourceDir | toJson }}')
    mkdir -p "$(dirname "$config")"
    (
        umask 077
        set -C
        {
            printf 'sourceDir = %s\n\n[edit]\ncommand = "nvim"\n' "$quoted"
            if command -v delta >/dev/null 2>&1; then
                printf '\n[diff]\npager = "delta"\npagerArgs = ["--line-numbers"]\n'
            fi
        } > "$config"
    )
}

apply_dotfiles() {
    header "Applying dotfiles with chezmoi"
    initialize_chezmoi_config
    # Ask before replacing pre-existing files. Generated after-scripts have no
    # destination file, so --less-interactive treats each new plan as a conflict.
    maybe chezmoi --source "$DOTFILES_DIR" --less-interactive apply --exclude=scripts
    maybe chezmoi --source "$DOTFILES_DIR" apply --include=scripts
    if [ -f "$HOME/.config/ghq/gitconfig" ]; then
        maybe mkdir -p "$HOME/repos"
    fi
    maybe mkdir -p ~/.ssh/config.d ~/.ssh/sockets
    maybe chmod 700 ~/.ssh ~/.ssh/sockets
}

# ─── post-install ────────────────────────────────────────────────────────────
post_install() {
    header "Post-install setup"

    if [ "$OS" = linux ] && ! $PREVIEW_DISABLED; then
        maybe "$HOME/.local/bin/preview" --doctor ||
            warn "Preview dependencies incomplete. Check preview --doctor in a Linux user session."
    fi

    # Set fish as default shell
    if $FISH_DISABLED; then return; fi
    local fish_bin
    fish_bin="$(command -v fish 2>/dev/null || echo "")"
    if [ -n "$fish_bin" ] && [ "${SHELL:-}" != "$fish_bin" ]; then
        step "setting fish as default shell"
        if $DRY_RUN; then
            info "[dry-run] would add $fish_bin to /etc/shells and run chsh -s $fish_bin"
        else
            # Add fish to allowed shells if needed
            if ! grep -qxF "$fish_bin" /etc/shells 2>/dev/null; then
                echo "$fish_bin" | sudo tee -a /etc/shells >/dev/null
            fi
            if chsh -s "$fish_bin"; then
                ok
            else
                failure "chsh failed — run: chsh -s $fish_bin"
            fi
        fi
    elif [ -z "$fish_bin" ]; then
        warn "fish not found on PATH — install it first, then: chsh -s \$(which fish)"
    else
        info "fish is already the default shell"
    fi

    info "Restart your terminal after setup."
}

# No shell startup file downloads code. Bootstrap is always explicit.
install_plugins() {
    header "Installing Oh My Zsh and its plugins"
    local omz_dir="${ZSH:-${XDG_DATA_HOME:-$HOME/.local/share}/oh-my-zsh}"
    if [[ -z ${ZSH:-} && ! -d "$omz_dir" && -d "$HOME/.oh-my-zsh" ]]; then
        omz_dir="$HOME/.oh-my-zsh"
    fi
    local custom_dir="${ZSH_CUSTOM:-$omz_dir/custom}"
    clone_plugin https://github.com/ohmyzsh/ohmyzsh.git "$omz_dir" 3f84a2ae4ab63343890ff90efca6d18b7292dd0f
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

# ─── main ────────────────────────────────────────────────────────────────────
main() {
    parse_args "$@"
    detect_os
    header "Installing dotfiles for $OS ($ARCH)"

    if $LINKS_ONLY; then
        apply_dotfiles
        finish
        return
    fi

    if $PLUGINS_ONLY; then
        install_plugins
        finish
        return
    fi

    if $FONTS_ONLY; then
        install_nerd_font
        finish
        return
    fi

    maybe mkdir -p ~/bin ~/.local/bin

    ensure_homebrew
    install_packages
    install_extra_tools
    install_nerd_font
    install_recommended_tools
    apply_dotfiles
    if ! $ZSH_DISABLED; then install_plugins; fi
    post_install
    finish
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    main "$@"
fi
