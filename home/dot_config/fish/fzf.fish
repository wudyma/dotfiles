type -q fzf; or return
set -l plugin (status dirname)/vendor/fzf
if not contains -- "$plugin/functions" $fish_function_path
    set -p fish_function_path "$plugin/functions"
end
status is-interactive; or return
if not contains -- "$plugin/completions" $fish_complete_path
    set -p fish_complete_path "$plugin/completions"
end
# Re-sourcing the upstream snippet would undo fish_user_key_bindings.
set -q _fzf_search_vars_command; or source "$plugin/conf.d/fzf.fish"
