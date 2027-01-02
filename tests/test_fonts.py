"""Read-only font inventory, with local fixtures for GitHub and Windows."""
import hashlib
import json
import shutil
import unittest

if __package__:
    from .installer_fixture import InstallerFixture
else:
    from installer_fixture import InstallerFixture


@unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
class FontTests(InstallerFixture):
    def setUp(self):
        super().setUp()
        self.env.update(DISPLAY="", WAYLAND_DISPLAY="")
        self.manifest = self.repo / "install/packages/maple-mono.json"
        self.spec = json.loads(self.manifest.read_text())
        self.spec["version"] = "8.9"
        self.faces = {name: b"\0\xff" + name.encode() for name in self.spec["files"]}
        self.spec["files"] = {name: hashlib.sha256(data).hexdigest() for name, data in self.faces.items()}
        self.manifest.write_text(json.dumps(self.spec))

    def status(self, platform="linux"):
        return self.cm("execute-template", '{{ template "fonts" . }}', platform=platform).stdout

    def install_faces(self, directory):
        directory.mkdir(parents=True)
        for name, data in self.faces.items():
            (directory / name).write_bytes(data)

    def test_linux_headless_and_desktop(self):
        directory = self.user_dir / ".local/share/fonts"
        self.assertIn("skipped (headless Linux)", self.status())
        self.assertRegex(self.inventory(platform="linux"), r"maple-mono +skipped +- +headless")
        self.env["WAYLAND_DISPLAY"] = "wayland-1"
        self.assertIn("missing", self.status())
        self.assertFalse(directory.exists())
        self.env["WAYLAND_DISPLAY"] = ""
        self.install_faces(directory)
        self.assertIn("8.9 · verified", self.status())
        self.assertRegex(self.inventory(platform="linux"), r"maple-mono +enabled +8.9 +verified")
        face = directory / next(iter(self.faces))
        face.write_bytes(b"modified")
        self.assertIn("checksum mismatch: " + face.name, self.status())
        self.assertNotIn("8.9 · verified", self.status())
        face.unlink()
        self.assertIn("missing " + face.name, self.status())
        face.symlink_to(self.manifest)
        report = self.status()
        self.assertIn("not a regular file", report)
        self.assertNotIn("--update", report)

    def test_mac_legacy_faces(self):
        directory = self.user_dir / "Library/Fonts"
        self.install_faces(directory)
        (directory / "MapleMono-NF-CN-Custom.ttf").touch()
        self.assertIn("8.9 · verified", self.status("darwin"))
        legacy = directory / "MapleMono-NF-CN-Regular.ttf"
        legacy.touch()
        self.assertIn("Legacy    " + legacy.name, self.status("darwin"))
        self.assertTrue(legacy.exists())

    def test_windows_user_registration(self):
        local = self.user_dir / "redirected local"
        self.env["LOCALAPPDATA"] = str(local)
        self.install_faces(local / "Microsoft/Windows/Fonts")
        pwsh = self.bin / "pwsh"
        pwsh.write_text('#!/bin/sh\nprintf "%s\\r\\n" "$REGISTERED"\n')
        pwsh.chmod(0o755)
        first, second = self.faces
        self.env["REGISTERED"] = first
        self.assertIn("unregistered " + second, self.status("windows"))
        self.env["REGISTERED"] += "\r\n" + second
        self.assertIn("8.9 · verified", self.status("windows"))

    def test_only_explicit_check_queries_github(self):
        log = self.root / "requests"
        self.env["REQUESTS"] = str(log)
        gh = self.bin / "gh"
        gh.write_text('#!/bin/sh\necho "$*" >> "$REQUESTS"\necho "$TAG"\nexit "${CODE:-0}"\n')
        gh.chmod(0o755)
        self.status()
        self.inventory(platform="linux")
        self.assertFalse(log.exists())
        query = '{{ template "fonts" (set . "fontsMode" "check") }}'
        for tag, expected in [("v8.10", "newer than pin"), ("v8.9.0", "matches pin"), ("v8.8", "older than pin")]:
            self.env["TAG"] = tag
            result = self.cm("execute-template", query)
            self.assertIn(tag + " · " + expected, result.stdout)
        self.assertEqual(log.read_text().splitlines(), [
            "release view --repo github.com/subframe7536/maple-font --json tagName --jq .tagName"
        ] * 3)
        self.env["TAG"] = "unexpected"
        self.assertNotEqual(self.cm("execute-template", query, check=False).returncode, 0)
        self.env.update(TAG="v8.10", CODE="1")
        self.assertNotEqual(self.cm("execute-template", query, check=False).returncode, 0)
        self.assertEqual(json.loads(self.manifest.read_text()), self.spec)
