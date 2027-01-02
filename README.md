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
Use `--plugins-only` for plugins and [`--fonts-only`](#terminal-fonts) for fonts.
All modes support `--dry-run`. Full setup skips fonts on headless Linux.
Full setup and `--links-only` initialize a missing chezmoi configuration with
the checkout path, Neovim and the delta pager when available. They preserve
existing settings and warn if `sourceDir` points to another checkout.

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
and PSFzf from PSGallery, and [Maple Mono NF CN VF](#terminal-fonts).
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
only the architecture-specific Codex executable, the installer adds
`%LOCALAPPDATA%\dotfiles\bin` to the user PATH and creates two files.

- [codex.cmd](home/AppData/Local/dotfiles/bin/codex.cmd) is the shared launcher.
  Run `cm diff "$env:LOCALAPPDATA\dotfiles\bin\codex.cmd"` to see local edits.
- `codex-winget.cmd` points to the exact WinGet executable on this PC. The
  installer owns this file. Its presence enables chezmoi management of the launcher.

Run the `-LinksOnly` command above to migrate the original one-line launcher.
The installer preserves custom launchers. If a configured Codex Desktop helper
is missing, the launcher skips the affected integrations and selects embedded
mode for that invocation, including `resume` and `fork`. Once the helpers are
available, Codex can use its shared background server again.

New interactive PowerShell sessions refresh PATH even if the Rex server is still running.

If the installer reports a different source directory, check the top-level
`sourceDir` in your chezmoi config. It should point to the checkout root,
for example `sourceDir = "~/.local/share/chezmoi"`. The repository's
`.chezmoiroot` selects the `home` subdirectory automatically.

Open a new Rex block and check `cm tools` and `cm status`. For Windows Terminal
as a fallback, the stable Store profile uses PowerShell, Pulse,
Maple Mono NF CN, 95% opacity and a cyan bar cursor. Use `Ctrl+Shift+C/V` for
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
| `cm tools --check` | Missing commands, files and dependencies for enabled groups, plus remaining files for disabled groups |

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

After a full apply, chezmoi records SHA-256 digests in
`~/.local/state/chezmoi/dotfiles-sha256.json` for regular files that match
the rendered configuration. This lets you disable tools in stages. For
example, disabling bat changes the delta theme, and disabling delta later
withdraws that exact variant. A files-only apply skips the recording script.

Withdrawal compares each managed file with its last verified digest. On older
installations without a record it checks known template variants. Edited files,
local overrides such as `~/.config/zsh/local.zsh`, history and caches stay in
place. Review any `remaining` paths in `cm tools --check` if a disabled tool
still loads settings. A dry run or an unrelated target leaves disabled tools alone.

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

Fish makes fzf preview functions available to non-interactive child shells.
Aliases, bindings, zoxide and Starship initialize only in interactive shells.
Fish and Zsh preserve the terminal-provided `TERM`. For `xterm-rex` sessions
without `COLORTERM`, both shells set it to `truecolor`. On macOS both shells use
the deployed eza theme in `~/.config/eza` unless `EZA_CONFIG_DIR` is already set.
Inherited locale settings are preserved. User, Bun, and Cargo binary directories
are available in both shells without accumulating duplicate PATH entries on reload.
Local overrides load after shared environment defaults. Linux selects the K3s
kubeconfig when the file exists and `KUBECONFIG` is unset. Add version-specific
paths such as a separate TeX Live installation to the local overrides.

After changing `disabledTools`, run `cm apply` and open a fresh shell. chezmoi
renders the Fish, Zsh and PowerShell integrations at apply time. Disabling `starship`
skips prompt initialization. Disabling `bat`, `eza`, `git`, `nvim` or `claude`
omits the corresponding interactive aliases. Commands remain available by
their full names. The default editor stays `nvim` unless overridden locally.

- `ls`, `ll`, `la`, `lla` use eza when available. Interactive `cat` uses bat
  with Pulse syntax, line numbers and grid colors. Try `cat README.md` to see
  headings, inline code, links and fenced code. Use `command cat` for plain output.
- `g` runs Git, `c` runs Claude, and `vim` runs Neovim when installed.
- `claude-yolo` runs Claude with permission checks disabled.
- Fish uses native highlighting with the Pulse palette. Right accepts an
  autosuggestion and Alt-Right accepts one word.
- Both shells use `g`, `gst`, `ga`, `gd` and `grt` for Git, status, add, diff and
  jumping to the repository root. Zoxide supplies directory navigation.
- With fzf, `Ctrl-R` searches history, `Ctrl-T` selects files, `Alt-C` picks
  a nearby directory and `Ctrl-F` opens the ghq project picker.
- Fish keeps its default `Ctrl-V` paste and `Ctrl-D` delete-or-exit bindings.
  Use `mkcd` or `take` to create and enter a directory, `x` to extract archives,
  and `copypath` or `copyfile` for the clipboard. Fish runs independently of Zsh.
- A full apply backs up unchanged retired Fish helpers, Bass, plugin metadata
  and the old Seth prompt under `~/.local/state/dotfiles/disabled-*/`.
  Locally edited files stay in place.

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

### Project environments

Fish, Zsh and PowerShell leave `PATH` and `VIRTUAL_ENV` alone when you change
directories. Run project commands explicitly in a trusted checkout.

| Task | Command |
| --- | --- |
| Prepare a uv environment for the editor | `uv sync` |
| Check the project's Python version or run tests | `uv run python --version` or `uv run pytest` |
| Install workspace dependencies with Bun | `bun install` |
| Run a package script or local TypeScript compiler | `bun run dev` or `bun run tsc --noEmit` |

[Pulse](home/dot_config/starship.toml) uses Starship's built-in language
modules. They inspect the current directory, so labels can change in a
subdirectory. The Python module shows `py` and any active environment name.
A Starship custom module adds the major and minor version from
`.venv/pyvenv.cfg`, falling back to an explicit `.python-version` pin.
It never starts Python or infers a version from a compatibility range.

`bun 1.4` and `node 26.15` describe separate runtimes on the shell path.
Starship hides the Node.js label when a Bun lockfile or `bunfig.toml` is
present. A script run through Bun may still use Node.js via its shebang.

Neovim attaches language servers per buffer. Use `:ProjectInfo` to see the
local interpreter or TypeScript SDK on disk and the attached servers' roots.
For another language, add its Starship module to the main prompt and configure
its language server in Neovim. The smaller prompts inherit the module list.

When upgrading from `project-env`, open a fresh terminal after `chezmoi apply`.
Unmodified hooks and Lua files move to `~/.local/state/dotfiles/disabled-*/`.
Old trust records are ignored. You can remove `project-env` from `disabledTools`.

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
- **Fonts** – [Maple Mono NF CN VF](#terminal-fonts) on desktops and JetBrains Mono on iPhone.

### Terminal fonts

Install fonts on the computer running Rex. A remote shell only needs the
dotfiles. To upgrade just the fonts, run the command for your platform from
the repository root. If Windows reports a locked font, close apps using
it and retry from a PowerShell window with a different font.

```sh
./install/install.sh --fonts-only
```

```powershell
pwsh -NoProfile -File .\install\install.ps1 -FontsOnly
```

The Unix command uses `jq`, `curl`, `unzip` and `sha256sum` or `shasum`.
Full setup installs fonts on macOS, Windows and Linux desktops. Use
`--no-fonts` or `-NoFonts` to skip them. On Linux, `--fonts-only` also works
without `DISPLAY` or `WAYLAND_DISPLAY`. Running `chezmoi apply` alone leaves
the installed fonts unchanged.

Both installers use the [8.1 manifest](install/packages/maple-mono.json).
They verify the [official archive](https://github.com/subframe7536/maple-font/releases/tag/v8.1)
and both variable faces with SHA256 before replacing fonts. Matching files
skip the download. Previous standard NF CN faces from the user font directory
are moved to `~/.local/state/dotfiles/fonts` (or `$XDG_STATE_HOME/dotfiles/fonts`)
on Unix and `%LOCALAPPDATA%\dotfiles\font-backups` on Windows. The Windows
backup includes the previous user registry mappings. Check for other copies
installed system-wide or by a font manager if duplicate faces appear.
Reopen Rex after installation. On Windows, sign out and back in if the font
list has not refreshed.

In Rex, open **Settings → Terminal → Typography**. The family name is
**Maple Mono NF CN** even for the variable release. These starting points
are local client preferences.

| Rex client | Family | Size | Weight | Line height |
| --- | --- | --- | --- | --- |
| [macOS](https://www.superlogical.com/rex/docs/reference/mac-settings) | Maple Mono NF CN | 14 pt | 425, SemiBold for bold if available | +10% |
| [Windows 11](https://www.superlogical.com/rex/docs/reference/windows-settings) at 4K and 150% scaling | Maple Mono NF CN | 14 pt | 400 | 1.08 |
| [iPhone](https://www.superlogical.com/rex/docs/reference/ios-settings) | Built-in JetBrains Mono | 12 pt | Default | +8% |

Keep the default width and character spacing. Enable ligatures and native
bold and italic styles on desktop. Leave forced synthetic styles and
**Force theme palette for text** off. On a standard RGB LCD, start with
ClearType, gamma 1.8 and contrast 0.5. Windows Terminal uses 14 pt at weight
400. Its [cell height](https://github.com/microsoft/terminal/blob/main/doc/cascadia/profiles.schema.json)
is relative to the font size, so the 8.1 metrics give about 1.43 em
(1.32 × 1.08). Bold text retains its Pulse colors.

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
| Rex | Choose Merino Dark and the [font for your device](#terminal-fonts). Leave “Force theme palette for text” off where available. |
| Windows Terminal | Reopen after applying. The Windows Terminal fallback retains its old schemes. |
| Codex | Run `/theme` and choose Pulse for fenced code and diffs. |
| Claude Code | macOS and Linux select Pulse in `settings.json`. On Windows, choose Pulse in `/theme` or use the settings below. |
| Pi | Open `/settings` and choose **Pulse** under **Theme**. Try it for one session with `pi --use-theme Pulse`. |
| dsh-tui | Run `/theme pulse` to switch immediately and `/theme status` to check the active theme. |

The `codex` and `pi` groups each ship only a theme. Rex preferences,
theme selections in these clients and login data stay local. If you use a custom
agent directory, copy the corresponding theme to its `themes` subdirectory.
Before opting out, select a built-in theme in the client.

Pi reads its [native theme](home/private_dot_pi/agent/themes/Pulse.json.tmpl)
from `~/.pi/agent/themes/Pulse.json`. It uses the Pulse palette for the editor,
Markdown, code, tool output, diffs and HTML exports. Pi saves your selection
in `~/.pi/agent/settings.json` alongside your local model preferences.

dsh-tui reads its [Pulse theme](home/private_dot_dsh-tui/themes/pulse.json.tmpl)
from `~/.dsh-tui/themes/pulse.json`. Its syntax and diff text colors follow
Codex Pulse. Colored dots distinguish tools, and light blue marks user labels.
The cyan caret applies to image focus and the fallback caret drawn by dsh-tui.
Ordinary input uses the native terminal cursor. `DSH_TUI_THEME` takes precedence
over the selection saved in `~/.dsh-tui/theme.json`.

The `dsh-tui` group also sets `values.pageMargin` to `none` in
`~/.dsh-tui/settings.json` so chat and input use the full terminal area.
The [settings template](home/private_dot_dsh-tui/modify_private_settings.json)
preserves other preferences. Disabling the group leaves this shared file
in place. You can then change the margin in `/settings` without chezmoi
reapplying it.

Claude Code's [status line](home/private_dot_claude/statusline.jq.tmpl) uses
the Pulse palette and the same field order as the local Codex footer. It
shows the model, effort, directory, percentage of context used and session
title when available. Rex and SSH sessions include the host from 72 columns.
Below 72 columns it prioritizes the model, folder and context. Context turns
amber at 70% and red at 90%. `NO_COLOR=1` disables status line colors.
Claude shows permission prompts and mode indicators in its own interface.

Windows receives the same theme and jq renderer. To enable both, merge these
keys into your local `~/.claude/settings.json` and keep your existing provider
and sign-in settings. See the [theme reference](https://code.claude.com/docs/en/terminal-config#create-a-custom-theme)
and [status line reference](https://code.claude.com/docs/en/statusline).

```json
{
  "theme": "custom:pulse",
  "statusLine": {
    "type": "command",
    "command": "jq -r -f \"$HOME/.claude/statusline.jq\""
  }
}
```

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

Choose the shell cursor in Rex under **Settings → Terminal → Cursor**.
Leave **Force style** off so applications can change shape while running.
Rex restores the previous shape when an application leaves the alternate
screen. Fish, Zsh and the PowerShell Pulse transient prompt save and restore
blink and visibility (DEC modes 12 and 25) for commands in a direct Rex
terminal. They never force a shape. An app that changes the shape on the
main screen must restore it itself.

Neovim uses a steady block for Normal and Visual, a blinking bar for Insert
and the command line, and an underline for Replace. For Neovim 0.13+,
`NVIM_TERMDEFS` also preserves blinking when another app launches the editor.
An existing `NVIM_TERMDEFS` takes precedence. Open a fresh Rex block after updating.

[Fish](home/dot_config/fish/pulse.fish), [Zsh](home/dot_config/zsh/integrations.zsh.tmpl)
and [PowerShell](home/Documents/PowerShell/Pulse.ps1) show `◇` locally, including
local Rex sessions. SSH and remote Rex sessions show `◆` and the hostname.
At shell startup Pulse checks the apps attached to the current Rex session once.
A local viewer takes precedence when both local and remote viewers are connected.
Fish and Zsh share a [Rex check](home/dot_config/starship/rex-remote.sh) that
uses `jq`. An unavailable check defaults to local.

For connections Rex cannot distinguish, set `PULSE_REX_REMOTE` in your
machine-local configuration. Use `1` for remote or `0` for local. SSH always
takes precedence. Open a new shell after changing the setting or switching viewers.

| Shell | File | Example for a remote Rex host |
| --- | --- | --- |
| Fish | `~/.config/fish/config-local.fish` | `set -gx PULSE_REX_REMOTE 1` |
| Zsh | `~/.config/zsh/local.zsh` | `export PULSE_REX_REMOTE=1` |
| PowerShell | `Profile.local.ps1` | `$env:PULSE_REX_REMOTE = '1'` |

In Fish, Enter collapses the prompt to a short directory and, when applicable,
the host. Run `disable_transience` to keep the full history prompt or
`enable_transience` to restore folding.

PowerShell keeps the active environment and any timing on the first line.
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
  the 45-second notification threshold. Interactive sessions including `c`,
  `claude-yolo`, `pi`, `dsh-tui` and `dst` skip timing. Batch commands such as
  `c -p`, `pi --print`, `dsh-tui run` and `codex exec` keep it.
- Set `STARSHIP_CONFIG` before starting Fish to use a different theme and
  bypass the Pulse hooks.

After full setup, restart your terminal. On first launch, Neovim installs plugins
with `vim.pack` from the tracked `nvim-pack-lock.json`. To review plugin updates,
run `:lua vim.pack.update()`, then commit the resulting lockfile changes after
intentional updates.
After applying a Neovim upgrade, close the editor and preview retired plugins
with `uv run install/cleanup-nvim.py`. Add `--apply` to back up matching files
and update the lockfile. [Details](home/dot_config/nvim/README.md).

## Maintenance and validation

Fish vendors [fzf.fish](https://github.com/PatrickF1/fzf.fish). Its README
and the manifest with the pinned commit and file hashes stay in the repository.
Run these commands to refresh the plugin and verify the result.

```bash
uv run install/update-fish-vendor.py fzf FULL_40_CHARACTER_COMMIT
uv run python -m unittest discover -s tests -v
```

Commit the updated source, license, and manifest together. Oh My
Zsh and its extra plugins use pinned revisions on fresh installation (see
`install_plugins` in the Unix installer); existing installations are never reset.
Commit `home/dot_config/nvim/nvim-pack-lock.json` together with intentional
Neovim plugin updates.
Homebrew/winget manifests select packages, not exact binary versions.

Run checks locally:

```bash
bash -n install/install.sh
shellcheck install/install.sh
sh tests/test_rex_prompt.sh
uv run python -m unittest discover -s tests -v
pwsh -NoProfile -File tests/test_windows.ps1
```

Use Python 3.11+; install Fish 4+, Zsh, Neovim, Starship, jq, bat, eza, and
oxfmt to run all smoke tests.
Install chezmoi for the deployment tests. Checks for unavailable applications are skipped.
Tests use temporary directories, parse JSON/TOML/JSONC, compile Neovim Lua, and
render remote/detached/merging prompts. They do not install packages
or change the default shell.

Windows batch/cmd files use CRLF on checkout; other text files use LF.

See [the repository review](docs/repository-review.md) for completed changes and
verification limits.
