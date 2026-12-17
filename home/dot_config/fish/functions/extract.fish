function extract --description 'Unpack one or more local archives'
    set -q argv[1]; or return 2
    for file in $argv
        test -f "$file"; or begin
            echo "File not found: $file" >&2
            return 1
        end
        set file (path resolve -- "$file" | string collect)
        switch (string lower -- "$file")
            case '*.tar' '*.tar.*' '*.tgz' '*.tbz' '*.tbz2' '*.txz' '*.tzst'
                command tar -xf "$file"
            case '*.zip' '*.jar' '*.war'
                command unzip "$file"
            case '*.gz' '*.bz2' '*.xz' '*.zst'
                set -l unpack
                switch (path extension "$file" | string lower)
                    case .gz
                        set unpack gzip
                    case .bz2
                        set unpack bzip2
                    case .xz
                        set unpack xz
                    case .zst
                        set unpack zstd
                end
                command -q "$unpack"; or return 127
                set -l target (path basename "$file" | path change-extension '')
                command "$unpack" -dc -- "$file" >? "$target"
            case '*.7z' '*.rar'
                command 7z x "$file"
            case '*'
                echo "Unsupported archive: $file" >&2
                return 2
        end
        or return
    end
end
