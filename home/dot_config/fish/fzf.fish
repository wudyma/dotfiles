type -q fzf; or return
set -l plugin (status dirname)/vendor/fzf
if not contains -- "$plugin/functions" $fish_function_path
    set -p fish_function_path "$plugin/functions"
end
# fzf.fish embeds filenames in single quotes. Expand the path as one argument
# after Fish parses the configured preview command, including in fzf child shells.
if not functions -q __dotfiles_fzf_preview_default; and functions -q _fzf_preview_file
    functions -c _fzf_preview_file __dotfiles_fzf_preview_default
    function _fzf_preview_file
        set -l preview_path "$argv"
        if test -L "$preview_path"
            __dotfiles_fzf_preview_default $argv
        else if test -f "$preview_path"; and set -q fzf_preview_file_cmd
            eval "$fzf_preview_file_cmd" '"$preview_path"'
        else if test -d "$preview_path"; and set -q fzf_preview_dir_cmd
            eval "$fzf_preview_dir_cmd" '"$preview_path"'
        else
            __dotfiles_fzf_preview_default $argv
        end
    end
end
status is-interactive; or return
if not contains -- "$plugin/completions" $fish_complete_path
    set -p fish_complete_path "$plugin/completions"
end
# Re-sourcing the upstream snippet would undo fish_user_key_bindings.
set -q _fzf_search_vars_command; or source "$plugin/conf.d/fzf.fish"
