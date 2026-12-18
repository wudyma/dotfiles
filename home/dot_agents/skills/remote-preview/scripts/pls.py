"""List files with private OSC 8 links to the Rex live viewer."""
import argparse
import fcntl
import os
from pathlib import Path
import secrets
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live import launch, registry, runtime
from preview import MAIN


def scan(directory):
    items = []
    with os.scandir(directory) as listing:
        for item in listing:
            name = item.name
            if name.startswith("."):
                continue
            folder = item.is_dir(follow_symlinks=False)
            link = (name.isprintable() and Path(name).suffix.lower() in MAIN
                    and item.is_file(follow_symlinks=False))
            label = name if name.isprintable() else repr(name)
            items.append((folder, label + ("/" if folder else ""), link))
    return sorted(items, key=lambda item: (not item[0], item[1].casefold(), item[1]))


def links(directory, names, minutes):
    root = runtime()
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for row in registry(root):
            if (row["file"] == str(directory) and row.get("listing", {}).keys() == names
                    and row.get("minutes") == minutes and row.get("url")):
                break
        else:
            row = launch(root, dict(file=str(directory), snapshot=False, minutes=minutes,
                                    listing={name: secrets.token_urlsafe(24) for name in names}), minutes)
    return {name: row["url"] + token + "/" for name, token in row["listing"].items()}


def line(label, url, plain_links=False):
    if not url:
        return label
    if plain_links:
        return label + "  " + url
    return f"\033]8;;{url}\033\\\033[4m{label}\033[24m\033]8;;\033\\"


def icon(folder, label, supported):
    if folder:
        return "📁 "
    if not supported:
        return "   "
    suffix = Path(label).suffix.lower()
    if suffix in {".md", ".markdown"}:
        return "📝 "
    if suffix in {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif"}:
        return "🖼️  "
    return "📄 "


def cli():
    parser = argparse.ArgumentParser(prog="pls", description="List files with clickable Rex live previews.")
    parser.add_argument("directory", type=Path, nargs="?", default=Path("."))
    parser.add_argument("--links", action="store_true", help="print full URLs even when piped")
    parser.add_argument("--minutes", type=int, default=120, help="link lifetime (1–1440, default 120)")
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error("--minutes must be between 1 and 1440")
    directory = args.directory.expanduser().resolve(strict=True)
    items = scan(directory)
    names = {name for _, name, supported in items if supported}
    urls = {}
    interactive = sys.stdout.isatty() and os.getenv("TERM") != "dumb" and not args.links
    if names and (args.links or interactive):
        urls = links(directory, names, args.minutes)
    for folder, label, supported in items:
        prefix = icon(folder, label, supported) if interactive else ""
        print(prefix + line(label, urls.get(label) if supported else None, args.links))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        cli()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"pls: {exc}")
