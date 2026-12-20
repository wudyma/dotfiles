function fish_user_key_bindings
    bind \cd delete-char
    test -f "$__fish_config_dir/fzf.fish"; or return 0
    if type -q fzf; and type -q ghq; and test -x "$HOME/.config/ghq/pick"
        for mode in default insert
            bind --mode $mode ctrl-f fzf_change_directory
        end
    end

    if type -q fzf; and functions -q fzf_configure_bindings
        fzf_configure_bindings --directory=ctrl-o
        for mode in default insert
            bind --mode $mode ctrl-t _fzf_search_directory
            bind --mode $mode alt-c fzf_cd_directory
        end
    end
end
