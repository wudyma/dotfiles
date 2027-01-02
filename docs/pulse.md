# Pulse

[Home](../README.md) · [Fonts](#terminal-fonts) · [Colors](#pulse-colors) · [AI tools](#ai-tools) · [Cursor](#cursor) · [Prompt](#pulse-prompt)

## Terminal fonts

Set the font on the device running Rex. The remote host only needs the dotfiles.
In **Settings → Terminal → Typography**, choose **Maple Mono NF CN** for the
desktop variable font. On iPhone, use the built-in **JetBrains Mono**.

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

### Upgrade fonts

Run these commands on the **computer running Rex**. They work from any
directory in Fish, Zsh and PowerShell after applying the shell configuration.

| Command | Action |
| --- | --- |
| `cm fonts` | Verify both user font files offline and check for old static faces. On Windows, check the user registry entries too. |
| `cm fonts --check` | Compare the pin with the latest public release using [chezmoi](https://www.chezmoi.io/reference/templates/github-functions/gitHubLatestRelease/). No GitHub CLI or login required. |
| `cm fonts --update` | Install or repair the version pinned in the local checkout. Reopen Rex after an upgrade. |

The local version appears only when both files match the pinned SHA-256
hashes. A mismatch can mean a different release or a damaged file.
`cm tools --check` includes the same offline status. Neither check changes
fonts or the repository.

If the upstream release is newer, first review the release and update the
[manifest](../install/packages/maple-mono.json) with the version, archive
digest and both file digests. Once that change reaches the client checkout,
run `cm fonts --update`. The command leaves Git and other tools untouched.

Without the shell shortcuts, run the installer from the repository root.

**macOS and Linux**

```sh
./install/install.sh --fonts-only
```

**Windows**

```powershell
pwsh -NoProfile -File .\install\install.ps1 -FontsOnly
```

The Unix command uses `jq`, `curl`, `unzip` and `sha256sum` or `shasum`.
Full setup installs fonts on macOS, Windows and Linux desktops. Use
`--no-fonts` or `-NoFonts` to skip them. On Linux, `cm fonts --update` and
`--fonts-only` also work without `DISPLAY` or `WAYLAND_DISPLAY`.
Running `chezmoi apply` alone leaves the installed fonts unchanged.

Both installers verify the [official archive](https://github.com/subframe7536/maple-font/releases)
and both variable faces with SHA-256 before replacing fonts. Matching files
skip the download.

- **Backups** — Previous standard NF CN faces from the user font directory
  move to `$XDG_STATE_HOME/dotfiles/fonts` (normally `~/.local/state/dotfiles/fonts`)
  on Unix and `%LOCALAPPDATA%\dotfiles\font-backups` on Windows. Windows also
  backs up user registry mappings.
- **Locked font** — Close apps that use it and retry from a PowerShell window
  with a different font.
- **Missing or duplicate faces** — Reopen Rex. On Windows, sign out and back in
  if needed. Check system-wide installations and font managers for other copies.

## Pulse colors

Select **Merino Dark** in Rex and keep truecolor enabled. Windows Terminal and
Neovim's terminal share the [16 ANSI colors](../home/.chezmoitemplates/pulse/merino.json).
For application colors, edit `[pulse]` in [pulse.toml](../home/.chezmoidata/pulse.toml),
run `chezmoi apply` and open a new shell. Starship and all other Pulse templates
read these colors independently. Disabling Starship leaves the palette available.

fzf respects `FZF_DEFAULT_OPTS`, `FZF_DEFAULT_OPTS_FILE` and `NO_COLOR`.
Narrow Neovim windows prioritize the file and diagnostics.

### bat, delta and Yazi

bat, delta, Yazi and Codex use the same [TextMate theme](../home/.chezmoitemplates/pulse/Pulse.tmTheme).
A full apply rebuilds the bat cache when the theme changes. After a cache
reset or a files-only apply, run `bat cache --build` and check
`bat --list-themes` and `delta --list-syntax-themes` for Pulse.
Yazi needs no theme download. Old local flavors can remain unused.
Yazi 26+ uses the `[mgr]` table and `%s` opener arguments. It keeps the default
file-opening rules and supports Neovim on Unix and Windows.

## AI tools

| Client | Activation |
| --- | --- |
| Codex | Run `/theme` and choose Pulse for fenced code and diffs. |
| Claude Code | macOS and Linux select Pulse in `settings.json`. On Windows, choose Pulse in `/theme` or use the [settings below](#claude-code). |
| Pi | Open `/settings` and choose **Pulse** under **Theme**. Try it for one session with `pi --use-theme Pulse`. |
| dsh-tui | Run `/theme pulse` to switch immediately and `/theme status` to check the active theme. |

The `codex` and `pi` groups each ship only a theme. Rex preferences,
theme selections in these clients and login data stay local. If you use a custom
agent directory, copy the corresponding theme to its `themes` subdirectory.
Before opting out, select a built-in theme in the client.
Sign in to Claude and Codex on each machine. The installer supplies no credentials.

### Claude Code

chezmoi deploys `~/.claude/CLAUDE.md` on all platforms. Review the personal API
provider and Unix shell helper in [settings.json](../home/private_dot_claude/settings.json)
before use. Windows keeps `~/.claude/settings.json` local. If an earlier install
copied the Unix version, check `apiKeyHelper` before launching Claude.

Claude Code's [status line](../home/private_dot_claude/statusline.jq.tmpl) uses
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

### Pi

Pi reads its [native theme](../home/private_dot_pi/agent/themes/Pulse.json.tmpl)
from `~/.pi/agent/themes/Pulse.json`. It uses the Pulse palette for the editor,
Markdown, code, tool output, diffs and HTML exports. Pi saves your selection
in `~/.pi/agent/settings.json` alongside your local model preferences.

### dsh-tui

dsh-tui reads its [Pulse theme](../home/private_dot_dsh-tui/themes/pulse.json.tmpl)
from `~/.dsh-tui/themes/pulse.json`. Its syntax and diff text colors follow
Codex Pulse. Colored dots distinguish tools, and light blue marks user labels.
The cyan caret applies to image focus and the fallback caret drawn by dsh-tui.
Ordinary input uses the native terminal cursor. `DSH_TUI_THEME` takes precedence
over the selection saved in `~/.dsh-tui/theme.json`.

The `dsh-tui` group also sets `values.pageMargin` to `none` in
`~/.dsh-tui/settings.json` so chat and input use the full terminal area.
The [settings template](../home/private_dot_dsh-tui/modify_private_settings.json)
preserves other preferences. Disabling the group leaves this shared file
in place. You can then change the margin in `/settings` without chezmoi
reapplying it.

## Cursor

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

## Pulse prompt

[Starship](../home/dot_config/starship.toml.tmpl) keeps the path, branch and Git state
on the first line and the command on the second. A detached HEAD shows its
short hash. Git counts use `+` for staged, `~` for modified, `?` for untracked,
`−` for deleted and `!` for conflicts. A red `×` shows the last exit code.
The host uses a muted `@` and regular amber text so the bold path stands out.
Pulse uses forward slashes for display and abbreviates the default ghq prefix
`~/repos/github.com/`. Other hosts keep their domain within the directory
depth limit.

### Local and remote hosts

[Fish](../home/dot_config/fish/pulse.fish), [Zsh](../home/dot_config/zsh/integrations.zsh.tmpl)
and [PowerShell](../home/Documents/PowerShell/Pulse.ps1) show `◇` locally, including
local Rex sessions. SSH and remote Rex sessions show `◆` and the hostname.
At shell startup Pulse checks the apps attached to the current Rex session once.
A local viewer takes precedence when both local and remote viewers are connected.
Fish and Zsh share a [Rex check](../home/dot_config/starship/rex-remote.sh) that
uses `jq`. An unavailable check defaults to local.

For connections Rex cannot distinguish, set `PULSE_REX_REMOTE` in your
machine-local configuration. Use `1` for remote or `0` for local. SSH always
takes precedence. Open a new shell after changing the setting or switching viewers.

| Shell | File | Example for a remote Rex host |
| --- | --- | --- |
| Fish | `~/.config/fish/config-local.fish` | `set -gx PULSE_REX_REMOTE 1` |
| Zsh | `~/.config/zsh/local.zsh` | `export PULSE_REX_REMOTE=1` |
| PowerShell | `Profile.local.ps1` | `$env:PULSE_REX_REMOTE = '1'` |

### Prompt width and history

| Columns | Fish and PowerShell | Fish environment and duration |
| --- | --- | --- |
| 100 or more | Full path layout, up to 19 branch characters | First line |
| 72–99 | GitHub paths as `owner/repo`, up to 12 branch characters | Right of the input, hidden for long commands |
| Below 72 | Final directory, plain branch name, no duration | Environment on the right |

PowerShell keeps the environment and any timing on the first line. Fish skips
the extra blank line below 20 rows or after an interactive app such as Neovim,
Lazygit, Codex or Claude Code.

Wide and medium prompts show durations from 5 seconds and use a 45-second
notification threshold. Interactive sessions such as `c`, `claude-yolo`,
`pi`, `dsh-tui` and `dst` skip timing. Batch commands such as `c -p`,
`pi --print`, `dsh-tui run` and `codex exec` keep it.

In Fish, Enter folds the previous prompt into a short directory and optional
host. To change folding, use the commands below. Set `STARSHIP_CONFIG` before
starting Fish or PowerShell to use a custom theme and bypass the Pulse hooks.

| Shell | Keep the full prompt | Restore folding |
| --- | --- | --- |
| Fish | `disable_transience` | `enable_transience` |
| PowerShell | `Disable-TransientPrompt` | `Enable-TransientPrompt` |
