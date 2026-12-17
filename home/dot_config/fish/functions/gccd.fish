function gccd --description 'Clone a repository and enter it'
    if not set -q argv[1]; or set -q argv[3]
        echo 'Usage: gccd REPOSITORY [DIRECTORY]' >&2
        return 2
    end
    set -l target "$argv[2]"
    if test -z "$target"
        set target (string replace -r '/+$' '' -- "$argv[1]" | string replace -r '^.*[/:]' '' | string replace -r '\.git$' '')
    end
    git clone --recurse-submodules -- "$argv[1]" "$target"; and cd -- "$target"
end
