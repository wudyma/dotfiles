# fzf shell integration (Ctrl-R history, Ctrl-T files, Alt-C cd). Only for
# interactive shells (these bind zle widgets). Prefer sourcing only
# key-bindings.zsh so Tab completion is untouched, matching fish (whose
# fzf.fish doesn't override Tab). Fall back to `fzf --zsh` (which also
# installs completion) if the shell dir is absent.
# The upstream bindings restore ZLE options, which requires a terminal on stdin.
if [[ -o interactive && -t 0 ]] && command -v fzf >/dev/null 2>&1; then
    fzf_shell_dir=""
    if [[ -n ${HOMEBREW_PREFIX:-} ]]; then
        fzf_shell_dir="$HOMEBREW_PREFIX/opt/fzf/shell"
    fi
    if [ -n "$fzf_shell_dir" ] && [ -f "$fzf_shell_dir/key-bindings.zsh" ]; then
        source "$fzf_shell_dir/key-bindings.zsh"
    else
        eval "$(fzf --zsh)" 2>/dev/null
    fi
    unset fzf_shell_dir
fi

# Share the project picker with Fish. Alt-C handles nearby directories.
if [[ -x "$HOME/.config/ghq/pick" ]] && command -v fzf >/dev/null 2>&1 && command -v ghq >/dev/null 2>&1; then
    function fzf_change_directory() {
        local dir
        if dir=$("$HOME/.config/ghq/pick") && [[ -d "$dir" ]]; then
            builtin cd -- "$dir"
        fi
        zle reset-prompt
    }
    zle -N fzf_change_directory
    bindkey '^F' fzf_change_directory
fi
