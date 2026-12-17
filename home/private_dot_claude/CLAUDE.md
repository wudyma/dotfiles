# Tool preferences

- Use uv for all Python work. Run scripts with `uv run script.py`, inline Python with `uv run python`, and commands with `uv run` or `uvx`. Manage environments and packages with `uv venv`, `uv sync`, `uv add` or `uv pip`. For standalone commands with a read-only cache, use `uv run --no-cache --no-project python`.
- Use Bun for all Node.js, JavaScript and TypeScript work. Use `bun run` for scripts, `bun install` or `bun add` for dependencies and `bunx --bun` for one-off tools. Preserve the project's lockfiles.
- Use the authenticated `gh` CLI for GitHub account and repository API operations. Check the active account before using private data or making changes. Keep credentials out of files in the project and out of command output.
- Pass these preferences to delegated agents and apply them to commands in examples and skills.

## GitHub access

- Default to read-only operations. Before a push, publication, deletion, permission change or other remote write, require explicit user authorization covering this target and action. A commit request covers only the local commit. Apply this to Git, gh, APIs, scripts, skills and delegated work. Do not bypass approval through another tool.
- Verify the active GitHub account, repository and destination first. Stop on an unexpected account, remote, privilege or visibility change. Never print credentials, inspect token contents, pass them to untrusted code or include them in Git, logs or unencrypted backups.
- Treat downloaded code and project installation hooks as untrusted until reviewed. Inspect first. For a standalone untrusted script use `~/.local/bin/agent-isolate FILE` with no secrets in its input. If isolation is unavailable, do not run it on the host. Do not execute untrusted projects with a signed-in home directory or agent socket exposed.

## Claude Code and dotfiles

- For changes to Claude Code settings, use the `update-config` skill when available. Keep credentials and machine-specific permissions local.
- chezmoi deploys `CLAUDE.md` and `settings.json` from `~/.dotfiles/home/private_dot_claude/` to `~/.claude/`. Compare the two copies before editing and preserve local changes. Preview and apply only the requested files using their destination paths, for example `chezmoi diff ~/.claude/CLAUDE.md` and `chezmoi apply ~/.claude/CLAUDE.md`.
- Check `cm tools` in interactive Fish or Zsh for the current configuration groups. In other shells, run `chezmoi execute-template '{{ template "tools" . }}'`. To disable a tool on one machine, edit `disabledTools` under `[data]` in that machine's chezmoi configuration.
- Keep Fish independent of Zsh and Oh My Zsh. Use native Fish functions and completions for Fish shortcuts.
