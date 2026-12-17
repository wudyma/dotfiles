function web_search --description 'Open a URL-encoded search in the default browser'
    set -l base
    switch "$argv[1]"
        case google
            set base 'https://www.google.com/search?q='
        case duckduckgo ddg
            set base 'https://duckduckgo.com/?q='
        case github
            set base 'https://github.com/search?q='
        case bing
            set base 'https://www.bing.com/search?q='
        case baidu
            set base 'https://www.baidu.com/s?wd='
        case scholar
            set base 'https://scholar.google.com/scholar?q='
        case youtube
            set base 'https://www.youtube.com/results?search_query='
        case '*'
            echo 'Usage: web_search ENGINE QUERY' >&2
            return 2
    end
    set -l query (string join ' ' -- $argv[2..] | string escape --style=url | string replace -a '%20' '+')
    if set -q BROWSER[1]; and command -q "$BROWSER"
        command "$BROWSER" "$base$query"
    else if command -q xdg-open
        command xdg-open "$base$query"
    else
        command open "$base$query"
    end
end
