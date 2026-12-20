set fish_greeting ""

set -l config_dir (status dirname)
set -l platform (uname)

# Preserve the locale chosen by the OS or remote session.
if test -z "$LANG"
    if test "$platform" = Darwin
        set -gx LANG en_US.UTF-8
    else
        set -gx LANG C.UTF-8
    end
end

# ── Platform dispatch ─────────────────────────────────────────────────
# Must run first: brew shellenv sets PATH so tools like eza/bat/fzf are
# discoverable by the config blocks below.
switch "$platform"
    case Darwin
        source "$config_dir/config-macos.fish"
    case Linux
        source "$config_dir/config-linux.fish"
end

# ── PATH ─────────────────────────────────────────────────────────────
fish_add_path --global --path ~/bin ~/.local/bin ~/.bun/bin ~/.cargo/bin

# ── EZA config ───────────────────────────────────────────────────────
set -gx EZA_CONFIG_DIR "$__fish_config_dir/../eza"

set -gx EDITOR nvim

# Use Fish's native highlighting and history suggestions.
if status is-interactive
    set -g fish_color_command green
    set -g fish_color_error red --bold
    set -g fish_color_keyword yellow
    set -g fish_color_quote yellow
    set -g fish_color_redirection yellow
    set -g fish_color_param normal
    set -g fish_color_option normal
    set -g fish_color_end normal
    set -g fish_color_operator blue
    set -g fish_color_escape cyan
    set -g fish_color_comment black --bold
    set -g fish_color_valid_path --underline
    set -g fish_color_autosuggestion brblack
end

# Local settings have the final say over shared environment defaults.
set -l local_config "$config_dir/config-local.fish"
if test -f "$local_config"
    source "$local_config"
end

# Only environment setup belongs in non-interactive shells.
status is-interactive; or return

# ── Aliases ──────────────────────────────────────────────────────────
if type -q eza
    alias ls eza
    alias la "ls -a"
    alias ll "eza -l -g --icons=auto"
    alias lla "ll -a"
end
alias g git
function cm --wraps chezmoi
    if test (count $argv) -eq 1; and test "$argv[1]" = tools
        chezmoi execute-template '{{ template "tools" . }}'
    else
        chezmoi $argv
    end
end
complete -c cm -n __fish_use_subcommand -a tools -d 'List dotfiles tools and configuration paths'
function cmg --wraps lazygit --description 'Open the chezmoi repository in Lazygit'
    set -l repo (chezmoi git -- rev-parse --show-toplevel); or return
    lazygit -p "$repo" $argv
end
alias c claude
alias claude-yolo "claude --dangerously-skip-permissions"
command -qv nvim && alias vim nvim
if type -q bat
    alias cat bat
end

source "$config_dir/git-shortcuts.fish"
alias x extract
alias take mkcd
alias google 'web_search google'
alias ddg 'web_search duckduckgo'
alias github 'web_search github'
alias bing 'web_search bing'
alias baidu 'web_search baidu'
alias scholar 'web_search scholar'
alias youtube 'web_search youtube'

abbr -a -- md 'mkdir -p'
abbr -a -- rd rmdir
abbr -a -- _ sudo
alias l 'ls -lah'
alias lsa 'ls -lah'
abbr -a -- - 'cd -'
for depth in 2 3 4 5
    set -l dots (string repeat -n (math $depth + 1) .)
    set -l parents (string repeat -n $depth '../' | string trim -r -c /)
    abbr -a --position anywhere -- $dots $parents
end
for index in 1 2 3 4 5 6 7 8 9
    function $index --inherit-variable index
        set -l offset (math 0 - $index)
        set -q dirprev[$offset]; or return 1
        cd -- "$dirprev[$offset]"
    end
end
function d --description 'Show numbered recent directories'
    printf '0\t%s\n' "$PWD"
    for index in 1 2 3 4 5 6 7 8 9
        set -l offset (math 0 - $index)
        set -q dirprev[$offset]; or break
        printf '%d\t%s\n' $index "$dirprev[$offset]"
    end
end

# fzf.fish uses these lower-case variables; preserve local overrides.
if type -q bat; and not set -q fzf_preview_file_cmd
    set -g fzf_preview_file_cmd 'bat --paging=never --style=numbers --color=always --line-range=:500 --'
end
if type -q eza; and not set -q fzf_preview_dir_cmd
    set -g fzf_preview_dir_cmd 'eza --all --color=always --icons=always --'
end

# Load complete vendored plugins after platform PATH and local overrides.
set -l vendor_dir "$config_dir/vendor"
for plugin in fzf bass
    if not contains -- "$vendor_dir/$plugin/functions" $fish_function_path
        set -p fish_function_path "$vendor_dir/$plugin/functions"
    end
    if test -d "$vendor_dir/$plugin/completions"; and not contains -- "$vendor_dir/$plugin/completions" $fish_complete_path
        set -p fish_complete_path "$vendor_dir/$plugin/completions"
    end
    if test "$plugin" = fzf
        # The snippet resets user bindings when sourced a second time.
        type -q fzf; or continue
        set -q _fzf_search_vars_command; and continue
    end
    for snippet in "$vendor_dir/$plugin/conf.d/"*.fish
        source "$snippet"
    end
end

# ── Initialize zoxide and starship ────────────────────────────────────
if type -q zoxide
    zoxide init fish | source
end
if type -q starship
    starship init fish | source
    if not set -q STARSHIP_CONFIG; and test -f "$config_dir/../starship/pulse-narrow.toml"; and functions -q enable_transience
        source "$config_dir/pulse.fish"
    end
end
