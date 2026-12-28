# ── Homebrew ─────────────────────────────────────────────────────────
# Bootstrap note: fish itself is installed via `brew install fish`, so
# Homebrew must already exist by the time this config runs.  The initial
# Homebrew installation is handled by install/install.sh.
# This block only sets up the fish-side environment (PATH, MANPATH, etc.).
if test -f /opt/homebrew/bin/brew
    /opt/homebrew/bin/brew shellenv fish | source
else if test -f /usr/local/bin/brew
    /usr/local/bin/brew shellenv fish | source
else if status is-interactive
    echo "⚠  Homebrew not found. Run install/install.sh first." >&2
end

# macOS eza defaults to ~/Library/Application Support/eza.
if not set -q EZA_CONFIG_DIR; and test -f "$HOME/.config/eza/theme.yml"
    set -gx EZA_CONFIG_DIR "$HOME/.config/eza"
end
