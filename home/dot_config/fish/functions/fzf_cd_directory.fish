function fzf_cd_directory --description 'Pick a directory below the current one'
    set -l dest (command find . -name .git -prune -o -type d -print0 | fzf --read0 --print0 --no-multi | string split0)
    if test -n "$dest"
        cd -- "$dest"
    end
    commandline -f repaint
end
