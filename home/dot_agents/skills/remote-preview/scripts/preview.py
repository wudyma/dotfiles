"""Publish one short-lived, verified snapshot on loopback for Rex or SSH."""
import argparse
import hashlib
import http.client
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

MAIN = set(".pdf .html .htm .png .jpg .jpeg .svg .gif .webp .avif .txt .md .markdown .json .csv".split())
ASSETS = MAIN | set(".css .js .mjs .woff .woff2 .ttf .otf .ico .webm .mp4 .mp3 .wav .wasm".split())
CSP = ("default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; "
       "style-src 'self' 'unsafe-inline'; object-src 'none'; worker-src 'none'; "
       "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")


def entries(main, assets):
    ext = main.suffix.lower()
    if ext not in MAIN or not main.is_file() or main.is_symlink():
        raise ValueError("Choose a supported regular file, not a symlink or directory")
    root = main.parent.resolve()
    files = {"preview" + ext: root / main.name}
    for item in assets:
        rel = Path(item)
        path = root / rel
        if (rel.is_absolute() or any(p.startswith(".") for p in rel.parts)
                or path.resolve() != path or not path.is_file()
                or path.suffix.lower() not in ASSETS or rel.as_posix() in files):
            raise ValueError(f"Invalid or duplicate asset: {item}")
        files[rel.as_posix()] = path
    return files


def byte_span(header, size):
    if not header:
        return 0, size
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match:
        raise ValueError
    first, last = match.groups()
    start = int(first) if first else max(0, size - int(last))
    end = min(size, int(last) + 1) if first and last else size
    if start >= end:
        raise ValueError
    return start, end


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # The request path is a private capability.

    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)

    def respond(self, body):
        route = unquote(self.path.partition("?")[0])
        if route not in self.server.routes:
            self.send_error(404)
            return
        fd, size, mime = self.server.routes[route]
        requested = self.headers.get("Range")
        try:
            start, end = byte_span(requested, size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(206 if requested else 200)
        if requested:
            self.send_header("Content-Range", f"bytes {start}-{end-1}/{size}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(end - start))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if mime != "application/pdf":
            self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        if body:
            while start < end:
                block = os.pread(fd, min(end - start, 256 * 1024), start)
                if not block:
                    break
                self.wfile.write(block)
                start += len(block)


def serve(folder):
    # Pin the snapshots before the launcher removes their temporary names.
    names = json.loads((folder / "names").read_text())
    prefix = "/" + secrets.token_urlsafe(18) + "/"
    with ThreadingHTTPServer(("127.0.0.1", 0), Preview) as server:
        server.routes = {}
        for i, name in enumerate(names):
            fd = os.open(folder / str(i), os.O_RDONLY)
            mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
            if Path(name).suffix.lower() in {".md", ".markdown", ".txt", ".csv"}:
                mime = "text/plain; charset=utf-8"
            server.routes[prefix + name] = fd, os.fstat(fd).st_size, mime
        (folder / "starting").write_text(json.dumps([server.server_port, prefix]))
        (folder / "starting").rename(folder / "ready")
        server.serve_forever()


def verify(port, route, source):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", quote(route))
        with conn.getresponse() as reply, source.open("rb") as original:
            if reply.status != 200 or hashlib.file_digest(reply, "sha256").digest() != (
                    hashlib.file_digest(original, "sha256").digest()):
                raise RuntimeError(f"Preview mismatch: {source.name}")
    finally:
        conn.close()


def launch(files, minutes):
    unit = f"remote-preview-{secrets.token_hex(6)}.service"
    with tempfile.TemporaryDirectory(prefix="remote-preview-") as tmp:
        folder = Path(tmp)
        for i, source in enumerate(files.values()):
            shutil.copyfile(source, folder / str(i))
        (folder / "names").write_text(json.dumps(list(files)))
        expires = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).astimezone()
        subprocess.run([
            "systemd-run", "--user", "--quiet", "--collect", "--unit", unit,
            "--expand-environment=no", f"--property=RuntimeMaxSec={minutes * 60}",
            "--property=NoNewPrivileges=yes", "--property=UMask=0077",
            shutil.which("uv"), "run", "--no-project", "--no-cache", "--offline", "--python", ">=3.11",
            "python", "-IB", str(Path(__file__).resolve()), "--serve", tmp,
        ], check=True)
        try:
            deadline = time.monotonic() + 10
            ready = folder / "ready"
            while not ready.exists():
                if time.monotonic() > deadline:
                    raise RuntimeError(f"Startup timeout, check journalctl --user -u {unit}")
                time.sleep(0.05)
            port, prefix = json.loads(ready.read_text())
            for name, source in files.items():
                verify(port, prefix + name, source)
        except BaseException:
            subprocess.run(["systemctl", "--user", "stop", unit], check=False)
            raise
    return dict(url=f"http://localhost:{port}{prefix}{next(iter(files))}",
                expires=expires.isoformat(timespec="seconds"), unit=unit, verified=len(files))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--serve"]:
        serve(Path(sys.argv[2]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--asset", action="append", default=[], help="Relative to the input file")
    parser.add_argument("--minutes", type=int, default=120)
    args = parser.parse_args()
    if not 1 <= args.minutes <= 1440:
        parser.error("Choose 1 to 1440 minutes")
    try:
        print(json.dumps(launch(entries(args.file, args.asset), args.minutes)))
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
