# Drop inherited project paths before resolving Neovim, and leave a clean
# environment on failure. Preserve PATH changes made since the last refresh.
function __project_env_detach() {
    emulate -L zsh
    local bin i
    for bin in ${(s.:.)DOT_PROJECT_PATH}; do
        i=${path[(Ie)$bin]}
        (( i )) && path[i]=()
    done
    if [[ -n $DOT_PROJECT_VENV && $VIRTUAL_ENV == "$DOT_PROJECT_VENV" ]]; then
        unset VIRTUAL_ENV
    fi
    unset DOT_PROJECT_PATH DOT_PROJECT_VENV PULSE_PROJECT
}

__project_env_detach
typeset -g __project_env_nvim
__project_env_nvim=$(whence -p nvim) || return 0
function project-env() {
    emulate -L zsh
    local result line key value
    __project_env_detach
    result=$(command "$__project_env_nvim" -l "$HOME/.config/project-env/shell.lua" "$PWD" "$@") || return 1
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
function __project_env_cd() { project-env || return 0 }
add-zsh-hook chpwd __project_env_cd
project-env
