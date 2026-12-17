# Only split fixed arguments here. User arguments stay separate and Git
# completions see the full subcommand. No subprocesses run during startup.
for spec in \
    'gst status' 'gss status --short' 'gsb status --short --branch' 'gsnut status --untracked-files=no' \
    'ga add' 'gaa add --all' 'gapa add --patch' 'gau add --update' 'gav add --verbose' \
    'gam am' 'gama am --abort' 'gamc am --continue' 'gams am --skip' 'gap apply' 'gapt apply --3way' \
    'gb branch' 'gba branch --all' 'gbd branch --delete' 'gbD branch --delete --force' \
    'gbm branch --move' 'gbnm branch --no-merged' 'gbr branch --remotes' 'gbl blame -w' \
    'gbs bisect' 'gbsb bisect bad' 'gbsg bisect good' 'gbsr bisect reset' 'gbss bisect start' \
    'gco checkout' 'gcb checkout -b' 'gcB checkout -B' 'gcor checkout --recurse-submodules' \
    'gsw switch' 'gswc switch --create' 'gcp cherry-pick' 'gcpa cherry-pick --abort' 'gcpc cherry-pick --continue' \
    'gcl clone --recurse-submodules' 'gclean clean --interactive -d' 'gcf config --list' \
    'gc commit --verbose' 'gca commit --verbose --all' 'gcam commit --all --message' 'gcmsg commit --message' \
    'gc! commit --verbose --amend' 'gca! commit --verbose --all --amend' 'gcan! commit --verbose --all --no-edit --amend' \
    'gcn commit --verbose --no-edit' 'gcn! commit --verbose --no-edit --amend' 'gcfu commit --fixup' \
    'gcas commit --all --signoff' 'gcsm commit --signoff --message' 'gcs commit --gpg-sign' \
    'gd diff' 'gdca diff --cached' 'gds diff --staged' 'gdw diff --word-diff' 'gdcw diff --cached --word-diff' \
    'gdup diff @{upstream}' 'gdt diff-tree --no-commit-id --name-only -r' 'gsh show' \
    'gf fetch' 'gfa fetch --all --tags --prune --jobs=10' 'gfo fetch origin' 'ghh help' \
    'gl pull' 'gpr pull --rebase' 'gprv pull --rebase -v' 'gpra pull --rebase --autostash' \
    'gp push' 'gpd push --dry-run' 'gpf push --force-with-lease --force-if-includes' 'gpv push --verbose' 'gpu push upstream' \
    'glo log --oneline --decorate' 'glog log --oneline --decorate --graph' 'gloga log --oneline --decorate --graph --all' \
    'glg log --stat' 'glgp log --stat --patch' 'glgg log --graph' 'glgga log --graph --decorate --all' \
    'glgm log --graph --max-count=10' 'gcount shortlog --summary --numbered' \
    'gm merge' 'gma merge --abort' 'gmc merge --continue' 'gms merge --squash' 'gmff merge --ff-only' \
    'grb rebase' 'grba rebase --abort' 'grbc rebase --continue' 'grbi rebase --interactive' \
    'grbo rebase --onto' 'grbs rebase --skip' 'grf reflog' 'grev revert' 'greva revert --abort' 'grevc revert --continue' \
    'gr remote' 'grv remote --verbose' 'gra remote add' 'grrm remote remove' 'grmv remote rename' \
    'grset remote set-url' 'grup remote update' 'grh reset' 'gru reset --' 'grhh reset --hard' \
    'grhk reset --keep' 'grhs reset --soft' 'grs restore' 'grss restore --source' 'grst restore --staged' \
    'grm rm' 'grmc rm --cached' 'gsta stash push' 'gstu stash push --include-untracked' \
    'gstaa stash apply' 'gstc stash clear' 'gstd stash drop' 'gstl stash list' 'gstp stash pop' 'gsts stash show --patch' \
    'gsi submodule init' 'gsu submodule update' 'gsuri submodule update --recursive --init' \
    'gta tag --annotate' 'gts tag --sign' 'gwt worktree' 'gwta worktree add' 'gwtls worktree list' \
    'gwtmv worktree move' 'gwtrm worktree remove'
    set -l args (string split ' ' -- "$spec")
    set -l name $args[1]
    set -e args[1]
    function $name --wraps "git $args" --inherit-variable args
        git $args $argv
    end
end

function grt --description 'Go to the repository root'
    set -l root (git rev-parse --show-toplevel); or return
    cd -- "$root"
end

function gtl --description 'List tags matching a prefix, newest version first'
    git tag --sort=-v:refname -n --list "$argv[1]*"
end

function git_main_branch
    set -l ref (git symbolic-ref -q --short refs/remotes/origin/HEAD)
    if test -n "$ref"
        string replace -r '^origin/' '' -- "$ref"
        return
    end
    set -l current (git branch --show-current); or return
    for branch in main master trunk
        if test "$current" = "$branch"; or git show-ref --verify --quiet "refs/heads/$branch"
            echo "$branch"
            return
        end
    end
    return 1
end

for spec in 'gcm checkout' 'gswm switch' 'grbm rebase' 'grbmi rebase --interactive'
    set -l args (string split ' ' -- "$spec")
    set -l name $args[1]
    set -e args[1]
    function $name --wraps "git $args" --inherit-variable args
        set -l branch (git_main_branch); or return
        git $args "$branch" $argv
    end
end
