function project-env --description 'Refresh project tools or trust/untrust this repository'
    set -l env_lines (command nvim -l "$HOME/.config/project-env/shell.lua" "$PWD" $argv)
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
