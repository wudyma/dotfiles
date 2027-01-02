# Shells, projects and Git

[Home](../README.md) · [Projects](#project-navigation) · [Local settings](#machine-local-settings) · [Zsh](#switch-to-zsh) · [Git](#git-identity-and-signing)

## Fish and Zsh shortcuts

| Input | Action |
| --- | --- |
| `ls`, `ll`, `la`, `lla` | List with eza. Long listings show icons in a terminal |
| `cat README.md` | Read with bat and Pulse highlighting. Use `command cat` for plain output |
| `g`, `gst`, `ga`, `gd`, `grt` | Run Git, show status, add, diff or jump to the repository root |
| `vim`, `c` | Launch Neovim or Claude Code |
| `Ctrl+R`, `Ctrl+T` | Search history or files with fzf |
| `Ctrl+F`, `Alt+C`, `z` | Pick a project, choose a nearby directory or jump with zoxide |

`claude-yolo` launches Claude with permission checks disabled.
For Windows shortcuts see [PowerShell](windows.md#profile-and-key-bindings).

Fish uses native Pulse highlighting. `→` accepts a suggestion and `Alt+→`
accepts one word. `Ctrl+V` pastes and `Ctrl+D` deletes or exits. Use `mkcd`
or `take` to create and enter a directory, `x` to extract archives, and
`copypath` or `copyfile` for clipboard operations.

## Project navigation

In Fish, Zsh and PowerShell, press `Ctrl+F` and type a project name or owner.
Press Enter to change directory or Esc to cancel. Search for `dotfiles` to
open the current chezmoi checkout even if it lives outside the ghq root.

The picker uses `ghq list -p`, hides absolute paths and shows the host for
non-GitHub repositories. The [ghq config](../home/dot_config/ghq/gitconfig)
defaults to `~/repos`. Both installers respect an existing custom ghq root.
Use `ghq root --all` to check effective roots. Disabling `ghq` withdraws the
root setting and picker. Your repositories stay in place.

If you disable the shared Git configuration, keep the includes you want in
your own global Git config. Run `cm tools --check` to verify the result.

```gitconfig
[include]
    path = ~/.config/ghq/gitconfig
    path = ~/.gitconfig.delta
```

## Project environments

Changing directories leaves `PATH` and `VIRTUAL_ENV` alone in all three shells.
Run project commands explicitly in a trusted checkout.

| Task | Command |
| --- | --- |
| Prepare the Python environment for Neovim | `uv sync` |
| Check project Python or run tests | `uv run python --version` or `uv run pytest` |
| Install workspace dependencies | `bun install` |
| Run a script or the local TypeScript compiler | `bun run dev` or `bun run tsc --noEmit` |
| Inspect interpreters, TypeScript SDK and LSP roots | `:ProjectInfo` in Neovim |

[Starship](../home/dot_config/starship.toml.tmpl) checks the current directory, so
labels may change in a subdirectory. The Python label shows `py` and the active
environment name when available. A custom module reads the major and minor
version from `.venv/pyvenv.cfg` or an explicit `.python-version` pin. It never
runs project Python or infers a version from a compatibility range.

`bun` and `node` show separate runtimes on the shell path. A Bun lockfile or
`bunfig.toml` hides the Node.js label. Scripts launched through Bun can still
select Node.js via a shebang. To add another language, enable its module in
the main prompt and configure its [Neovim language server](../home/dot_config/nvim/README.md).
The smaller prompts inherit the module list. Neovim attaches servers per buffer.

Upgrading from `project-env`? Run `chezmoi apply` and open a fresh shell.
Unchanged hooks and Lua files move to `~/.local/state/dotfiles/disabled-*/`.
Old trust records are ignored. Remove `project-env` from `disabledTools`.

## Machine-local settings

| Tool | Personal file |
| --- | --- |
| Fish | Copy [`config-local.fish.example`](../home/dot_config/fish/config-local.fish.example) to `~/.config/fish/config-local.fish` |
| Zsh | Copy [`local.zsh.example`](../home/dot_config/zsh/local.zsh.example) to `~/.config/zsh/local.zsh`. Zsh falls back to `~/.zshrc.local` |
| PowerShell | `~/Documents/PowerShell/Profile.local.ps1` |
| Git | `~/.gitconfig.local` loads last |

These files, SSH keys, host definitions and known hosts stay local. Put
machine-specific paths such as a separate TeX Live installation here.
After changing [tool selection](chezmoi.md#choose-tools-per-machine), run
`cm apply` and start a new shell. This refreshes the generated aliases and
prompt hooks. Installed tools remain available by full name. The editor
defaults to `nvim` unless overridden locally.

### Startup behavior

- Fish runs independently of Zsh. Each shell loads an existing Homebrew
  installation before optional tools. Startup never installs packages or plugins.
- Both preserve `TERM` and locale settings. For `xterm-rex`, a missing
  `COLORTERM` defaults to `truecolor`. On macOS, `EZA_CONFIG_DIR` defaults to
  `~/.config/eza`. User, Bun and Cargo paths stay unique across reloads.
  Linux uses an existing K3s kubeconfig when `KUBECONFIG` is unset.
- Fish loads preview functions for non-interactive fzf children. Bindings,
  aliases, zoxide and Starship load interactively. File previews default to
  500 lines. Override `fzf_preview_file_cmd` and `fzf_preview_dir_cmd` locally.
  Zsh loads syntax highlighting after the other widgets.

## Switch to Zsh

Remove `zsh` from `disabledTools`, run `cm apply`, then start `zsh -l` and
run `cm tools --check`. This leaves the default login shell unchanged.
`fzf` and `zoxide` control their own hooks. To skip Zsh entirely, add `zsh`
back to [the list](chezmoi.md#disable-a-tool).

The only home-level entry point, [`~/.zshenv`](../home/dot_zshenv), sets
`ZDOTDIR` to [`~/.config/zsh`](../home/dot_config/zsh/) for the current shell.
Zsh reads `.zprofile` there for login shells and `.zshrc` for interactive
shells. If the terminal already exports another `ZDOTDIR`, Zsh looks there first.

On upgrade, a full apply backs up matching old versions of `~/.zprofile`,
`~/.zshrc`, `~/.zshrc.linux` and `~/.zshrc.macos` under
`~/.local/state/dotfiles/disabled-*/`. Edited copies and symlinks remain.
Move any custom settings to `~/.config/zsh/local.zsh`.

New Oh My Zsh installs use `$XDG_DATA_HOME/oh-my-zsh` (usually
`~/.local/share/oh-my-zsh`). Existing `$ZSH` or `~/.oh-my-zsh` installations
are supported. New history and completion caches use XDG state and cache
directories. An existing `~/.zsh_history` is reused.

## Git identity and signing

Check the identity in [`.gitconfig`](../home/dot_gitconfig) before your first
commit. Override it in `~/.gitconfig.local`. Commits use SSH signing with
`~/.ssh/id_ed25519.pub`. Make the corresponding private key available locally
or through `ssh-agent`. Git commands and aliases work independently of `gh`.
The Git LFS filter is required for files marked `filter=lfs`. Full Unix
setup installs `git-lfs`. After a configuration-only install, check
`git lfs version` before working in an LFS repository.

For GitHub's Verified badge, verify the commit email and register the public key
as a **signing key** in addition to any authentication use. For local verification,
keep a trusted signers file outside the repository with entries like
`email namespaces="git" ssh-ed25519 <public-key-data>`. Set
`gpg.ssh.allowedSignersFile` to its path in the local Git config.

### Daily Git workflow

New repositories start on `main`. Fetch prunes deleted branches and updates
the commit graph. Pull requires a fast-forward, so merge or rebase diverged
branches explicitly. The first push sets the upstream.

| Task | Command |
| --- | --- |
| Stage patches or inspect staged changes | `git a` or `git ds` |
| Show a commit or find changes in a string's occurrence count | `git df <commit>` or `git find <text>` |
| List conflicts or stage them after resolving | `git unmerged` or `git add-unmerged` |
| Fold a fix into an earlier commit | `git fixup <commit>` then `git ri <base>` |

[rerere](https://git-scm.com/docs/git-rerere) reuses conflict resolutions and
leaves the index unmerged for review. Interactive rebase enables autosquash.
Use `drop` to discard a commit. Removing its todo line triggers an error.

The commit editor shows the staged diff. Diffs highlight moved code and
summarize submodule commits. Status shows up to five submodule commits.
Branches sort by most recent commit, tags by version. `git grep` includes
line numbers and mistyped commands prompt for correction. See the
[Git configuration reference](https://git-scm.com/docs/git-config).

### Diff highlighting

Run `cm apply` after installing delta or bat. When delta is on PATH, chezmoi
deploys `~/.gitconfig.delta` and Lazygit's renderer. Git, Lazygit and `cm diff`
share [bat's Pulse theme](pulse.md#bat-delta-and-yazi). Delta uses TwoDark
when bat is missing or disabled. Lazygit retains its Pulse UI without delta.

- Git pages `git diff`, `git show` and `git log -p` through delta. `git add -p`
  uses color only. `git --no-pager diff` bypasses delta. Piped output stays unchanged.
- In Lazygit, press `|` to switch between delta and Git's built-in diff.
  This works with `cmg` and Neovim's Snacks integration.
- List themes with `delta --list-syntax-themes`. Override `syntax-theme` under
  `[delta]` in `~/.gitconfig.local`.
