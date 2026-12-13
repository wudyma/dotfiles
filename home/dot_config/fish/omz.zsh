# Run by Fish with zsh -f. Load command providers without starting ZLE,
# compinit, a prompt, or OMZ's updater.
setopt extendedglob
: ${ZSH:=$HOME/.oh-my-zsh}
: ${ZSH_CUSTOM:=$ZSH/custom}
zstyle ':omz:alpha:lib:git' async-prompt no
compdef() { :; }
# grep.zsh uses its cache when available and probes platform flags otherwise.
: ${ZSH_CACHE_DIR:=${XDG_CACHE_HOME:-$HOME/.cache}/oh-my-zsh}
for lib in functions git clipboard grep; do
  source "$ZSH/lib/$lib.zsh" >&2 || exit 1
done

for plugin in git extract copypath copyfile web-search; do
  file="plugins/$plugin/$plugin.plugin.zsh"
  if [[ -f "$ZSH_CUSTOM/$file" ]]; then
    source "$ZSH_CUSTOM/$file" >&2
  else
    source "$ZSH/$file" >&2
  fi
done

if [[ $1 == --fish-definitions ]]; then
  zmodload zsh/parameter
  for name in ${(ok)aliases} ${(ok)functions}; do
    # Only emit identifiers from command plugins or the public helper list.
    [[ $name == [a-zA-Z][a-zA-Z0-9_!-]# ]] || continue
    if (( ! ${+aliases[$name]} )); then
      case $functions_source[$name] in
        */plugins/*/*.plugin.zsh) ;;
        *) case $name in
             git_*|clipcopy|clippaste|mkcd|take|takedir|takegit|takeurl|takezip|open_command|omz_urlencode|omz_urldecode) ;;
             *) continue ;;
           esac ;;
      esac
    fi
    [[ $name != g ]] || continue  # already provided by config.fish
    value=$aliases[$name]
    if [[ $value =~ '^git( [a-zA-Z0-9_./=:-]+)+$' ]]; then
      # Emit the wrapper directly instead of invoking Fish's alias helper for each name.
      if [[ $name == git || ${value##* } == $name ]]; then
        print -r -- "alias '$name' '$value'"
      else
        print -r -- "function '$name' --wraps '$value' --description 'alias $name $value'; $value \$argv; end"
      fi
    else
      print -r -- "function '$name'; omz_run '$name' \$argv; end"
    fi
  done
  exit 0
fi

cwd_file=$1
name=$2
shift 2
if (( ${+aliases[$name]} )); then
  # Only the installed plugin's alias is parsed. User arguments stay in argv.
  [[ $name == [a-zA-Z][a-zA-Z0-9_!-]# ]] || exit 2
  eval "$name"' "$@"'
else
  "$name" "$@"
fi
result=$?
if [[ -n $cwd_file ]]; then
  printf '%s\0' "$PWD" > "$cwd_file"
fi
exit $result
