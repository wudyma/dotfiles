"""Installer and package regression tests."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
import unittest
import zipfile

if __package__:
    from .installer_fixture import InstallerFixture
else:
    from installer_fixture import InstallerFixture


class InstallerTests(InstallerFixture):
    def test_full_dry_run_does_not_write_or_download(self):
        self.run_install("--dry-run")
        self.assertEqual(list(self.user_dir.iterdir()), [])

    def test_font_modes(self):
        self.env.update(DISPLAY="", WAYLAND_DISPLAY="")
        self.assertIn("headless", self.run_install(code="OS=linux; install_nerd_font").stdout)
        self.assertIn("Maple Mono", self.run_install("--dry-run", "--fonts-only").stdout)
        self.run_install(code="OS=macos; NO_FONTS=true; install_nerd_font")
        for mode in ("--links-only", "--plugins-only", "--no-fonts"):
            self.assertEqual(self.run_install("--fonts-only", mode, success=False).returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])

    @unittest.skipUnless(shutil.which("jq") and shutil.which("unzip"), "requires jq and unzip")
    def test_font_upgrade_verification_and_rollback(self):
        manifest = self.repo / "install/packages/maple-mono.json"
        spec = json.loads(manifest.read_text())
        archive = self.root / spec["archive"]
        with zipfile.ZipFile(archive, "w") as package:
            for name in spec["files"]:
                package.writestr(name, name.encode())
                spec["files"][name] = hashlib.sha256(name.encode()).hexdigest()
        spec["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.env.update(ARCHIVE=str(archive), XDG_STATE_HOME=str(self.root / "state"))
        (self.bin / "curl").write_text('#!/bin/sh\n/bin/cp "$ARCHIVE" "$4"\n')
        fonts = self.user_dir / "Library/Fonts"
        fonts.mkdir(parents=True)
        legacy = fonts / "MapleMono-NF-CN-Regular.ttf"
        other = fonts / "MapleMono-NF-CN-Custom.ttf"
        legacy.write_text("old")
        other.write_text("custom")
        code = "OS=macos; install_nerd_font"
        failed = self.run_install(code=code, success=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("checksum mismatch", failed.stdout)
        self.assertEqual(legacy.read_text(), "old")
        manifest.write_text(json.dumps(spec))
        # Fail the second copy after moving the previous static face.
        failed = self.run_install(code='cp() { [[ $1 != *Italic* ]] && /bin/cp "$@"; }; ' + code, success=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(legacy.read_text(), "old")
        self.assertEqual(set(fonts.iterdir()), {legacy, other})
        self.run_install(code=code)
        self.assertFalse(legacy.exists())
        self.assertEqual(other.read_text(), "custom")
        saved, = (self.root / "state/dotfiles/fonts").glob("*/" + legacy.name)
        self.assertEqual(saved.read_text(), "old")
        for name in spec["files"]:
            self.assertEqual((fonts / name).read_text(), name)
        italic = "MapleMono-NF-CN-Italic[wght].ttf"
        (fonts / italic).write_text("corrupt")
        self.run_install(code=code)
        self.assertEqual((fonts / italic).read_text(), italic)
        (self.bin / "curl").write_text("#!/bin/sh\nexit 98\n")
        self.assertIn("Already verified", self.run_install(code=code).stdout)

    def test_links_dry_run_does_not_write(self):
        self.run_install("--links-only", "-n")
        self.assertEqual(list(self.user_dir.iterdir()), [])

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_links_initializes_chezmoi_once_for_normal_cm_commands(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        (self.bin / "delta").symlink_to("/bin/false")
        self.run_install("--links-only")
        settings = tomllib.loads(config.read_text())
        self.assertEqual(settings["sourceDir"], str(self.repo))
        self.assertEqual(settings["edit"]["command"], "nvim")
        self.assertEqual(settings["diff"], {"pager": "delta", "pagerArgs": ["--line-numbers"]})
        tools = subprocess.check_output(["chezmoi", "execute-template", '{{ template "tools" . }}'],
                                        env=self.env, cwd=self.user_dir, text=True)
        self.assertRegex(tools, r"(?m)^fish +enabled ")
        local = 'sourceDir = "~/other checkout"\n[edit]\ncommand = "vim"\n'
        config.write_text(local)
        result = self.run_install("--links-only")
        self.assertIn("sourceDir", result.stdout)
        self.assertEqual(config.read_text(), local)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_links_keeps_preexisting_conflicts(self):
        local = self.user_dir / ".config/fish/config.fish"
        local.parent.mkdir(parents=True)
        local.write_text("local customizations\n")
        result = self.run_install("--links-only", success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("config.fish", result.stdout + result.stderr)
        self.assertEqual(local.read_text(), "local customizations\n")
        self.assertFalse((self.user_dir / ".local/state/chezmoi/dotfiles-sha256.json").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "chezmoi is not installed")
    def test_apply_is_idempotent_and_keeps_local_settings(self):
        local = self.user_dir / ".zshrc.local"
        local.write_text("personal settings\n")
        for _ in range(2):
            self.run_install("--links-only")
        self.assertEqual(local.read_text(), "personal settings\n")
        for name in ("bat/config", "nvim/init.lua", "fish/config.fish"):
            target = self.user_dir / ".config" / name
            self.assertFalse(target.parent.is_symlink())
            self.assertEqual(target.read_bytes(), (self.repo / "home/dot_config" / name).read_bytes())
        self.assertFalse((self.user_dir / "AppData").exists())
        self.assertTrue((self.user_dir / "repos").is_dir())
        self.assertTrue(os.access(self.user_dir / ".config/ghq/pick", os.X_OK))
        self.assertFalse((self.user_dir / ".config/ghq/pick.ps1").exists())
        self.assertEqual((self.user_dir / ".ssh/sockets").stat().st_mode & 0o777, 0o700)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("chezmoi"), "Linux and chezmoi only")
    def test_standalone_preview_and_checked_assets(self):
        # Exercise the real template and checksum handling without network or npm.
        dest = self.user_dir
        self.env.update(XDG_CONFIG_HOME=str(dest / ".config"), XDG_CACHE_HOME=str(dest / ".cache"))
        self.run_install("--links-only")
        skill = dest / ".agents/skills/remote-preview"
        viewer = dest / ".local/share/remote-preview/pdfjs"
        self.assertTrue((skill / "SKILL.md").is_file())
        self.assertFalse(skill.is_symlink())
        self.assertFalse(viewer.exists())
        for cmd in ("preview", "pls", "ropen"):
            self.assertTrue(os.access(dest / ".local/bin" / cmd, os.X_OK))
        for name in ("live.py", "preview.py", "pls.py", "viewer.html", "viewer.css", "viewer.js"):
            self.assertTrue((skill / "scripts" / name).is_file())
        archive = self.root / "mock.tgz"
        with tarfile.open(archive, "w:gz") as bundle:
            for name in ("legacy/build/pdf.mjs", "legacy/build/pdf.worker.mjs", "cmaps/a.bcmap",
                         "LICENSE", "ignored.js"):
                entry = tarfile.TarInfo("package/" + name)
                entry.size = 4
                bundle.addfile(entry, io.BytesIO(b"\xff\x00ab" if name.endswith(".bcmap") else b"test"))
        source = self.repo / "home/.chezmoiexternal.toml"
        manifest = re.sub(r'https://registry[^"]+', archive.as_uri(), source.read_text())
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.env.pop("DOTFILES_SKIP_PDFJS")
        args = ["chezmoi", "--source", str(self.repo), "--no-tty", "apply",
                "--parent-dirs", str(viewer)]
        for checksum in ("0" * 64, digest):
            source.write_text(re.sub(r'[a-f0-9]{64}', checksum, manifest))
            result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
            if checksum != digest:
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((viewer / "legacy/build/pdf.mjs").exists())
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("legacy/build/pdf.mjs", "legacy/build/pdf.worker.mjs", "cmaps/a.bcmap", "LICENSE"):
            self.assertEqual((viewer / name).read_bytes(), b"\xff\x00ab" if name.endswith(".bcmap") else b"test")
        self.assertFalse((viewer / "ignored.js").exists())

        # Offline withdrawal also covers binary fonts and CMaps, preserving edits.
        config = dest / ".config/chezmoi/chezmoi.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text('[data]\ndisabledTools = ["remote-preview"]\n')
        (viewer / "LICENSE").write_text("edited")
        # Seed the external archive cache directly. file: URLs skip the cache.
        url = "https://offline.invalid/pdfjs.tgz"
        source.write_text(source.read_text().replace(archive.as_uri(), url))
        cached = dest / ".cache/chezmoi/external" / hashlib.sha256(url.encode()).hexdigest()
        cached.parent.mkdir(parents=True, exist_ok=True)
        archive.rename(cached)
        result = subprocess.run(args[:5], cwd=self.root, env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((viewer / "cmaps/a.bcmap").exists(), result.stdout + result.stderr)
        self.assertEqual((viewer / "LICENSE").read_text(), "edited")
        self.assertFalse(skill.exists())
        self.assertTrue((dest / ".local/bin/ropen").is_file())
        backup, = (dest / ".local/state/dotfiles").glob("disabled-*")
        self.assertEqual((backup / ".local/share/remote-preview/pdfjs/cmaps/a.bcmap").read_bytes(), b"\xff\x00ab")

    @unittest.skipUnless(all(shutil.which(c) for c in ("chezmoi", "delta", "bat")), "requires chezmoi, delta and bat")
    def test_delta_uses_bat_theme_and_preserves_patch_lines(self):
        for command in ("delta", "bat"):
            (self.bin / command).symlink_to(shutil.which(command))
        self.env["XDG_CACHE_HOME"] = str(self.user_dir / ".cache")
        self.env["XDG_CONFIG_HOME"] = str(self.user_dir / ".config")
        self.run_install("--links-only")
        env = dict(self.env, GIT_CONFIG_NOSYSTEM="1", COLORTERM="truecolor")
        env.pop("GIT_CONFIG_GLOBAL", None)
        env.pop("DELTA_FEATURES", None)

        def setting(key):
            return subprocess.check_output(
                [shutil.which("git"), "config", "--global", "--includes", "--get", key],
                env=env, cwd=self.user_dir, text=True).strip()

        self.assertEqual(setting("core.pager"), "delta")
        theme = setting("delta.syntax-theme")
        self.assertEqual(theme, "Pulse")
        themes = subprocess.check_output(["delta", "--list-syntax-themes"], env=env, text=True)
        self.assertIn(theme, themes)
        self.assertIn(f'--theme="{theme}"', (self.user_dir / ".config/bat/config").read_text())
        config = (self.user_dir / ".config/lazygit/config.yml").read_text()
        self.assertIn("delta --paging=never", config)
        patch = "--- a/test.py\n+++ b/test.py\n@@ -1 +1 @@\n-print(1)\n+print(2)\n"
        colored = subprocess.check_output(setting("interactive.diffFilter").split(),
                                          input=patch, env=env, cwd=self.user_dir, text=True)
        self.assertIn("\x1b[", colored)
        self.assertIn("48;2;17;37;31", colored)
        self.assertIn("48;2;40;27;36", colored)
        self.assertIn("48;2;32;83;67", colored)
        self.assertIn("48;2;98;48;63", colored)
        self.assertEqual(re.sub(r"\x1b\[[0-9;]*[mK]", "", colored), patch)

    def test_plugins_dry_run_does_not_write_or_download(self):
        self.env.pop("ZSH", None)
        self.env["XDG_DATA_HOME"] = str(self.user_dir / "data")
        result = self.run_install("--plugins-only", "--dry-run")
        self.assertIn(str(self.user_dir / "data/oh-my-zsh"), result.stdout)
        self.assertEqual(list(self.user_dir.iterdir()), [])
        (self.user_dir / ".oh-my-zsh").mkdir()
        result = self.run_install("--plugins-only", "--dry-run")
        self.assertIn(str(self.user_dir / ".oh-my-zsh"), result.stdout)

    def test_incompatible_modes_fail(self):
        result = self.run_install("--links-only", "--plugins-only", success=False)
        self.assertEqual(result.returncode, 2)

    def test_package_failures_are_reported(self):
        brew = self.bin / "brew"
        brew.write_text("#!/bin/sh\nexit 1\n")
        brew.chmod(0o755)
        result = self.run_install(code='OS=linux; install_packages; finish', success=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Setup completed with", result.stdout)
        self.assertIn("brew install --formula fish", result.stdout)

    def test_platform_packages(self):
        result = self.run_install(code='OS=linux; DRY_RUN=true; install_packages')
        self.assertNotIn("--cask", result.stdout)
        self.assertIn("--formula pandoc", result.stdout)
        result = self.run_install(code='OS=macos; DRY_RUN=true; install_packages')
        self.assertNotIn("--cask", result.stdout)
        self.assertNotIn("--formula peco", result.stdout)
        self.assertNotIn("--formula pandoc", result.stdout)

    def test_unknown_option_fails_before_writes(self):
        result = self.run_install("--dryrun", success=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
