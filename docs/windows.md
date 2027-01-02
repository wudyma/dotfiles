# Windows setup

[Home](../README.md) · [Installer options](chezmoi.md#installer-options) · [Repair Codex](#repair-codex-on-path)

## First session

Use [Rex](https://www.superlogical.com/rex/docs/windows/running) as your regular
Windows user. The installer leaves the Rex client, server and startup mode alone.

1. Open PowerShell 7.2+. If you only have Windows PowerShell 5.1, install
   `Microsoft.PowerShell` with WinGet and open `pwsh`.
2. Enable Developer Mode or make sure your account can create the Neovim
   directory symlink.
3. Follow the [Windows install steps](../README.md#windows). Full setup uses
   the [WinGet manifest](../install/packages/winget.json), PSReadLine and PSFzf
   from PSGallery, and [Maple Mono NF CN VF](pulse.md#terminal-fonts). If a
   font is locked, setup continues with the configuration and reports the
   failure at the end. Close apps using the font and retry with `-FontsOnly`.
4. Open a new Rex block and run `cm tools` and `cm status`. If the installer
   reported a different checkout, check the [chezmoi source directory](chezmoi.md#source-directory).

Use a separate Linux checkout and chezmoi installation in WSL.

## Profile and key bindings

The [PowerShell profile](../home/Documents/PowerShell/Microsoft.PowerShell_profile.ps1)
loads `~/Documents/PowerShell/Profile.local.ps1` for machine-specific settings.
If Documents is redirected, the installer creates a forwarding profile only when
the destination is missing. For an existing profile, review and add the suggested loader.

| Key | Action |
| --- | --- |
| `Ctrl+R` · `Ctrl+T` | Search history or files with PSFzf |
| `Ctrl+F` · `Ctrl+]` | [Pick a project](shells.md#project-navigation) or open the dotfiles checkout |
| `Alt+C` | Select a nearby directory |
| `Ctrl+A` · `Ctrl+E` | Jump to the start or end of the line |
| `→` | Move forward or accept the inline suggestion at line end |
| `Ctrl+D` · `Ctrl+L` | Delete a character or clear the screen |

See [Shortcuts.ps1](../home/Documents/PowerShell/Shortcuts.ps1) for CLI aliases.
Use `gcommit`, `gpull`, `gpush` and `gmerge` to avoid PowerShell alias collisions.
Check the [Git signing key](shells.md#git-identity-and-signing) before committing.

## Terminal and clipboard

In Rex, select [Merino Dark](pulse.md#pulse-colors). For the remote clipboard,
see [Neovim 配置说明](../home/dot_config/nvim/README.md#在-rex-和本地终端之间复制).

The stable Windows Terminal Store profile is the fallback. It uses PowerShell,
Pulse, Maple Mono NF CN, 95% opacity and a cyan bar cursor. Reopen it after
applying. Existing color schemes remain available. Use `Ctrl+Shift+C` and
`Ctrl+Shift+V` for copy and paste. `Ctrl+C` interrupts commands and `Ctrl+V`
passes through to Neovim.

## Repair Codex on PATH

To resume a failed deployment or repair an existing WinGet installation of
Codex CLI, run these commands from the updated checkout in PowerShell 7.
The bat cache and deployment record use native command scripts. When a tool
is disabled, a command script passes a fixed command to PowerShell 7 and
reads the withdrawal plan separately as JSON. This leaves the execution
policy unchanged.

```powershell
pwsh -NoProfile -File .\install\install.ps1 -LinksOnly
& .\home\Documents\PowerShell\Path.ps1
Get-Command codex -CommandType Application
codex --version
```

New interactive PowerShell sessions refresh PATH even if the Rex server
is still running. The installer checks both user and machine WinGet links.
If only the architecture-specific executable exists, it adds
`%LOCALAPPDATA%\dotfiles\bin` to the user PATH and sets up two files there.

| File | Owner and purpose |
| --- | --- |
| [`codex.cmd`](../home/AppData/Local/dotfiles/bin/codex.cmd) | chezmoi deploys the shared launcher when the machine-specific file exists |
| `codex-winget.cmd` | The installer records the exact WinGet executable on this PC |

`-LinksOnly` updates a recognized WinGet target after a package move or
restored alias. It migrates the original one-line launcher and preserves
custom launchers. `cm tools --check` lists the installer fallback separately
from the Codex theme and checks its target without running it. Inspect local
edits with `cm diff "$env:LOCALAPPDATA\dotfiles\bin\codex.cmd"`.
If a configured Codex Desktop helper is missing, the launcher skips the affected
integrations and uses embedded mode for that invocation, including `resume` and
`fork`. Once the helpers return, Codex can use its shared background server again.
