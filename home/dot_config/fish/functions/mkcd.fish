function mkcd --description 'Create directories and enter the last one'
    set -q argv[1]; or return 2
    command mkdir -p -- $argv; and cd -- "$argv[-1]"
end
