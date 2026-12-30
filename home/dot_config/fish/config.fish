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
fish_add_path --global --path --move ~/bin ~/.local/bin ~/.bun/bin ~/.cargo/bin

set -gx EDITOR nvim

# Use Fish's native highlighting and history suggestions.
if status is-interactive
    test -f "$config_dir/colors.fish"; and source "$config_dir/colors.fish"
end

# Local settings have the final say over shared environment defaults.
set -l local_config "$config_dir/config-local.fish"
if test -f "$local_config"
    source "$local_config"
end

# fzf runs previews in a new, non-interactive Fish process.
test -f "$config_dir/fzf.fish"; and source "$config_dir/fzf.fish"
status is-interactive; or return

# SSH can forward Rex's TERM without COLORTERM. bat would quantize Pulse to 256 colors.
if test "$TERM" = xterm-rex; and not set -q COLORTERM
    set -gx COLORTERM truecolor
end

# Rex can leave a block cursor after a TUI resets its cursor style (CSI 0 q).
# Fish restores the bar after the command, without switching to vi bindings.
if isatty stdout; and test "$TERM_PROGRAM" = rex -o -n "$REX_BLOCK" -o "$TERM" = xterm-rex
    if not functions -q fish_vi_cursor_handle
        set -q fish_cursor_default; or set -g fish_cursor_default line blink
        fish_vi_cursor
    end
end

function cm --wraps chezmoi
    if test "$argv[1]" = tools
        switch "$argv[2..-1]"
            case ''
                chezmoi execute-template '{{ template "tools" . }}'
            case --all
                chezmoi execute-template '{{ template "tools" (set . "toolsMode" "all") }}'
            case --check
                chezmoi execute-template '{{ template "tools" (set . "toolsMode" "check") }}'
            case '*'
                echo 'Usage: cm tools [--all | --check]' >&2
                return 2
        end
    else if test "$argv[1]" = diff; and test "$(chezmoi execute-template '{{ template "cm-diff" . }}')" = plain
        chezmoi --no-pager $argv
    else
        chezmoi $argv
    end
end
complete -c cm -n __fish_use_subcommand -a tools -d 'List dotfiles tools and configuration paths'
complete -c cm -n '__fish_seen_subcommand_from tools' -l all -d 'Include packages and plugins'
complete -c cm -n '__fish_seen_subcommand_from tools' -l check -d 'Check deployed files and dependencies'
function cmg --wraps lazygit --description 'Open the chezmoi repository in Lazygit'
    set -l repo (chezmoi git -- rev-parse --show-toplevel); or return
    lazygit -p "$repo" $argv
end
alias x extract
alias take mkcd

abbr -a -- md 'mkdir -p'
abbr -a -- rd rmdir
abbr -a -- _ sudo
abbr -a -- - 'cd -'
for depth in 2 3 4 5
    set -l dots (string repeat -n (math $depth + 1) .)
    set -l parents (string repeat -n $depth '../' | string trim -r -c /)
    abbr -a --position anywhere -- $dots $parents
end

test -f "$config_dir/zoxide.fish"; and source "$config_dir/zoxide.fish"
source "$config_dir/integrations.fish"
