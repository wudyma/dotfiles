# Managing dotfiles with chezmoi

[Home](../README.md) · [Installer options](#installer-options) · [Local config](#source-directory) · [Tool selection](#choose-tools-per-machine)

## Configuration only

On a new machine with chezmoi installed, follow the
[chezmoi quick start](https://www.chezmoi.io/quick-start/#using-chezmoi-across-multiple-machines).

```sh
chezmoi init https://github.com/wudyma/dotfiles.git
chezmoi diff
chezmoi apply -v
```

If you already cloned the repository, use the links-only installer below.
On Linux, a normal first apply downloads [PDF.js](preview.md#pdfjs) for remote previews.

### Existing symlinks

If your home directory still links directly into an old checkout, back up the
resolved contents first. Include application-generated files and local overrides.
Move the links aside, apply the new configuration and restore local-only files
to the deployed directories. The installers prompt before overwriting conflicts.

## Installer options

From the checkout root, pass these flags to
[`./install/install.sh`](../install/install.sh) or
[`pwsh -NoProfile -File .\install\install.ps1`](../install/install.ps1).

| Task | macOS and Linux | Windows |
| --- | --- | --- |
| Preview any mode | `--dry-run` | `-DryRun` |
| Deploy with an existing chezmoi installation | `--links-only` | `-LinksOnly` |
| Install Oh My Zsh and its plugins only | `--plugins-only` | — |
| [Upgrade fonts](pulse.md#upgrade-fonts) only | `--fonts-only` | `-FontsOnly` |
| Skip fonts during full setup | `--no-fonts` | `-NoFonts` |

Full setup installs packages, plugins, desktop fonts and configuration.
On Unix, links-only mode skips software installation and login shell changes.
On Windows, it also checks the [Codex launcher and PATH](windows.md#repair-codex-on-path).

## Source directory

Full and links-only installs initialize a missing chezmoi config. If the installer
warns about another checkout, it has preserved your existing settings.
Run `chezmoi edit-config` and check the top-level `sourceDir`. Use the checkout
root. [`.chezmoiroot`](../.chezmoiroot) selects `home/` automatically.

For a checkout at `~/.dotfiles`, merge these settings into
`~/.config/chezmoi/chezmoi.toml`. Omit `[diff]` if delta is unavailable.

```toml
sourceDir = "~/.dotfiles"

[edit]
command = "nvim"

[diff]
pager = "delta"
pagerArgs = ["--line-numbers"]
```

Run `chezmoi source-path` to verify that it resolves to this checkout's `home/`.
For the default chezmoi checkout, use `sourceDir = "~/.local/share/chezmoi"`.

## Edit and apply

In Fish, Zsh and PowerShell, `cm` wraps chezmoi. To edit a managed file,
review the patch and check the deployment, try the following sequence.

```sh
cm edit ~/.gitconfig
cm diff
cm apply
cm verify
```

Use `cm diff --no-pager` for plain output. If an app changed a deployed file,
inspect the diff before using `chezmoi re-add <path>` to copy the change back
into the source. Review and commit source changes with `cmg` or Git.

## Choose tools per machine

Run `cm tools` to see what this machine manages. The first column contains the
exact names for `disabledTools`. In other shells, use
`chezmoi execute-template '{{ template "tools" . }}'`.

| Status | Meaning |
| --- | --- |
| `enabled` | chezmoi manages this configuration |
| `disabled` | This machine opts out of the tool |
| `skipped` | A platform or dependency rule excludes the tool |

`cm tools --all` adds packages, shell and Neovim plugins, and Mason tools.
Only [configuration groups](../home/.chezmoidata/tools.toml) have switches.
`ON PATH` reports CLI availability in the current shell. Apps installed through
a GUI may have no command on PATH.

### Check integrations

`cm tools --check` checks managed paths and dependencies, including Git LFS
and Mason's Tree-sitter. Only this mode runs read-only Git and ghq queries.
The **FONT** section shares the offline checks from [`cm fonts`](pulse.md#upgrade-fonts).
Headless Linux reports `skipped` when there are no managed fonts to check.

| Result | What to check |
| --- | --- |
| `Git pager inactive` | Check the delta include or a local pager override |
| `root ~/ghq` | Check [ghq.root](shells.md#project-navigation) if you expect `~/repos` |
| `lockfile modified` | Review [Neovim plugin revisions](maintenance.md#neovim) before applying |
| `remaining` | Review the file left by a disabled or retired configuration |
| `missing WinGet target` | [Repair the Codex launcher](windows.md#repair-codex-on-path) |

Use `cm status` and `cm diff` for a full comparison of file contents.

### Disable a tool

For example, to use Fish and skip Zsh on one machine, run `chezmoi edit-config`
and add `zsh` to `disabledTools` under the local `[data]` table.

```toml
[data]
disabledTools = ["zsh"]
```

Review the excluded paths and the scripts before applying.

```sh
chezmoi ignored
chezmoi diff --include=scripts
chezmoi apply
```

Open a new shell to load the updated integrations. Check any `remaining` paths
with `cm tools --check`. To run only the scripts while reviewing other pending
changes, use `chezmoi apply --include=scripts`.

### Re-enable a tool

Remove its name from `disabledTools` and run `chezmoi apply`. If prompted
about a missing file, review the path and choose `overwrite` to recreate it
from the current source. Reopen the shell. An empty or absent list restores
the platform defaults.

### What happens to existing files

A full apply moves unchanged managed files into a new
`~/.local/state/dotfiles/disabled-*/` directory, preserving relative paths.
It prunes empty directories within the tool. Local edits, overrides, history
and caches stay in place. Dry runs and unrelated targets leave files alone.

After each full apply, the scripts record SHA-256 digests of regular files
that match the rendered configuration in `~/.local/state/chezmoi/dotfiles-sha256.json`.
This allows staged changes, such as disabling bat before disabling delta.
The next withdrawal checks the last verified version of each file. Older
installations fall back to known template variants. Files-only applies skip
the recording step.

When a previously deployed configuration file disappears from the source,
`cm tools --check` reports it under `retired`. Disabling its tool also backs up
unchanged files in supported configuration directories. Personal overrides,
shared settings and files under symlinked parents stay in place. Known migrations
such as the original Ghostty configuration use [published file hashes](../home/.chezmoitemplates/deployment/retired-files.json)
and run on a full apply without requiring a tool switch.

### Related switches

- `fzf` controls bindings, colors, the Fish plugin and the [ghq picker](shells.md#project-navigation).
  The ghq root and repositories remain. `zoxide` controls its own hooks and keeps its history.
- `delta` controls the Git include, Lazygit renderer and `cm diff` pager.
  Direct `chezmoi diff` still uses the local `[diff]` settings.
- If you manage Git separately, include the [ghq and delta fragments](shells.md#project-navigation)
  in your own Git config to keep their Git integrations.
- `remote-preview` controls `preview`, `pls`, the Linux skill and PDF.js.
  `ropen` independently controls client handoff. Yazi and Neovim keep shortcuts
  for available helpers. PDF.js files stay if the cached archive cannot be verified offline.
- `dsh-tui` leaves [shared settings](pulse.md#dsh-tui) in place after withdrawal.

These switches govern configuration. When chezmoi is available, the full Unix
installer also skips disabled shells and their setup, including Oh My Zsh.
See the [Homebrew formulae](../install/packages/formulae.txt),
[Unix extras](../install/install.sh) and [WinGet packages](../install/packages/winget.json)
for package defaults.
