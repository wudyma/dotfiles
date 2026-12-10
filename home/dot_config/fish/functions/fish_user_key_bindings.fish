function fish_user_key_bindings
    # fzf
    if type -q fzf; and type -q ghq
        bind \cf fzf_change_directory
    end

    # prevent iterm2 from closing when typing Ctrl-D (EOF)
    bind \cd delete-char
    if type -q fzf; and functions -q fzf_configure_bindings
        fzf_configure_bindings --directory=ctrl-o
        for mode in default insert
            bind --mode $mode ctrl-t _fzf_search_directory
            bind --mode $mode alt-c fzf_cd_directory
        end
    end
end
