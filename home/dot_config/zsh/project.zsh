function project-env() {
    emulate -L zsh
    local result line key value
    result=$(command nvim -l "$HOME/.config/project-env/shell.lua" "$PWD" "$@") || return
    for line in "${(@f)result}"; do
        key=${line%%=*}
        value=${line#*=}
        case $key in
            PATH|VIRTUAL_ENV|DOT_PROJECT_VENV|DOT_PROJECT_PATH|PULSE_PROJECT)
                if [[ -n $value ]]; then
                    export "$key=$value"
                else
                    unset "$key"
                fi ;;
        esac
    done
}

autoload -Uz add-zsh-hook
add-zsh-hook chpwd project-env
project-env
