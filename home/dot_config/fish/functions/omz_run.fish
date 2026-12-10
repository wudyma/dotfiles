function omz_run --description 'Run an installed Oh My Zsh command'
    switch $argv[1]
        case grt gccd mkcd take takedir takegit takeurl takezip
            # Keep stdout and stdin available to the command while returning
            # its final directory to the calling Fish, including embedded LF.
            set -l cwd_file (mktemp); or return 1
            command zsh -f "$__fish_config_dir/omz.zsh" "$cwd_file" $argv
            set -l result $status
            set -l dest (string split0 < "$cwd_file")
            command rm -f -- "$cwd_file"
            if test -n "$dest"; and test "$dest" != "$PWD"
                cd -- "$dest"; or return 1
            end
            return $result
    end
    command zsh -f "$__fish_config_dir/omz.zsh" "" $argv
end
