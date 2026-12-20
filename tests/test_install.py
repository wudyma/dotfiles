"""Installer regression tests. All writes stay inside temporary directories."""
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest

REPO = Path(__file__).resolve().parents[1]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="dotfiles test ")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.user_dir = self.root / "user"
        self.user_dir.mkdir()
        self.repo = self.root / "repo with spaces"
        shutil.copytree(REPO / "install", self.repo / "install")
        shutil.copytree(REPO / "home", self.repo / "home")
        shutil.copyfile(REPO / ".chezmoiroot", self.repo / ".chezmoiroot")
        self.script = self.repo / "install/install.sh"
        # Exclude user startup files and tools; fail loudly on unexpected effects.
        self.bin = self.root / "bin"
        self.bin.mkdir()
        if shutil.which("chezmoi"):
            (self.bin / "chezmoi").symlink_to(shutil.which("chezmoi"))
        for command in ("curl", "git", "sudo", "chsh", "npm", "fish"):
            stub = self.bin / command
            stub.write_text('#!/bin/sh\necho unexpected-command >&2\nexit 97\n')
            stub.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.user_dir), DOTFILES_SKIP_PDFJS="1",
                        PATH=f"{self.bin}:/usr/bin:/bin", SHELL="/bin/bash")
        self.env.pop("BASH_ENV", None)
        self.env.pop("ENV", None)

    def run_install(self, *args, code=None, success=True):
        command = ["/bin/bash", str(self.script), *args]
        if code is not None:
            command = ["/bin/bash", "-c", 'source "$1"; ' + code,
                       "test", str(self.script), *args]
        result = subprocess.run(command, env=self.env, text=True, capture_output=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("unexpected-command", result.stderr)
        return result

    def test_full_dry_run_does_not_write_or_download(self):
        self.run_install("--dry-run")
        self.assertEqual(list(self.user_dir.iterdir()), [])

    def test_links_dry_run_does_not_write(self):
        self.run_install("--links-only", "-n")
        self.assertEqual(list(self.user_dir.iterdir()), [])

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
                bundle.addfile(entry, io.BytesIO(b"test"))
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
            self.assertEqual((viewer / name).read_bytes(), b"test")
        self.assertFalse((viewer / "ignored.js").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_tool_inventory(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "zed"]\n')
        output = subprocess.check_output(
            ["chezmoi", "--source", str(self.repo), "execute-template", '{{ template "tools" . }}'],
            env=self.env, text=True, cwd=self.root)
        rows = [line.split(maxsplit=2) for line in output.splitlines()[1:]]
        tools = tomllib.loads((self.repo / "home/.chezmoidata.toml").read_text())["toolPaths"]
        self.assertEqual([name for name, _, _ in rows], sorted(tools))
        self.assertIn(["fish", "enabled", ".config/fish"], rows)
        self.assertIn(["zed", "disabled", ".config/zed"], rows)
        self.assertIn(["windows-terminal", "skipped", "not applicable on this platform"], rows)
        self.assertFalse((self.user_dir / ".config/fish").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_machine_local_tool_selection(self):
        config_dir = self.user_dir / ".config"
        self.env["XDG_CONFIG_HOME"] = str(config_dir)
        config = config_dir / "chezmoi/chezmoi.toml"
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "zed", "starship"]\n')
        preview = self.run_install("--dry-run")
        self.assertNotIn("--formula zsh", preview.stdout)
        self.assertNotIn("ohmyzsh.git", preview.stdout)
        self.assertIn("--formula fish", preview.stdout)
        self.run_install("--links-only")
        self.assertTrue((config_dir / "fish/config.fish").is_file())
        self.assertFalse(list(self.user_dir.glob(".z*")))
        for name in ("zed", "starship", "starship.toml"):
            self.assertFalse((config_dir / name).exists())
        config.write_text('[data]\ndisabledTools = ["fish"]\n')
        self.run_install("--links-only")
        self.assertTrue((self.user_dir / ".zshrc").is_file())
        self.assertTrue((config_dir / "starship.toml").is_file())
        self.assertFalse((config_dir / "fish").exists())
        config.write_text('[data]\ndisabledTools = ["typo"]\n')
        result = self.run_install("--links-only", success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unknown disabledTools entry", result.stderr)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_withdraw_disabled_tools_and_restore(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = []\n')
        self.run_install("--links-only")

        paths = [".zprofile", ".zshrc", ".zshrc.linux", ".zshrc.macos",
                 ".config/zed/settings.json", ".config/starship.toml",
                 ".config/starship/starship.seth.toml", ".config/fish/config.fish"]
        originals = {p: (self.user_dir / p).read_bytes() for p in paths}
        keep = [".zshrc.local", ".zsh_history", ".config/fish/config-linux.fish",
                ".config/fish/config-local.fish", ".config/fish/fish_variables"]
        for name in keep[1:]:
            (self.user_dir / name).write_text("personal edits\n")
        personal = {p: (self.user_dir / p).read_bytes() for p in keep}
        # A replaced file and a redirected directory must not be followed.
        bat = self.user_dir / ".config/bat/config"
        bat.rename(self.root / "bat-config")
        bat.symlink_to(self.root / "bat-config")
        eza = self.user_dir / ".config/eza"
        eza.rename(self.root / "eza")
        eza.symlink_to(self.root / "eza", target_is_directory=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "zed", "starship", "fish", "bat", "eza"]\n')

        def chezmoi(*args, answers=""):
            result = subprocess.run(["chezmoi", "--source", str(self.repo), "--no-pager", "--no-tty", *args],
                                    env=self.env, capture_output=True, text=True, input=answers)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result

        self.assertIn(".config/zed/settings.json", chezmoi("diff", "-i", "scripts").stdout)
        chezmoi("apply", "--dry-run")
        chezmoi("apply", str(self.user_dir / ".gitconfig"))
        self.assertTrue(all((self.user_dir / p).exists() for p in originals))
        backups = self.user_dir / ".local/state/dotfiles"
        self.assertFalse(backups.exists())
        chezmoi("apply")
        chezmoi("apply")
        backup, = backups.glob("disabled-*")
        for path, content in originals.items():
            self.assertFalse((self.user_dir / path).exists(), path)
            self.assertEqual((backup / path).read_bytes(), content)
        self.assertFalse((self.user_dir / ".config/zed").exists())
        self.assertFalse((self.user_dir / ".config/starship").exists())
        for path, content in personal.items():
            self.assertEqual((self.user_dir / path).read_bytes(), content)
        self.assertTrue(bat.is_symlink() and bat.is_file())
        self.assertTrue(eza.is_symlink() and (eza / "theme.yml").is_file())
        self.assertNotIn("withdraw", chezmoi("status").stdout)
        config.write_text('[data]\ndisabledTools = ["fish", "bat", "eza"]\n')
        # chezmoi asks before recreating previously deployed paths now missing.
        chezmoi("apply", answers="overwrite\n" * 12)
        for path, content in originals.items():
            if not path.startswith(".config/fish/"):
                self.assertEqual((self.user_dir / path).read_bytes(), content)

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
        self.run_install("--plugins-only", "--dry-run")
        self.assertEqual(list(self.user_dir.iterdir()), [])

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

    def test_linux_skips_macos_casks(self):
        result = self.run_install(code='OS=linux; DRY_RUN=true; install_packages')
        self.assertNotIn("--cask", result.stdout)
        self.assertIn("--formula pandoc", result.stdout)
        result = self.run_install(code='OS=macos; DRY_RUN=true; install_packages')
        self.assertIn("--cask zed", result.stdout)
        self.assertNotIn("--formula pandoc", result.stdout)

    def test_unknown_option_fails_before_writes(self):
        result = self.run_install("--dryrun", success=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
