function fzf_change_directory --description 'Jump to a ghq project or the dotfiles checkout'
    set -l dir ("$HOME/.config/ghq/pick")
    if test $status -eq 0; and test -d "$dir"
        builtin cd -- "$dir"
    end
    commandline -f repaint
end
