"""Exercise the live viewer without network access or systemd."""
import importlib.util
import io
import json
from http.client import parse_headers
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import quote

SCRIPTS = Path(__file__).resolve().parents[1] / "home/dot_agents/skills/remote-preview/scripts"
spec = importlib.util.spec_from_file_location("remote_live", SCRIPTS / "live.py")
live = importlib.util.module_from_spec(spec)
original = sys.path[:]
try:
    spec.loader.exec_module(live)
    listing_spec = importlib.util.spec_from_file_location("remote_pls", SCRIPTS / "pls.py")
    pls = importlib.util.module_from_spec(listing_spec)
    listing_spec.loader.exec_module(pls)
finally:
    sys.path[:] = original


class ViewerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.pdf = self.root / "试验 1.pdf"
        self.pdf.write_bytes(b"%PDF-1.7\nfirst\n%%EOF")

    def doc(self, file, *assets):
        return live.Document({"snapshot": False, "files": live.entries(file, assets)})

    def request(self, doc, route, method="GET", headers="", listing=None):
        # Exercise the actual HTTP parser, routing and headers without a socket.
        raw = f"{method} /secret/{route} HTTP/1.0\r\n{headers}\r\n".encode()
        output = io.BytesIO()
        sock = SimpleNamespace(makefile=lambda *_: io.BytesIO(raw), sendall=output.write)
        server = SimpleNamespace(doc=doc, listing=listing, prefix="/secret/")
        live.Handler(sock, ("127.0.0.1", 12345), server)
        output.seek(0)
        status = int(output.readline().split()[1])
        return status, parse_headers(output), output.read()

    def test_download_original_name_bytes_and_ranges(self):
        doc = self.doc(self.pdf)
        status, headers, body = self.request(doc, doc.info()["download"])
        self.assertEqual((status, body), (200, self.pdf.read_bytes()))
        self.assertEqual(headers["Content-Type"], "application/octet-stream")
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertTrue(headers["Content-Disposition"].startswith("attachment;"))
        self.assertIn("filename*=UTF-8''" + quote(self.pdf.name), headers["Content-Disposition"])
        _, inline, _ = self.request(doc, doc.info()["version"] + "/" + doc.main)
        self.assertNotIn("Content-Disposition", inline)
        status, head, empty = self.request(doc, "download", "HEAD")
        self.assertEqual((status, int(head["Content-Length"]), empty), (200, len(body), b""))
        status, partial, chunk = self.request(doc, "download", headers="Range: bytes=1-3\r\n")
        self.assertEqual((status, chunk), (206, body[1:4]))
        self.assertEqual(partial["Content-Range"], f"bytes 1-3/{len(body)}")
        self.assertEqual(self.request(doc, "download", headers="Range: bytes=999-\r\n")[0], 416)
        header = live.attachment('file"\r\nX-Test: 1\\name.txt')
        self.assertNotRegex(header, r'[\r\n\\]')
        self.assertEqual(header.count('"'), 2)

    def test_download_live_and_frozen_revisions(self):
        doc = self.doc(self.pdf)
        snapshot = live.Document({"snapshot": True, "files": live.entries(self.pdf, [])})
        original = self.pdf.read_bytes()
        pinned = doc.info()["download"]
        self.pdf.write_bytes(b"%PDF-incomplete")
        with self.assertRaises(ValueError):
            doc.refresh(doc.stat())
        self.assertEqual(self.request(doc, pinned)[2], original)
        self.pdf.write_bytes(b"%PDF-1.7\nsecond\n%%EOF")
        doc.refresh(doc.stat())
        self.assertEqual(self.request(doc, pinned)[0], 404)
        self.assertEqual(self.request(doc, "download")[2], self.pdf.read_bytes())
        self.assertEqual(self.request(snapshot, "download")[2], original)

    def test_download_listing_is_scoped_to_one_entry(self):
        listing = live.Listing({"file": str(self.root), "listing": {self.pdf.name: "one"}})
        with patch.object(live.threading, "Thread"):
            for route in ("download", "unknown/download", "one/download/../other", "one/download/a.css"):
                self.assertEqual(self.request(None, route, listing=listing)[0], 404)
            self.assertFalse(listing.opened)
            status, _, body = self.request(None, "one/download", listing=listing)
            self.assertEqual((status, body), (200, self.pdf.read_bytes()))
            self.assertEqual(self.request(None, "one/" + listing.get("one").info()["download"],
                                          listing=listing)[2], body)

    def test_download_cli_and_json_reuse_the_viewer(self):
        url = "http://localhost:9999/secret/"
        row = dict(url=url, download_url=url + "download", snapshot=False, minutes=120,
                   files={"preview.txt": str(self.root / "example.txt")})
        file = self.root / "example.txt"
        file.write_text("text")
        for flag in ("--download", "--json"):
            with patch.object(live, "runtime", return_value=self.root), \
                    patch.object(live, "registry", return_value=[row]), \
                    patch.object(sys, "argv", ["preview", flag, str(file)]), \
                    patch.object(sys, "stdout", new_callable=io.StringIO) as out:
                live.cli()
                if flag == "--download":
                    self.assertEqual(out.getvalue().strip(), row["download_url"])
                else:
                    self.assertEqual(json.loads(out.getvalue()), row)

    def test_live_reuse_requires_the_same_lifetime(self):
        file = self.root / "notes.txt"
        file.write_text("text")
        files = live.entries(file, [])
        args = SimpleNamespace(snapshot=False, minutes=5)

        def launch(root, row, minutes):
            self.assertEqual(row["minutes"], minutes)
            return dict(row, download_url="download", expires="original")

        with patch.object(live, "launch", side_effect=launch) as start:
            short = live.start(self.root, files, args, [])
            self.assertIs(live.start(self.root, files, args, [short]), short)
            args.minutes = 120
            long = live.start(self.root, files, args, [short])
            self.assertEqual(long["minutes"], 120)
            args.minutes = 5
            self.assertIs(live.start(self.root, files, args, [long, short]), short)
            legacy = dict(short)
            del legacy["minutes"]
            self.assertIsNot(live.start(self.root, files, args, [legacy]), legacy)
            args.snapshot = True
            self.assertTrue(live.start(self.root, files, args, [short])["snapshot"])
            self.assertEqual(start.call_count, 4)

    def test_partial_and_replace(self):
        doc = self.doc(self.pdf)
        before = doc.current
        self.pdf.write_bytes(b"%PDF-1.7\n")
        with self.assertRaises(ValueError):
            doc.refresh(doc.stat())
        self.assertIs(doc.current, before)
        new = self.root / "new.pdf"
        new.write_bytes(b"%PDF-1.7\nother\n%%EOF")
        new.replace(self.pdf)
        doc.refresh(doc.stat())
        self.assertNotEqual(before[0], doc.current[0])
        self.assertEqual(doc.current[1][doc.main], new_bytes := self.pdf.read_bytes())
        self.assertNotEqual(before[1][doc.main], new_bytes)

    def test_symlink_swap(self):
        doc = self.doc(self.pdf)
        off = self.root / "other.pdf"
        self.pdf.rename(off)
        self.pdf.symlink_to(off)
        with self.assertRaises(ValueError):
            doc.stat()
        with self.assertRaises(OSError):
            live.safe_read(self.pdf, doc.stamp[0])

    def test_only_explicit_assets(self):
        html = self.root / "index.html"
        html.write_text("<p>hello</p>")
        folder = self.root / "assets"
        folder.mkdir()
        (folder / "a.css").write_text("p{}")
        doc = self.doc(html, "assets/a.css")
        self.assertEqual(self.request(doc, "download")[2], html.read_bytes())
        self.assertEqual(self.request(doc, "download/assets/a.css")[0], 404)
        self.assertEqual(set(doc.current[1]), {"preview.html", "assets/a.css"})
        with self.assertRaises(ValueError):
            self.doc(html, "../outside.css")
        folder.rename(self.root / "moved")
        folder.symlink_to(self.root / "moved")
        with self.assertRaises(OSError):
            doc.refresh(doc.stat())

    def test_resource_paths(self):
        self.assertIsNone(live.static_file("pdfjs/../../live.py"))
        self.assertIsNone(live.static_file("viewer.js/../live.py"))
        self.assertIsNone(live.static_file("live.py"))
        self.assertTrue(live.static_file("viewer.js").is_file())
        self.assertEqual(live.byte_span("bytes=3-4", 6), (3, 5))

    def test_clickable_listing(self):
        (self.root / "folder").mkdir()
        (self.root / ".private.pdf").touch()
        (self.root / "folder" / "nested.pdf").touch()
        (self.root / "symlink.pdf").symlink_to(self.pdf)
        (self.root / "other.bin").touch()
        (self.root / "bad\n\033]8;;x\a.pdf").touch()
        items = pls.scan(self.root)
        self.assertEqual(items[0], (True, "folder/", False))
        self.assertEqual([name for _, name, link in items if link], [self.pdf.name])
        self.assertTrue(all(name.isprintable() for _, name, _ in items))
        self.assertFalse(any(name.startswith(".") for _, name, _ in items))
        url = "http://localhost:1234/test/"
        self.assertEqual(pls.line(self.pdf.name, url, True), self.pdf.name + "  " + url)
        self.assertEqual(pls.line(self.pdf.name, url),
                         f"\033]8;;{url}\033\\\033[4m{self.pdf.name}\033[24m\033]8;;\033\\")

    def test_listing_is_lazy_and_evicts_unused_files(self):
        config = {"file": str(self.root), "listing": {self.pdf.name: "pdf", "missing.md": "md"}}
        listing = live.Listing(config)
        self.assertFalse(listing.opened)
        with patch.object(live.threading, "Thread") as thread:
            doc = listing.get("pdf")
            self.assertIs(doc, listing.get("pdf"))
            thread.return_value.start.assert_called_once()
            self.assertEqual(doc.paths, {"preview.pdf": self.pdf})
            with self.assertRaises(KeyError):
                listing.get("unknown")
            with patch.object(live.time, "monotonic", return_value=float("inf")):
                self.assertFalse(listing.keep("pdf"))
            self.assertFalse(listing.opened)

    def test_listing_parent_cannot_be_redirected(self):
        folder = self.root / "folder"
        folder.mkdir()
        listing = live.Listing({"file": str(folder), "listing": {self.pdf.name: "pdf"}})
        folder.rmdir()
        folder.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OSError):
            listing.get("pdf")

    @unittest.skipUnless(shutil.which("pandoc"), "requires pandoc")
    def test_math_and_html(self):
        md = self.root / "notes.markdown"
        md.write_text("$$a^2+b^2$$\n\n<script>test()</script>")
        doc = self.doc(md)
        self.assertEqual(self.request(doc, "download")[2], md.read_bytes())
        html = doc.current[1]["rendered.html"]
        self.assertIn(b"<math", html)
        self.assertNotIn(b"<script>", html)
