"""Preview or back up retired Neovim plugins. Run after applying the new config."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

# Explicit ownership avoids touching user-installed plugins that aren't in the repo.
RETIRED = {
    "copilot.lua": "zbirenbaum/copilot.lua",
    "mini.diff": "craftzdog/mini.diff",
    "solarized-osaka.nvim": "craftzdog/solarized-osaka.nvim",
    "trouble.nvim": "folke/trouble.nvim",
}
SERVER = "copilot-language-server"


def unchanged(path, spec, source):
    if not path.is_dir() or path.is_symlink() or not (path / ".git").is_dir():
        return False
    if spec.get("src") != "https://github.com/" + source:
        return False

    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                                       cwd=path, text=True).rstrip()

    return (git("rev-parse", "HEAD") == spec.get("rev")
            and git("remote", "get-url", "origin") == spec["src"]
            and git("status", "--porcelain", "--untracked-files=all") in ("", "?? doc/tags"))


def plan(config, data, plugins):
    folder = config / "lua/wudyma/plugins"
    active = "\n".join(path.read_text(encoding="utf-8") for path in folder.glob("*.lua"))
    if not (folder / "init.lua").is_file():
        raise SystemExit("Apply the Neovim configuration first.")
    paths = []
    names = []
    for name, src in RETIRED.items():
        path = data / "site/pack/core/opt" / name
        if src in active or not unchanged(path, plugins.get(name, {}), src):
            continue
        paths.append(path)
        names.append(name)
    if "copilot.lua" in names and SERVER not in active:
        server = data / "copilot.lua/lsp"
        if server.is_dir() and not server.is_symlink():
            paths.append(server)
        package = data / "mason/packages" / SERVER
        receipt = package / "mason-receipt.json"
        link = data / "mason/bin" / SERVER
        if receipt.is_file() and json.loads(receipt.read_text(encoding="utf-8")).get("name") == SERVER:
            if link.is_symlink() and link.resolve().is_relative_to(package.resolve()):
                paths.extend([link, package])
            elif not any(link.parent.glob(SERVER + "*")):
                paths.append(package)
            else:
                print("Keep Mason package with a custom launcher. Use :MasonUninstall", SERVER)
    for path in paths:
        if path.parent.resolve() != path.parent or (path.is_symlink() and path.name != SERVER):
            raise SystemExit(f"Unexpected symlink: {path}")
    return paths, names


def cleanup(config, data, state, apply):
    lock = config / "nvim-pack-lock.json"
    if not lock.is_file() or lock.is_symlink():
        print("No regular local Neovim lockfile to update.")
        return
    original = lock.read_bytes()
    manifest = json.loads(original)
    paths, names = plan(config, data, manifest["plugins"])
    for path in paths:
        print("Back up" if apply else "Would back up", path)
    if not paths or not apply:
        return
    state.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="nvim-retired-", dir=state))
    print("Backup:", backup)
    shutil.copy2(lock, backup / lock.name)
    for name in names:
        del manifest["plugins"][name]
    moved = []
    try:
        for path in paths:
            target = backup / path.relative_to(data)
            target.parent.mkdir(parents=True, exist_ok=True)
            path.rename(target)
            moved.append((path, target))
        if lock.read_bytes() != original:
            raise RuntimeError("Neovim lockfile changed during cleanup")
        with tempfile.NamedTemporaryFile(dir=config, delete=False) as tmp:
            tmp.write((json.dumps(manifest, indent=2) + "\n").encode())
        os.replace(tmp.name, lock)
    except BaseException:
        for path, target in reversed(moved):
            target.rename(path)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Move verified files to a backup after closing Neovim")
    args = parser.parse_args()
    home = Path.home()
    if os.name == "nt":
        config = Path(os.environ["LOCALAPPDATA"]) / "nvim"
        data = Path(os.environ["LOCALAPPDATA"]) / "nvim-data"
    else:
        config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "nvim"
        data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "nvim"
    cleanup(config.resolve(), data.resolve(), home / ".local/state/dotfiles", args.apply)
