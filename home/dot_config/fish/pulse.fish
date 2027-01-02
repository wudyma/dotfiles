# Loaded after Starship's Fish integration, only for the managed Pulse theme.
set -g __pulse_dir (path normalize "$__fish_config_dir/..")
set -g __pulse_duration 0
set -g __pulse_after_job 0
set -eg PULSE_HOST
if test -n "$SSH_CONNECTION$SSH_CLIENT$SSH_TTY"
    set -gx PULSE_HOST '◆'
else if test "$TERM_PROGRAM" = rex -o -n "$REX_BLOCK"
    if test -r "$__pulse_dir/starship/rex-remote.sh"; and sh "$__pulse_dir/starship/rex-remote.sh" "$platform"
        set -gx PULSE_HOST '◆'
    end
end

function __pulse_layout --on-variable COLUMNS --on-variable LINES
    set -g __pulse_config "$__pulse_dir/starship.toml"
    if test "$COLUMNS" -lt 72
        set -g __pulse_config "$__pulse_dir/starship/pulse-narrow.toml"
    else if test "$COLUMNS" -lt 100; and test -f "$__pulse_dir/starship/pulse-medium.toml"
        set -g __pulse_config "$__pulse_dir/starship/pulse-medium.toml"
    end
    set -g __pulse_gap ''
    if test "$LINES" -ge 20; and test "$__pulse_after_job" = 1
        set -g __pulse_gap \n
    end
end

# Measure batch jobs, not time spent in an editor or an interactive agent.
function __pulse_postexec --on-event fish_postexec
    set -g __pulse_duration "$CMD_DURATION"
    set -g __pulse_after_job 1
    set -l cmd (string trim -- "$argv[1]")
    if string match -qr '^(nvim|vim|vi|lazygit|cmg|yazi|codex|c|claude|claude-yolo|pi|dsh-tui|dst)(\s|$)' -- "$cmd"
        if not string match -qr '^(codex\s+(exec|e|review)|(c|claude|claude-yolo|pi)\s+(-p|--print)|(dsh-tui|dst)\s+(run|cli|-p)|nvim\s+--headless)(\s|$)' -- "$cmd"
            set -g __pulse_duration 0
            set -g __pulse_after_job 0
        end
    end
    __pulse_layout
end
__pulse_layout

# Scope the width and timer overrides to rendering. Plain set preserves the
# previous command's status and pipestatus for Starship, including failures.
functions -e __pulse_left __pulse_right
functions -c fish_prompt __pulse_left
functions -c fish_right_prompt __pulse_right
function fish_prompt
    set -lx STARSHIP_CONFIG "$__pulse_config"
    set -lx CMD_DURATION "$__pulse_duration"
    set -lx PULSE_GAP "$__pulse_gap"
    __pulse_left $argv
end
function fish_right_prompt
    set -lx STARSHIP_CONFIG "$__pulse_config"
    set -lx CMD_DURATION "$__pulse_duration"
    __pulse_right $argv
end

function starship_transient_prompt_func
    set -q __pulse_history_color; and set_color $__pulse_history_color
    if set -q PULSE_HOST
        printf '@%s ' (prompt_hostname)
    end
    if test "$PWD" = "$HOME"
        printf '~ '
    else
        printf '%s ' (path basename "$PWD")
    end
    set -q __pulse_line_color; and set_color $__pulse_line_color
    printf '› '
    set_color normal
end
enable_transience
