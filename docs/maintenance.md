# Maintenance

[Home](../README.md) · [Neovim](#neovim) · [Fish and Zsh](#fish-and-zsh) · [Checks](#validation)

## Repository layout

[`.chezmoiroot`](../.chezmoiroot) selects [`home/`](../home/) as the
[chezmoi source tree](https://www.chezmoi.io/user-guide/advanced/customize-your-source-directory/#use-a-subdirectory-of-your-dotfiles-repo-as-the-root-of-the-source-state).
For example, [`home/dot_gitconfig`](../home/dot_gitconfig) deploys to
`~/.gitconfig`. Installers, tests and these guides stay outside the deployed tree.

| Source | Contents |
| --- | --- |
| [`home/dot_config/`](../home/dot_config/) | Fish, Zsh, Neovim, Starship, Yazi, bat, eza and ghq |
| [`home/dot_zshenv`](../home/dot_zshenv) | [Zsh entry point](shells.md#switch-to-zsh) |
| [Claude](../home/private_dot_claude/), [Codex](../home/private_dot_codex/), [Pi](../home/private_dot_pi/), [dsh-tui](../home/private_dot_dsh-tui/) | Agent settings and [themes](pulse.md#ai-tools) |
| [`home/AppData/`](../home/AppData/), [`home/Documents/`](../home/Documents/) | Windows application paths and PowerShell profiles |
| [`tools.toml`](../home/.chezmoidata/tools.toml), [`.chezmoiignore`](../home/.chezmoiignore) | Tool ownership, dependencies, platform selection and exclusions |
| [`pulse.toml`](../home/.chezmoidata/pulse.toml), [`pulse/`](../home/.chezmoitemplates/pulse/) | Shared colors, ANSI slots and syntax themes |
| [`inventory/`](../home/.chezmoitemplates/inventory/), [`shell/`](../home/.chezmoitemplates/shell/) | Tool checks and shell helpers |
| [`deployment/`](../home/.chezmoitemplates/deployment/), [`.chezmoiscripts/`](../home/.chezmoiscripts/) | Deployment records, migrations and post-apply scripts |
| [`install/lib/unix/`](../install/lib/unix/), [`install/lib/windows/`](../install/lib/windows/) | Platform-specific helpers for the two [installer entry points](../README.md#install) |
| [`install/packages/`](../install/packages/), [`tests/`](../tests/) | Package lists, font manifest and validation |

Homebrew and WinGet manifests select packages without pinning exact binary
versions. Windows batch and cmd files use CRLF on checkout. Other text uses LF.

## Neovim

The [Neovim configuration](../home/dot_config/nvim/README.md) builds on
[craftzdog/dotfiles at `e726259`](https://github.com/craftzdog/dotfiles/tree/e7262598454b7e6d66c9d07276b5aaf8cab01588/dot_config/nvim).
It layers Pulse on transparent GitHub Dark Default and uses Snacks, Oil, Blink
completion and native LSP. Use Neovim 0.12+ and Git, ripgrep and fd for the
picker, and the tree-sitter CLI and a C compiler for parser installation.

- **First launch** — Open a fresh terminal and run `nvim`. `vim.pack` installs
  plugins from the tracked [lockfile](../home/dot_config/nvim/nvim-pack-lock.json).
- **Update** — Review changes with `:lua vim.pack.update()` and confirm with
  `:write`. Review the deployed lockfile with `cm diff ~/.config/nvim/nvim-pack-lock.json`.
  For an intentional update, run `cm re-add ~/.config/nvim/nvim-pack-lock.json`
  before reviewing the Git diff and committing the source lockfile.
- **Retired plugins** — After applying an upgrade, close Neovim. Preview cleanup
  with `uv run install/cleanup-nvim.py`. Add `--apply` to back up matching files
  and update the lockfile.

## Fish and Zsh

Fish vendors [fzf.fish](https://github.com/PatrickF1/fzf.fish) so a fresh clone
needs no Fisher bootstrap. The pinned version requires Fish 4+, fzf 0.33+,
fd 8.5+ and bat 0.16+. Full setup installs these through Homebrew.

To refresh the plugin, replace `FULL_40_CHARACTER_COMMIT` with the upstream
commit and run the validation suite below.

```bash
uv run install/update-fish-vendor.py fzf FULL_40_CHARACTER_COMMIT
```

Commit the source, license and [manifest](../home/dot_config/fish/vendor/manifest.json)
together. The manifest records the pinned revision and file hashes. The plugin
README stays in the repository. A full apply backs up unchanged retired Fish
helpers, Bass, plugin metadata and the old Seth prompt under
`~/.local/state/dotfiles/disabled-*/`. Local edits stay in place.

Oh My Zsh automatic updates are disabled. Fresh installations use the revisions
pinned in [plugins.sh](../install/lib/unix/plugins.sh). Existing checkouts stay
untouched. If a fetch failed, rerun `./install/install.sh --plugins-only`.
An incomplete existing directory needs review before installation can continue.

## Validation

Run checks from the repository root with Python 3.11+ and uv. Install chezmoi
for deployment tests. Fish 4+, Zsh, Neovim, Starship, jq, bat, eza and oxfmt
enable additional smoke tests. Checks for unavailable applications are skipped.

```bash
bash -n install/install.sh
shellcheck -x install/install.sh
sh tests/test_rex_prompt.sh
uv run python -m unittest discover -s tests -v
```

Run the PowerShell checks separately.

```powershell
pwsh -NoProfile -File tests/test_windows.ps1
```

Tests use temporary directories to parse JSON, TOML and JSONC, compile Neovim
Lua and render remote, detached and merging prompts. They leave installed packages
and the login shell unchanged. The [archived review](archive/repository-review.md)
describes previous configurations and their verification limits.
