"""Exercise the live viewer without network access or systemd."""
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        html = self.doc(md).current[1]["rendered.html"]
        self.assertIn(b"<math", html)
        self.assertNotIn(b"<script>", html)
