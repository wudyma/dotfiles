"""Loopback-only live viewer for Rex. The original preview.py snapshot API stays independent."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
from urllib.parse import quote, unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from preview import entries, byte_span, verify

PDFJS = Path.home() / ".local/share/remote-preview/pdfjs"
UNIT = re.compile(r"remote-view-[a-f0-9]{16}\.service")
SHELL_CSP = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
             "connect-src 'self'; worker-src 'self' blob:; img-src 'self' data: blob:; font-src 'self' blob: data:; "
             "frame-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
DOC_CSP = ("sandbox allow-scripts; default-src 'none'; img-src 'self' data: blob:; "
           "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; font-src 'self' data:; "
           "media-src 'self' blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")


def runtime():
    root = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "remote-preview"
    root.mkdir(exist_ok=True, mode=0o700)
    if root.is_symlink() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError("Unsafe runtime directory")
    return root


def publish(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    tmp.replace(path)


def signature(st):
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("Expected a regular file")
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def attachment(name):
    # Keep the header ASCII and supply the original Unicode basename to browsers.
    name = re.sub(r"[\x00-\x1f\x7f-\x9f/\\\u202a-\u202e\u2066-\u2069]", "_", name)
    fallback = re.sub(r"[^A-Za-z0-9._ -]", "_", name)
    encoded = quote(name, safe="")
    return f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{encoded}"


def safe_read(file, expected):
    # Open each component relative to its pinned parent. A symlink swap must
    # never grant a viewer access to another file or directory.
    fd = os.open("/", os.O_DIRECTORY)
    try:
        for part in file.parts[1:-1]:
            child = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        with os.fdopen(os.open(file.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=fd), "rb") as stream:
            if signature(os.fstat(stream.fileno())) != expected:
                raise ValueError("File changed while opening")
            data = stream.read()
            if signature(os.fstat(stream.fileno())) != expected or len(data) != expected[2]:
                raise ValueError("File changed while reading")
            return data
    finally:
        os.close(fd)


class Document:
    def __init__(self, config):
        self.paths = {name: Path(path) for name, path in config["files"].items()}
        self.main = next(iter(self.paths))
        self.live = not config["snapshot"]
        self.cond = threading.Condition()
        self.current = None
        self.status = ""
        self.stamp = self.stat()
        self.refresh(self.stamp)

    def stat(self):
        return tuple(signature(p.lstat()) for p in self.paths.values())

    def refresh(self, stamp):
        data = {name: safe_read(path, sig)
                for (name, path), sig in zip(self.paths.items(), stamp, strict=True)}
        raw = data[self.main]
        if self.main.endswith(".pdf") and (b"%PDF-" not in raw[:1024] or b"%%EOF" not in raw[-4096:]):
            raise ValueError("PDF is not complete")
        if self.main.endswith((".md", ".markdown")):
            md = subprocess.run(["pandoc", "--sandbox", "-f", "markdown-raw_html-raw_tex", "-t", "html5",
                                 "--mathml"], input=raw, capture_output=True, check=True, timeout=15)
            data["rendered.html"] = (b'<!doctype html><html><meta charset="utf-8">'
                                     b'<link rel="stylesheet" href="../viewer.css">'
                                     b'<div class="markdown">' + md.stdout + b'</div></html>')
        if self.stat() != stamp:
            raise ValueError("Still writing")
        version = secrets.token_hex(8)
        with self.cond:
            self.current = version, data
            self.stamp = stamp
            self.status = ""
            self.cond.notify_all()

    def monitor(self, keep=lambda: True):
        while keep():
            time.sleep(.45)
            try:
                stamp = self.stat()
                if stamp == self.stamp and not self.status:
                    continue
                time.sleep(.32)
                if stamp == self.stat():
                    self.refresh(stamp)
            except (ValueError, OSError, subprocess.SubprocessError):
                with self.cond:
                    self.status = "正在等待完整文件，暂时保留上一版"
                    self.cond.notify_all()
                time.sleep(1)

    def info(self):
        version = self.current[0]
        return dict(version=version, name=self.paths[self.main].name, main=self.main, download="download/" + version,
                    live=self.live, status=self.status)


class Listing:
    """One port for a listing. Only an open viewer needs a document and watcher."""
    def __init__(self, config):
        self.paths = {token: Path(config["file"]) / name for name, token in config["listing"].items()}
        self.lock = threading.Lock()
        self.opened = {}

    def keep(self, token):
        with self.lock:
            if self.opened[token][1] > time.monotonic():
                return True
            del self.opened[token]
            return False

    def get(self, token):
        with self.lock:
            if token in self.opened:
                doc = self.opened[token][0]
            else:
                path = self.paths[token]
                # Retain the canonical path chosen at listing time. Never re-resolve
                # a parent directory that could since have become a symlink.
                doc = Document({"files": {"preview" + path.suffix.lower(): path}, "snapshot": False})
                threading.Thread(target=doc.monitor, args=(lambda: self.keep(token),), daemon=True).start()
            self.opened[token] = doc, time.monotonic() + 60
            return doc


def static_file(route):
    if route in ("viewer.html", "viewer.js", "viewer.css"):
        return HERE / route
    if re.fullmatch(r"pdfjs/(legacy/build/pdf(\.worker)?\.mjs|"
                    r"(cmaps|standard_fonts|wasm|iccs)/[a-zA-Z0-9_.-]+\.(bcmap|pfb|ttf|wasm|js|icc))", route):
        return PDFJS / route.removeprefix("pdfjs/")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.do_GET()

    def events(self, doc, token):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        while True:
            if token:
                doc = self.server.listing.get(token)
            with doc.cond:
                info = doc.info()
            self.wfile.write(("data: " + json.dumps(info) + "\n\n").encode())
            self.wfile.flush()
            with doc.cond:
                doc.cond.wait_for(lambda: doc.info() != info, timeout=15)

    def do_GET(self):
        try:
            self.respond()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def respond(self):
        path = unquote(self.path.partition("?")[0])
        if not path.startswith(self.server.prefix):
            return self.send_error(404)
        route = path[len(self.server.prefix):] or "viewer.html"
        doc = self.server.doc
        token = None
        if self.server.listing:
            token, slash, route = route.partition("/")
            if not slash or token not in self.server.listing.paths:
                return self.send_error(404)
            route = route or "viewer.html"
        download = re.fullmatch(r"download(?:/([a-f0-9]{16}))?", route)
        if token and (download or route in ("state", "events") or re.fullmatch(r"[a-f0-9]{16}/[^/]+", route)):
            try:
                doc = self.server.listing.get(token)
            except (ValueError, OSError, subprocess.SubprocessError):
                if route == "events":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(b"retry: 3000\n\n")
                    return
                return self.send_error(404)
        if route == "events":
            return self.events(doc, token)
        mime = mimetypes.guess_type(route)[0] or "application/octet-stream"
        policy = SHELL_CSP
        if download:
            # The toolbar pins the visible revision. A CLI link follows the latest
            # complete revision. Neither accepts a client-supplied file path.
            current, files = doc.current
            if download[1] and download[1] != current:
                return self.send_error(404)
            payload = files[doc.main]
            mime = "application/octet-stream"
            policy = "sandbox; default-src 'none'"
        elif route == "state":
            payload = json.dumps(doc.info()).encode()
            mime = "application/json"
        elif file := static_file(route):
            if file.is_symlink() or not file.is_file():
                return self.send_error(404)
            payload = file.read_bytes()
            if route.endswith((".mjs", ".js")):
                mime = "text/javascript"
        else:
            if doc is None:
                return self.send_error(404)
            version, _, name = route.partition("/")
            current, files = doc.current
            if current != version or name not in files:
                return self.send_error(404)
            payload = files[name]
            policy = DOC_CSP
            if name == "rendered.html" and doc.main.endswith((".md", ".markdown")):
                policy = ("sandbox allow-same-origin; default-src 'none'; img-src 'self' data:; "
                          "style-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")
            if route.endswith((".json", ".md", ".markdown", ".csv", ".txt")):
                mime = "text/plain; charset=utf-8"
        size = len(payload)
        try:
            start, end = byte_span(self.headers.get("Range"), size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        partial = self.headers.get("Range")
        self.send_response(206 if partial else 200)
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end-1}/{size}")
        self.send_header("Content-Type", mime)
        if download:
            self.send_header("Content-Disposition", attachment(doc.paths[doc.main].name))
        self.send_header("Content-Length", str(end - start))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Security-Policy", policy)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(memoryview(payload)[start:end])


def serve(path):
    config = json.loads(path.read_text())
    listing = Listing(config) if "listing" in config else None
    doc = None if listing else Document(config)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.doc = doc
        server.listing = listing
        server.prefix = "/" + secrets.token_urlsafe(24) + "/"
        config["url"] = f"http://localhost:{server.server_port}{server.prefix}"
        if doc:
            config["download_url"] = config["url"] + "download"
            config["version"] = doc.current[0]
        if doc and doc.live:
            threading.Thread(target=doc.monitor, daemon=True).start()
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        try:
            publish(path, config)
            server.serve_forever()
        finally:
            path.unlink(missing_ok=True)


def registry(root):
    for file in sorted(root.glob("remote-view-*.json")):
        if not UNIT.fullmatch(file.stem):
            continue
        try:
            row = json.loads(file.read_text())
        except FileNotFoundError:
            continue
        if row["unit"] != file.stem:
            continue
        result = subprocess.run(["systemctl", "--user", "is-active", row["unit"]],
                                capture_output=True, text=True)
        if result.returncode == 0:
            yield row
        elif result.stdout.strip() in {"inactive", "failed", "dead"}:
            file.unlink(missing_ok=True)
        elif result.stdout.strip() != "deactivating":
            raise RuntimeError("Cannot check user service state")


def stop(unit):
    if not UNIT.fullmatch(unit):
        raise ValueError("Unexpected unit")
    subprocess.run(["systemctl", "--user", "stop", unit], check=True)


def start(root, files, args, active):
    main = next(iter(files))
    if main.endswith((".md", ".markdown")) and not shutil.which("pandoc"):
        raise ValueError("Markdown preview requires Pandoc")
    if main.endswith(".pdf") and not all((PDFJS / "legacy/build" / filename).is_file()
                                         for filename in ("pdf.mjs", "pdf.worker.mjs")):
        raise ValueError("Run chezmoi apply to install PDF.js, then preview --doctor")
    mapping = {name: str(p) for name, p in files.items()}
    for row in active:
        if (not args.snapshot and not row["snapshot"] and row.get("files") == mapping
                and row.get("minutes") == args.minutes and row.get("download_url")):
            return row
    return launch(root, dict(files=mapping, file=str(files[main]), snapshot=args.snapshot,
                             minutes=args.minutes), args.minutes)


def launch(root, row, minutes):
    unit = f"remote-view-{secrets.token_hex(8)}.service"
    path = root / (unit + ".json")
    expires = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).astimezone()
    row.update(unit=unit, expires=expires.isoformat(timespec="seconds"))
    publish(path, row)
    try:
        subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--unit", unit,
                        "--expand-environment=no", f"--property=RuntimeMaxSec={minutes * 60}",
                        "--property=NoNewPrivileges=yes", "--property=UMask=0077",
                        "--property=LimitCORE=0", "--property=StandardError=null",
                        "--setenv=HOME=" + str(Path.home()),
                        "--setenv=PATH=" + os.pathsep.join(dict.fromkeys(
                            [str(Path(shutil.which("pandoc") or "/usr/bin/pandoc").parent), "/usr/bin", "/bin"])),
                        sys.executable, "-IB", str(Path(__file__).resolve()), "--serve", str(path)], check=True)
        deadline = time.monotonic() + 20
        check_at = time.monotonic() + 1
        while time.monotonic() < deadline:
            if path.exists():
                row = json.loads(path.read_text())
                if "url" in row:
                    port = int(row["url"].split(":")[2].split("/")[0])
                    for name, source in row.get("files", {}).items():
                        verify(port, "/" + row["url"].split("/", 3)[3] + row["version"] + "/" + name, Path(source))
                    return row
            if time.monotonic() >= check_at:
                if subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode:
                    raise RuntimeError("Viewer failed to start. Check that the input file is complete.")
                check_at = time.monotonic() + 1
            time.sleep(.1)
        raise RuntimeError("Could not start the viewer. Check that the file is complete.")
    except BaseException:
        subprocess.run(["systemctl", "--user", "stop", unit], capture_output=True)
        path.unlink(missing_ok=True)
        raise


def doctor():
    """Check local prerequisites without opening a file or starting a preview."""
    checks = {}
    for name in ("systemd-run", "systemctl", "pandoc"):
        checks[name] = bool(shutil.which(name))
    for name, cmd in [
        ("systemd-run --expand-environment", ["systemd-run", "--help"]),
        ("systemd user manager", ["systemctl", "--user", "show", "--property=Version", "--value"]),
    ]:
        try:
            result = subprocess.run(cmd, timeout=5, capture_output=True, text=True)
            checks[name] = result.returncode == 0 and (
                "--expand-environment" in result.stdout if cmd[0] == "systemd-run" else bool(result.stdout.strip()))
        except (OSError, subprocess.TimeoutExpired):
            checks[name] = False
    checks["viewer"] = all((HERE / ("viewer." + ext)).is_file() for ext in ("html", "js", "css"))
    checks["PDF.js"] = all((PDFJS / "legacy/build" / file).is_file()
                           for file in ("pdf.mjs", "pdf.worker.mjs"))
    print("OK Python", sys.version.split()[0])
    for name, ok in checks.items():
        print("OK" if ok else "Missing or unavailable:", name)
    print("Rex CLI:", "available" if shutil.which("rex") else "optional, use --link with SSH forwarding")
    return int(not all(checks.values()))


def cli():
    parser = argparse.ArgumentParser(prog="preview", description="Live preview via Rex, or print a private link with --link.")
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--asset", action="append", default=[])
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--minutes", type=int, default=120)
    parser.add_argument("--page", type=int)
    action = parser.add_mutually_exclusive_group()
    for flag in ("--doctor", "--list", "--stop-all", "--link", "--json"):
        action.add_argument(flag, action="store_true")
    action.add_argument("--download", action="store_true", help="print the private link to download the original file")
    action.add_argument("--stop", metavar="FILE_OR_UNIT")
    args = parser.parse_args()
    if args.doctor:
        if args.file or args.page or args.asset or args.snapshot:
            parser.error("--doctor takes no file or rendering options")
        return doctor()
    manage = args.list or args.stop or args.stop_all
    if bool(args.file) == bool(manage) or not 1 <= args.minutes <= 1440 or (args.page is not None and args.page < 1):
        parser.error("Choose a file OR a management command. Minutes 1–1440, page >= 1.")
    if args.page and (args.download or not args.file or args.file.suffix.lower() != ".pdf"):
        parser.error("--page requires a PDF viewer")
    root = runtime()
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        active = list(registry(root))
        if manage:
            for row in active:
                if args.list:
                    mode = "pls" if "listing" in row else "snapshot" if row["snapshot"] else "live"
                    print(row["unit"], mode, row["expires"], repr(row["file"]))
                elif args.stop_all or args.stop in (row["unit"], row["file"]) or (
                        str(Path(args.stop).expanduser().resolve()) == row["file"]):
                    stop(row["unit"])
                    print("Stopped", row["unit"])
            return
        files = entries(args.file, args.asset)
        if "rendered.html" in files or (args.asset and args.file.suffix.lower() not in (".html", ".htm", ".md", ".markdown")):
            parser.error("Use named assets only for HTML and Markdown. rendered.html is reserved.")
        row = start(root, files, args, active)
    url = row["url"] + (f"#page={args.page}" if args.page else "")
    if args.download:
        print(row["download_url"])
    elif args.json:
        print(json.dumps({**row, "url": url}, ensure_ascii=False))
    elif not args.link and (os.getenv("REX_BLOCK") or os.getenv("TERM_PROGRAM") == "rex") and shutil.which("rex"):
        if subprocess.run(["rex", "open", url]).returncode:
            print(url)
            return 1
    else:
        print(url)


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:2] == ["--serve"]:
        serve(Path(sys.argv[2]))
    else:
        try:
            sys.exit(cli())
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
            sys.exit(f"preview: {exc}")
