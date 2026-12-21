# dotfiles

chezmoi deploys the files in `home/` into the user profile. Unix uses Fish with
Zsh as a fallback. Windows uses PowerShell 7 in Rex or Windows Terminal.
The installers handle packages, fonts, and plugins.

## Install

### Deploy the configs with chezmoi

On a new machine with chezmoi installed, initialize from the published repository,
preview the changes, then apply them. [chezmoi quick start](https://www.chezmoi.io/quick-start/#using-chezmoi-across-multiple-machines)

```sh
chezmoi init https://github.com/wudyma/dotfiles.git
chezmoi diff
chezmoi apply -v
```

### Install tools, plugins, and configs together

For a fresh macOS or Linux account:

```sh
git clone https://github.com/wudyma/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install/install.sh --dry-run
./install/install.sh
```

Full setup installs chezmoi through Homebrew, applies the configs, installs shell
plugins, and sets Fish as the default shell. With chezmoi already
installed, use `./install/install.sh --links-only` for configuration only.
Use `--plugins-only` for plugins. Both modes support `--dry-run`.

### Windows with Rex and PowerShell 7

Use [Rex](https://www.superlogical.com/rex/docs/windows/running) as the primary
terminal. The installer leaves your Rex client, server and startup mode alone.
Open a PowerShell 7.2+ block as your regular user. If you only have Windows
PowerShell 5.1, install `Microsoft.PowerShell` with WinGet first and open
`pwsh`. Enable Developer Mode or use an account with permission to create the
Neovim directory symlink. From the root of the checkout, run

```powershell
pwsh -NoProfile -File .\install\install.ps1 -DryRun
pwsh -NoProfile -File .\install\install.ps1
```

Full setup uses the [WinGet manifest](install/packages/winget.json), PSReadLine
and PSFzf from PSGallery, and a checksum-verified Maple Mono NF CN archive.
Use `-NoFonts` to keep an existing font installation. With chezmoi already
available, `-LinksOnly` deploys configuration without installing packages.
On a fresh machine the installer records the checkout as chezmoi's source,
sets Neovim as editor and uses delta when available. Existing chezmoi settings
are preserved. Verify `chezmoi source-path` points to this checkout's `home`.

To resume after a failed deployment, run the following from the updated checkout
in PowerShell 7. This also repairs command discovery for an existing WinGet
installation of Codex CLI. The bat theme cache uses a native Windows command
script and requires no PowerShell execution policy change.

```powershell
pwsh -NoProfile -File .\install\install.ps1 -LinksOnly
& .\home\Documents\PowerShell\Path.ps1
Get-Command codex -CommandType Application
codex --version
```

The installer checks both user and machine WinGet links. If WinGet extracted
only the architecture-specific Codex executable, the installer creates a
launcher at `%LOCALAPPDATA%\dotfiles\bin\codex.cmd`. It adds the required
directory to the user PATH when missing. New interactive PowerShell sessions
refresh PATH even if the Rex server is still running.

If the installer reports a different source directory, check the top-level
`sourceDir` in your chezmoi config. It should point to the checkout root,
for example `sourceDir = "~/.local/share/chezmoi"`. The repository's
`.chezmoiroot` selects the `home` subdirectory automatically.

Open a new Rex block and check `cm tools` and `cm status`. For Windows Terminal
as a fallback, the stable Store profile uses PowerShell, Pulse,
Maple Mono NF CN, 92% opacity and a cyan bar cursor. Use `Ctrl+Shift+C/V` for
copy and paste. `Ctrl+C` interrupts a command and Neovim receives `Ctrl+V`.
In Rex, select the built-in [Merino Dark palette](#pulse-colors). For remote Windows
clipboard setup see the [Neovim guide](home/dot_config/nvim/README.md).

The [PowerShell profile](home/Documents/PowerShell/Microsoft.PowerShell_profile.ps1)
loads optional machine settings from `~/Documents/PowerShell/Profile.local.ps1`.
For redirected Documents folders, the installer creates a forwarding profile
only if the destination is missing. If it already exists, review the suggested
loader and add it to your existing profile. Reuse the same repo in WSL with a
separate Linux checkout and chezmoi installation.

| Key | PowerShell action |
| --- | --- |
| `Ctrl+R`, `Ctrl+T` | Search history and files with PSFzf |
| `Ctrl+F` or `Ctrl+]` | Pick a ghq project or the dotfiles checkout |
| `Alt+C` | Jump to a directory under the current path |
| `Ctrl+A`, `Ctrl+E`, `→` | Start, end, or move forward and accept the inline suggestion at line end |
| `Ctrl+D`, `Ctrl+L` | Delete a character or clear the screen |

See [Shortcuts.ps1](home/Documents/PowerShell/Shortcuts.ps1) for Git and CLI
shortcuts. Use `gcommit`, `gpull`, `gpush` and `gmerge` to avoid collisions with
PowerShell aliases. Check that the local Git SSH signing key is available
before committing. Change machine-specific Git settings in `~/.gitconfig.local`.

### Existing installations

Before upgrading a checkout that supplies live symlinks, back up their resolved
contents, including application-generated files and local overrides. Move those
links aside before applying. Restore any local-only files into the deployed
directories. On subsequent runs, the installers ask before overwriting conflicts.

### Everyday use

For a checkout at `~/.dotfiles`, use these settings in
`~/.config/chezmoi/chezmoi.toml`. Keep any existing machine-specific settings.
Omit the `[diff]` section on machines without delta.

```toml
sourceDir = "~/.dotfiles"

[edit]
    command = "nvim"

[diff]
    pager = "delta"
    pagerArgs = ["--line-numbers"]
```

In Fish, Zsh and PowerShell, `cm` runs chezmoi and `cmg` opens its Git repository in Lazygit.
Use `cm status` and `cm diff` to preview deployment changes. Use
`cm diff --no-pager` for a plain patch. To edit and apply a change, run

```sh
chezmoi edit ~/.config/bat/config
chezmoi diff
chezmoi apply
chezmoi verify
```

If an application edits a managed file directly, inspect the change and use
`chezmoi re-add <path>` to save it back to the source. Commit source changes
with Git.

### Choose tools per machine

Run `cm tools` in Fish, Zsh or PowerShell to list every configuration group, its status
and its paths relative to your home directory. The first column gives the
exact names for `disabledTools`. From any other shell, run
`chezmoi execute-template '{{ template "tools" . }}'`.

- `enabled` means chezmoi manages the configuration on this machine.
- `disabled` means the local configuration opts out of that tool.
- `skipped` means a platform or dependency rule excludes it.

| Command | What it shows |
|---|---|
| `cm tools` | Configuration switches and the paths they manage |
| `cm tools --all` | Configuration groups, platform packages, shell plugins, Neovim plugins and Mason tools |
| `cm tools --check` | Command availability, missing deployed files and selected dependencies for enabled groups |

The inventory is read-only. `ON PATH` reports command discovery in the current
shell environment. A GUI application may be installed without its CLI on PATH.
The checks use file presence and recognize Tree-sitter installed by Mason.
Use `cm status` and `cm diff` for content changes. Packages and plugins listed
under their owners have no independent `disabledTools` entry.

- `fzf` controls shell bindings, colors, the Fish plugin and the ghq picker.
  Disabling it keeps the ghq root and repositories. `zoxide` controls navigation
  hooks independently and leaves the history database alone.
- `delta` controls the Git include file, Lazygit renderer and the default delta
  pager in `cm diff`. Direct `chezmoi diff` still uses your local `[diff]` settings.
- `remote-preview` controls `preview`, the Linux skill, `pls` and PDF.js.
  `ropen` controls client handoff independently. Yazi and Neovim keep the
  shortcuts for whichever helpers remain available. PDF.js withdrawal verifies
  the cached archive offline and keeps files when verification is unavailable.

Use `chezmoi edit-config` to set `disabledTools` under `[data]` in the local
`chezmoi.toml`. For example, to use Fish and skip Zsh on this machine,
add the following settings.

```toml
[data]
disabledTools = ["zsh"]
```

Run `chezmoi ignored` to check the excluded paths. Preview the withdrawal with
`chezmoi diff --include=scripts`, then run `chezmoi apply`. A full apply moves
matching files to a fresh `~/.local/state/dotfiles/disabled-*/` directory,
preserving their relative paths, and prunes empty directories within the tool.
Use `chezmoi apply --include=scripts` to run just the scripts when other
pending changes need separate review.

Withdrawal checks each path against the files the repository would currently
deploy with all tools enabled. Files with different contents, local overrides
such as `~/.config/zsh/local.zsh`, history, caches and unrelated files stay in place.
The check compares contents, so an older deployment can also be left in place.
A dry run or an apply targeting an unrelated file leaves disabled tools alone.

To re-enable a tool, remove its name from the list and run `chezmoi apply`.
If chezmoi asks about a missing file, review the path and choose `overwrite`
to recreate it from the current repository. An empty or absent list keeps
the platform defaults. See [the tool list](home/.chezmoidata.toml) for names and paths.

This controls configuration deployment. When chezmoi is available, the full
Unix installer also skips disabled shells and their setup, including Oh My
Zsh for a disabled Zsh. Other packages are installed independently. Reopen your shell after applying.
The [Homebrew formulae](install/packages/formulae.txt), [Unix extras](install/install.sh)
and [Windows packages](install/packages/winget.json) describe the installer defaults.

## Layout

`.chezmoiroot` selects `home/` as the source state. For example,
`home/dot_gitconfig` deploys to `~/.gitconfig`. This keeps the installers,
tests, and documentation outside the deployed tree as the repository grows.
[chezmoi source directory guide](https://www.chezmoi.io/user-guide/advanced/customize-your-source-directory/#use-a-subdirectory-of-your-dotfiles-repo-as-the-root-of-the-source-state)

| Path | Contents |
|---|---|
| `home/dot_config/` | Fish, Neovim, Starship, Yazi, bat and eza |
| `home/dot_zshenv`, [`home/dot_config/zsh/`](home/dot_config/zsh/) | Zsh entry point, login and interactive startup, optional hooks and local settings example |
| `home/dot_gitconfig`, `home/private_dot_claude/` | Git configuration and Claude settings |
| `home/AppData/`, `home/Documents/` | Windows app paths and PowerShell profile |
| `home/.chezmoiignore`, `home/.chezmoidata.toml` | Platform selection, per-tool paths and unmanaged local state |
| `install/` | Platform bootstraps, package lists and Fish vendor tooling |
| `tests/` | Installer, shell and application checks |

## Shell behavior

Platform files set up an existing Homebrew installation before optional tools are
loaded, using explicit Fish/Zsh syntax for `brew shellenv`. Shell startup never
installs Homebrew, Oh My Zsh, or Fish plugins. Oh My
Zsh automatic updates are disabled; updates are explicit maintenance operations.
Fish plugins are vendored, so a fresh clone needs no Fisher bootstrap or downloads.
The pinned fzf.fish version requires Fish 4+, fzf 0.33+, fd 8.5+, and bat 0.16+;
the full installer obtains these tools through Homebrew.

Environment variables are available to scripts; aliases, bindings, zoxide, and
Starship are initialized only in interactive shells. Fish and Zsh preserve the
terminal-provided `TERM`.
Inherited locale settings are preserved. User, Bun, and Cargo binary directories
are available in both shells without accumulating duplicate PATH entries on reload.
Local overrides load after shared environment defaults. Linux uses the existing
TeX Live directory for the host architecture and only selects the K3s kubeconfig
when that file exists and `KUBECONFIG` is unset.

- `ls`, `ll`, `la`, `lla` use eza when available; `cat` uses bat when available.
- `g` runs Git, `c` runs Claude, and `vim` runs Neovim when installed.
- `claude-yolo` runs Claude with permission checks disabled.
- Fish uses native highlighting with the Zsh palette. Valid commands are green,
  unknown commands are bold red, and existing paths are underlined. At the end of the line,
  press Right to accept an autosuggestion or Alt-Right to accept one word.
- In Fish, `Ctrl-R` searches history, `Ctrl-T` or `Ctrl-O` searches files and
  directories, `Ctrl-F` opens the project picker, and `Ctrl-L` clears the screen.
- In Fish, `Alt-C` picks a directory below the current one.
- Fish runs independently of Zsh and Oh My Zsh. Native [Git shortcuts](home/dot_config/fish/git-shortcuts.fish)
  such as `gst`, `ga`, and `gd` inherit Git completions. Use `grt` to return to the
  repository root, `mkcd` to enter a new directory, and `d` to list recent directories.
  Fish also provides `x` for archives, `copypath`, `copyfile`, and web searches
  such as `ddg` and `google`. Clipboard commands use Fish's clipboard support.
- Zsh uses fzf for `Ctrl-R`, `Ctrl-T` and `Alt-C` and shares the Fish project picker.
- Zoxide supplies directory navigation; Starship supplies the prompt.
- Bass is available in interactive Fish to import Bash environment changes.

Fish's fzf file preview is limited to 500 lines and uses the plugin's supported
`fzf_preview_file_cmd`/`fzf_preview_dir_cmd` settings. Zsh loads syntax
highlighting after fzf, zoxide, and Starship have installed their widgets.
Long listings show icons only when writing to a terminal.

### Zsh layout and switching shells

The only managed Zsh entry point in the home directory is `~/.zshenv`. It sets
`ZDOTDIR` to `~/.config/zsh` for the current shell. Zsh reads `.zprofile` there
for login shells and `.zshrc` for interactive shells. If your terminal already
exports a different `ZDOTDIR`, Zsh looks there first.

Keep `"zsh"` in `disabledTools` to skip both paths. To use Zsh again, remove
that entry, run `cm apply`, and start `zsh -l`. Run `cm tools --check` in the
new shell. The `fzf` and `zoxide` switches still control their own hooks.
Switching configuration leaves the default login shell unchanged.

On upgrade, a full apply backs up matching old versions of `~/.zprofile`,
`~/.zshrc`, `~/.zshrc.linux` and `~/.zshrc.macos` under
`~/.local/state/dotfiles/disabled-*/`. Edited copies and symlinks remain in
place. Move any custom settings from those files to `~/.config/zsh/local.zsh`
if you want the new setup to load them.

New Oh My Zsh installations use `$XDG_DATA_HOME/oh-my-zsh` (normally
`~/.local/share/oh-my-zsh`). Existing `$ZSH` or `~/.oh-my-zsh` installations
are supported. With Oh My Zsh, new history and completion cache files use
the XDG state and cache directories. Existing `~/.zsh_history` is reused.

### Project navigation

In Fish, Zsh and PowerShell, press `Ctrl+F` to search the repositories listed
by `ghq list -p`. Type a project name or owner, then press Enter to change
directory or Esc to cancel. Search for `dotfiles` to open the current chezmoi
checkout, even when it lives outside the ghq root. The picker hides absolute
paths and includes the host for non-GitHub repositories. Use `Alt+C` for
nearby directories and `z` for frequently visited paths.

The shared Git config includes [the ghq root](home/dot_config/ghq/gitconfig).
Both installers create `~/repos` during configuration, including links-only
installs. Check the effective roots with `ghq root --all`. Add `ghq` to
`disabledTools` and apply to withdraw the root setting and picker. Open a new
shell to refresh the bindings. The repositories in `~/repos` stay in place.

## Live previews in Rex

On Linux, chezmoi installs the [remote-preview skill](home/dot_agents/skills/remote-preview/SKILL.md),
its viewer and the command wrappers. The full installer supplies uv, Python 3.11+
and Pandoc. Run `preview --doctor` to check the viewer and the systemd user
manager. The host needs a user bus and systemd-run with `--expand-environment`.
For an existing installation, move any old skill symlink out of the way before
applying. Keep the original source until old preview sessions expire.

[The external manifest](home/.chezmoiexternal.toml) pins the PDF.js archive
and its SHA256. Only the viewer modules, resources and licenses are extracted.
After setting the source directory as described in [Everyday use](#everyday-use),
run `chezmoi update` for normal updates. The first apply needs npm registry access.
For offline configuration only, `DOTFILES_SKIP_PDFJS=1 chezmoi apply` skips
the archive, as does `install/install.sh --links-only`. A later normal apply
installs the assets. No package scripts run during extraction.

Run `pls` or `pls path/to/folder` on Linux. Command-click an underlined
filename in Rex on Mac, or tap it on iOS. Use `pls --links` for visible URLs
if a terminal ignores OSC 8. Piped output defaults to plain names.
Each listing uses one loopback service, loads content on demand and excludes
hidden files and symlinks from preview. Repeating the same listing reuses the
original expiry (default two hours). Use `preview --stop .` to stop all
listings of the current directory, or stop a specific unit from `preview --list`.

Run `preview report.pdf` on Linux to
open a browser viewer over Rex forwarding. Saving a replacement at the same path
refreshes the viewer. Use `preview --page 3 report.pdf`, `preview --snapshot report.pdf`,
`preview --link report.pdf`, `preview --list`, or `preview --stop report.pdf`.
Only named assets are served, for example `preview index.html --asset site.css`.
The hostname stays on loopback. Treat links as private until expiry.
Select **下载原件** in the viewer to save the original file, including previews
opened from `pls`. Markdown downloads keep the source text. HTML downloads
include only the entry file. Run `preview --download report.pdf` to print a
direct download link to the latest complete version, or add `--snapshot` to
freeze it. `preview --json` returns both `url` and `download_url` with the same
expiry. Stopping the preview revokes both links.

Use `ropen report.pdf` to download and open a copy on the client. In interactive
Rex sessions on Linux, Fish and Zsh also accept `open`. Files at least 100 MiB
require confirmation in a terminal. The CLI prompts only when it has a TTY.

In Yazi, Enter previews PDFs, common images and HTML. Markdown stays in the
editor. Use `g p` to preview, `g o` to open on the client, or `O` for the
interactive menu. On non-Rex desktops the openers use the desktop launcher.
Neovim normal mode uses Space then `f p` for the saved file, `l p` for compiled
TeX output, `f o` for the native app, and `f u` for a path or HTTP URL at the cursor.
The TeX mapping checks the source directory, build, out and output folders and
honors a relative `% !TeX root = main.tex` directive. Compile separately.

## Machine-local settings

Fish loads `~/.config/fish/config-local.fish`. Copy the adjacent
`config-local.fish.example` to that path to add machine-specific settings.
For Zsh, copy `~/.config/zsh/local.zsh.example` to `~/.config/zsh/local.zsh`.
If the new file is absent, Zsh still reads an existing `~/.zshrc.local`.
Both personal files stay outside chezmoi management.
SSH keys, host definitions and known hosts remain local to each machine.

Git uses `Zheng Ma <zhengma@sjtu.edu.cn>`, stores `ghq` repositories in `~/repos`,
and reads local overrides from `~/.gitconfig.local`. Git operations and
aliases do not depend on `gh`. Commits are signed with SSH using
`~/.ssh/id_ed25519.pub`; the corresponding private key must be available locally
or through `ssh-agent`. On a new machine, set up that key before committing.
For GitHub's Verified badge, add the public key to the account as a **signing key**
as well as an authentication key, and verify the commit email on that account.

New repositories start on `main`. Fetch prunes deleted remote branches; pull
allows only fast-forward updates, so diverged branches require an explicit merge
or rebase. The first push sets the upstream automatically. `git a` stages patches,
`git ds` shows staged changes, `git df <commit>` shows a commit, and
`git find <text>` searches changes to the number of occurrences of that text.
`git unmerged` lists conflicted paths; `git add-unmerged` stages those paths after
you resolve them.

The commit editor includes the staged diff for review. Diffs highlight moved code
and summarize submodule commits; status shows up to five submodule commits.
Branches list the most recently committed first, tags sort by version, and
`git grep` includes line numbers. Fetch also updates the commit graph to help
history traversal. Mistyped commands offer an interactive correction prompt.

`rerere` remembers conflict resolutions and reapplies them to matching conflicts,
leaving the index unmerged for you to review and stage. Interactive rebase enables
autosquash: use `git fixup <commit>` followed by `git ri <base>` to fold fixes into
their target commits. Removing a todo line stops the rebase with an error; use
`drop` when intentionally discarding a commit. These settings follow the
[Git configuration reference](https://git-scm.com/docs/git-config) and
[rerere documentation](https://git-scm.com/docs/git-rerere).

Machine-specific overrides go in `~/.gitconfig.local`, loaded last. For local SSH
signature verification, maintain a trusted signers file outside this repository
(each line: `email namespaces="git" ssh-ed25519 <public-key-data>`) and set
`gpg.ssh.allowedSignersFile` to its path in that local config. Review `.gitconfig`
before reusing this repo under another identity.

### Diff highlighting

When `delta` is on PATH at apply time, chezmoi installs `~/.gitconfig.delta`
and the Lazygit diff configuration. Git, Lazygit and the chezmoi pager above
share bat's Pulse syntax theme. Reapply after installing delta or bat.
Lazygit keeps its Pulse interface when delta is unavailable. When bat is
missing or disabled, delta falls back to its bundled TwoDark theme.

- Git uses delta for paged output such as `git diff`, `git show` and `git log -p`.
  Interactive patch selection (`git add -p`) uses color only. Use
  `git --no-pager diff` to bypass delta. Piped Git output stays unchanged.
- Lazygit's diff view starts with delta. Press `|` to switch between delta and
  Git's built-in diff. This also works with `cmg` and Neovim's Snacks integration.
- Run `delta --list-syntax-themes` to list themes. Set `syntax-theme` under
  `[delta]` in `~/.gitconfig.local` to override the shared choice.

chezmoi deploys `~/.claude/CLAUDE.md` on all platforms. The shared Claude
settings use a Unix shell helper and a personal API provider. Windows leaves
`~/.claude/settings.json` local. If a previous install copied the Unix version,
review its `apiKeyHelper` before using Claude. Sign in to Claude and Codex on
each machine. The installer does not supply credentials.

## Applications

- **Neovim:** Plain `nvim` loads wudyma’s configuration, based on [craftzdog/dotfiles at `e726259`](https://github.com/craftzdog/dotfiles/tree/e7262598454b7e6d66c9d07276b5aaf8cab01588/dot_config/nvim).
  It layers Pulse on transparent GitHub Dark Default and uses the Snacks picker, Oil, Blink completion, and native LSP.
  See the [中文 Neovim 配置说明](home/dot_config/nvim/README.md) for keymaps, themes, language tools, and configuration files.
  Use Neovim 0.12+ and Git. The picker uses ripgrep and fd, and parser installation
  uses the tree-sitter CLI and a C compiler.
- **Yazi, bat, eza:** personal fonts, themes, and application settings
  live in their config directories. chezmoi renders the theme files locally.
  Yazi uses the current `[mgr]` table and `%s` opener arguments (Yazi 26+),
  preserving default file-opening rules and supporting Neovim on Unix and Windows.
- **Fonts:** Maple Mono NF CN, with a JetBrains Mono fallback on Unix.

### Pulse colors

Rex uses its built-in **Merino Dark** palette. Windows Terminal and the
terminal in Neovim share the same [16 ANSI colors](home/.chezmoitemplates/merino.json).
Keep truecolor enabled so the editor, prompt and diff views can use Pulse.
Edit `[palettes.pulse]` in [starship.toml](home/dot_config/starship.toml) and run
`chezmoi apply`. Templates read the colors even on machines with Starship
disabled. Existing Fish and PowerShell sessions need a fresh shell.
The fzf defaults respect local `FZF_DEFAULT_OPTS`, `FZF_DEFAULT_OPTS_FILE` and
`NO_COLOR`. Narrow Neovim windows prioritize the file and diagnostics.

| Client | Activation |
| --- | --- |
| Rex | Choose Merino Dark in Themes and Maple Mono NF CN in Typography. Leave “Force theme palette for text” off where available. |
| Windows Terminal | Reopen after applying. The Windows Terminal fallback retains its old schemes. |
| Codex | Run `/theme` and choose Pulse for fenced code and diffs. |
| Claude Code | Run `/theme` and choose Pulse for the interface and diffs. |

The optional `~/.config/rex/themes/Pulse.itermcolors` file keeps Merino’s
16 colors with a cyan cursor and dark blue selection. To preview or download
it from a remote Linux block, run `ropen ~/.config/rex/themes/Pulse.html`.
No import is needed with the built-in theme.

The `codex` and `rex` groups only ship themes. AI theme selections, login
data and Rex client preferences stay local. If you use a custom AI config
directory, copy the theme to its `themes` subdirectory. Before opting out,
select a built-in theme in the client.

bat, delta, Yazi and Codex use the same [TextMate theme](home/.chezmoitemplates/Pulse.tmTheme).
A full apply rebuilds the bat cache when the theme changes. After a cache
reset or a files-only apply, run `bat cache --build` and check
`bat --list-themes` and `delta --list-syntax-themes` for Pulse.
Yazi needs no theme download. Old local flavors can remain unused.

### Pulse prompt

[Starship](home/dot_config/starship.toml) keeps the path, branch and Git state
on the first line and the command on the second. A detached HEAD shows its
short hash. Git counts use `+` for staged, `~` for modified, `?` for untracked,
`−` for deleted and `!` for conflicts. A red `×` shows the last exit code.
The host uses a muted `@` and regular amber text so the bold path stands out.
Pulse uses forward slashes for display and abbreviates the default ghq prefix
`~/repos/github.com/`. Other hosts keep their domain within the directory
depth limit.

[Fish](home/dot_config/fish/pulse.fish) uses `◇` locally and `◆` with a hostname
over SSH or in Rex on Linux. Enter collapses the prompt to a short directory
and, when applicable, the host. Run `disable_transience` to keep the full
history prompt or `enable_transience` to restore folding.

[PowerShell](home/Documents/PowerShell/Pulse.ps1) shares the palette, spacing
and history folding. Rex and SSH show `◆` and the host. Local Windows Terminal
shows `◇`. PowerShell keeps the active environment and any timing on the first line.
Use `Disable-TransientPrompt` and `Enable-TransientPrompt` to toggle folding.
An explicit custom `STARSHIP_CONFIG` bypasses the Pulse hooks.

- At 100 columns and above, Fish and PowerShell show the full layout with
  up to 19 branch characters and the environment on the first line.
- At 72–99 columns, GitHub projects display as `owner/repo`. The branch
  capsule keeps up to 12 characters. Fish moves the environment and duration
  to the right of the input, where they yield to long commands.
- Below 72 columns, the prompt shows the final directory, a plain branch
  name and no duration. Fish keeps the environment to the right of the input.
- Below 20 rows or after leaving an interactive tool such as Neovim, Lazygit,
  Codex or Claude Code, Fish skips the extra blank line.
- The wide and medium prompts show command durations from 5 seconds and keep
  the 45-second notification threshold. Interactive sessions including `c` and
  `claude-yolo` skip timing. Batch commands such as `c -p`, `claude --print`
  and `codex exec` keep it.
- Set `STARSHIP_CONFIG` before starting Fish to use a different theme and
  bypass the Pulse hooks.

After full setup, restart your terminal. On first launch, Neovim installs plugins
with `vim.pack` and records their revisions in a local `nvim-pack-lock.json`. To
review plugin updates, run `:lua vim.pack.update()`.

## Maintenance and validation

Fish vendoring follows the upstream [fzf.fish](https://github.com/PatrickF1/fzf.fish)
and [bass](https://github.com/edc/bass) layouts. The vendor manifest records exact
commits and SHA-256 hashes. To update one plugin explicitly:

```bash
python3 install/update-fish-vendor.py fzf FULL_40_CHARACTER_COMMIT
python3 -m unittest discover -s tests -v
```

Commit the updated source, license, and manifest together. Oh My
Zsh and its extra plugins use pinned revisions on fresh installation (see
`install_plugins` in the Unix installer); existing installations are never reset.
Homebrew/winget manifests select packages, not exact binary versions.

Run checks locally:

```bash
bash -n install/install.sh
shellcheck install/install.sh
python3 -m unittest discover -s tests -v
pwsh -NoProfile -File tests/test_windows.ps1
```

Use Python 3.11+; install Fish 4+, Zsh, Neovim, Starship, bat, eza, and
oxfmt to run all smoke tests.
Install chezmoi for the deployment tests. Checks for unavailable applications are skipped.
Tests use temporary directories, parse JSON/TOML/JSONC, compile Neovim Lua, and
render remote/detached/merging prompts. They do not install packages
or change the default shell.

Windows batch/cmd files use CRLF on checkout; other text files use LF.

See [the repository review](docs/repository-review.md) for completed changes and
verification limits.
