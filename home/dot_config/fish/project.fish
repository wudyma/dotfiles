# Detach in the parent shell, even if the Lua process can't start. Fish splits
# DOT_PROJECT_PATH at colons just like PATH. Remove only our own entries.
function __project_env_detach
    for bin in $DOT_PROJECT_PATH
        set -l index (contains -i -- "$bin" $PATH)
        and set -eg PATH[$index]
    end
    if test -n "$DOT_PROJECT_VENV"; and test "$VIRTUAL_ENV" = "$DOT_PROJECT_VENV"
        set -eg VIRTUAL_ENV
    end
    set -eg DOT_PROJECT_PATH DOT_PROJECT_VENV PULSE_PROJECT
end

__project_env_detach
set -l resolver_nvim (command -s nvim); or return 0
function project-env --inherit-variable resolver_nvim --description 'Refresh project tools or trust/untrust this repository'
    __project_env_detach
    set -l env_lines (command "$resolver_nvim" -l "$HOME/.config/project-env/shell.lua" "$PWD" $argv)
    or return
    for line in $env_lines
        set -l pair (string split -m 1 = -- "$line")
        switch "$pair[1]"
            case PATH VIRTUAL_ENV DOT_PROJECT_VENV DOT_PROJECT_PATH PULSE_PROJECT
                if test -n "$pair[2]"
                    set -gx $pair[1] "$pair[2]"
                else
                    set -eg $pair[1]
                end
        end
    end
    return 0
end

function __project_env_cd --on-variable PWD
    project-env
end
project-env
