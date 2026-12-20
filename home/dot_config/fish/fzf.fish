# fzf.fish uses these lower-case variables; preserve local overrides.
if type -q bat; and not set -q fzf_preview_file_cmd
    set -g fzf_preview_file_cmd 'bat --paging=never --style=numbers --color=always --line-range=:500 --'
end
if type -q eza; and not set -q fzf_preview_dir_cmd
    set -g fzf_preview_dir_cmd 'eza --all --color=always --icons=always --'
end
