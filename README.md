# dotfiles

Personal [chezmoi](https://www.chezmoi.io/) configuration for macOS, Linux and Windows.
Fish is the default on Unix, with Zsh available as a fallback. Windows uses
PowerShell 7. [Pulse](docs/pulse.md) ties together Rex, Starship, Neovim, Git and AI tools.

## Install

With Git installed, run the preview for your platform. Check the
[Git identity and signing key](docs/shells.md#git-identity-and-signing) and
[Claude provider](docs/pulse.md#claude-code) before applying these settings.

[Deploy configs only](docs/chezmoi.md#configuration-only) ·
[Installer options](docs/chezmoi.md#installer-options) ·
[Migrate existing symlinks](docs/chezmoi.md#existing-symlinks)

### macOS and Linux

The installer uses Homebrew and sets Fish as the login shell by default.
Headless Linux skips desktop fonts.

```sh
git clone https://github.com/wudyma/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
./install/install.sh --dry-run
```

To install, run `./install/install.sh`.

### Windows

Use PowerShell 7.2+ with WinGet as your regular user. Enable Developer Mode
or grant permission to create the Neovim directory symlink.

```powershell
git clone https://github.com/wudyma/dotfiles.git "$HOME/.dotfiles"
Set-Location "$HOME/.dotfiles"
pwsh -NoProfile -File .\install\install.ps1 -DryRun
```

To install, run `pwsh -NoProfile -File .\install\install.ps1`.

## Daily use

Open a new terminal after setup. In Fish, Zsh and PowerShell, `cm` runs chezmoi.

| Command | Purpose |
| --- | --- |
| `cm tools` | List managed tools, their status and paths |
| `cm tools --all` | Include packages, plugins and language tools |
| `cm tools --check` | Check dependencies, fonts, Git integrations, the Neovim lockfile and leftover files |
| `cm fonts` | [Verify, check for updates or repair Maple Mono](docs/pulse.md#upgrade-fonts) |
| `cm status` · `cm diff` | Review pending changes |
| `cm apply` · `cm verify` | Deploy changes, then check the result |
| `cmg` | Open the dotfiles repository in Lazygit |

## Guides

- **[chezmoi](docs/chezmoi.md)** · [Enable or disable tools](docs/chezmoi.md#choose-tools-per-machine), edit files and restore settings.
- **[Shells and Git](docs/shells.md)** · Shortcuts, Zsh, ghq, uv, Bun, SSH signing and delta.
- **[Windows](docs/windows.md)** · PowerShell, Windows Terminal, WSL and [Codex PATH repair](docs/windows.md#repair-codex-on-path).
- **[Pulse](docs/pulse.md)** · [Rex fonts](docs/pulse.md#terminal-fonts), [AI themes](docs/pulse.md#ai-tools), cursor and prompt.
- **[Neovim 配置说明](home/dot_config/nvim/README.md)** · 快捷键、跨端剪贴板、语言服务与插件管理。
- **[Remote previews](docs/preview.md)** · View, download and open Linux files in Rex.
- **[Maintenance](docs/maintenance.md)** · Repository layout, plugin updates and tests.
