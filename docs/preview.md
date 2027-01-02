# Remote previews in Rex

[Home](../README.md) · [Download](#download-or-open-a-copy) · [Shortcuts](#editor-and-file-manager) · [Setup](#linux-setup)

Run these commands on the Linux host. In Rex, Command-click an underlined
filename on macOS or tap it on iPhone. Keep the links private until they expire.

| Task | Command |
| --- | --- |
| List clickable files | `pls` or `pls path/to/folder` |
| Show URLs without OSC 8 support | `pls --links` |
| Open a live preview | `preview report.pdf` |
| Start at a page | `preview --page 3 report.pdf` |
| Freeze the current version | `preview --snapshot report.pdf` |
| Request a ten-minute link | `preview --minutes 10 report.pdf` |
| Include a specific local asset | `preview index.html --asset site.css` |
| Print only the preview URL | `preview --link report.pdf` |
| Inspect running previews | `preview --list` |
| Stop one file or service | `preview --stop report.pdf` or `preview --stop UNIT` |
| Stop listings of the current directory | `preview --stop .` |

Rex forwards the loopback viewer. Saving a replacement at the same path
refreshes a live preview. Name each local asset explicitly. Use trusted HTML only.
Matching files, assets and durations reuse the original expiry. Changing
`--minutes` creates a separate link. Stop the previous service by unit name
to revoke its links early.

`pls` creates one service per listing and loads files on demand. It excludes
hidden files and symlinks from previews. Piped output defaults to plain names.
Repeating a listing reuses its original expiry, two hours by default.

## Download or open a copy

Select **下载原件** in the viewer, including previews opened from `pls`.
Markdown downloads keep the source text. HTML downloads include only the entry file.

| Task | Command |
| --- | --- |
| Print a download link to the latest complete version | `preview --download report.pdf` |
| Download a fixed version via a link | `preview --snapshot --download report.pdf` |
| Get `url` and `download_url` together | `preview --json report.pdf` |
| Download and open in a client app | `ropen report.pdf` |

Both links expire together. Stopping the preview revokes them both.
Interactive Fish and Zsh sessions in Rex on Linux also accept `open` for
client handoff. Files of 100 MiB or more require terminal confirmation.
The CLI prompts only with a TTY.

## Editor and file manager

| App | Keys | Action |
| --- | --- | --- |
| Yazi | Enter | Preview PDFs, common images and HTML. Edit Markdown |
| Yazi | `g p` · `g o` · `O` | Preview, open on client or choose from the menu |
| Neovim | `Space f p` · `Space f o` | Preview the saved file or open it in the native app |
| Neovim | `Space f u` | Open a path or HTTP URL at the cursor |
| Neovim | `Space l p` | Preview compiled TeX output |

Neovim shortcuts use Normal mode. Compile TeX separately. The mapping checks
the source directory and `build`, `out` and `output` folders and honors a
relative `% !TeX root = main.tex` directive. On desktops outside Rex, Yazi
uses the desktop launcher.

## Linux setup

chezmoi deploys the [remote-preview skill](../home/dot_agents/skills/remote-preview/SKILL.md),
viewer and wrappers. The full installer supplies uv, Python 3.11+ and Pandoc.
Run `preview --doctor` to check the viewer and systemd user manager. The host
needs a user bus and `systemd-run` with `--expand-environment`.

When migrating, move the old skill symlink aside before applying and keep
the original source until earlier preview sessions expire. See
[tool selection](chezmoi.md#related-switches) to manage `remote-preview`
and `ropen` independently.

### PDF.js

The [external manifest](../home/.chezmoiexternal.toml) pins the archive and
SHA-256 digest. Extraction includes viewer modules, resources and licenses
without running package scripts. The first normal apply needs npm registry access.

For offline configuration, use `DOTFILES_SKIP_PDFJS=1 chezmoi apply` or
`./install/install.sh --links-only`. A later normal apply installs the assets.
After checking the [source directory](chezmoi.md#source-directory), use
`chezmoi update` for regular updates.
