function copyfile --description 'Copy the contents of a text file'
    test (count $argv) -eq 1; or return 2
    fish_clipboard_copy < "$argv[1]"
end
