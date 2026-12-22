function fish_user_key_bindings
    test -f "$__fish_config_dir/fzf.fish"; and type -q fzf; or return 0
    # Leave Ctrl-V to Fish's clipboard and Ctrl-D to delete-or-exit.
    if functions -q fzf_configure_bindings
        set -l options --directory=ctrl-t --variables=
        set -q __dotfiles_skip_fzf_git; and set -a options --git_log= --git_status=
        fzf_configure_bindings $options
    end
    for mode in default insert
        bind --mode $mode alt-c fzf_cd_directory
        if type -q ghq; and test -x "$HOME/.config/ghq/pick"
            bind --mode $mode ctrl-f fzf_change_directory
        end
    end
end
