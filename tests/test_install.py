"""Installer regression tests. All writes stay inside temporary directories."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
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
        self.env = dict(os.environ, HOME=str(self.user_dir),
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

    @unittest.skipUnless(shutil.which("chezmoi") and shutil.which("delta"), "requires chezmoi and delta")
    def test_delta_uses_bat_theme_and_preserves_patch_lines(self):
        (self.bin / "delta").symlink_to(shutil.which("delta"))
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
        self.assertIn(f'--theme="{theme}"', (self.user_dir / ".config/bat/config").read_text())
        config = (self.user_dir / ".config/lazygit/config.yml").read_text()
        self.assertIn("delta --paging=never", config)
        patch = "--- a/test.py\n+++ b/test.py\n@@ -1 +1 @@\n-print(1)\n+print(2)\n"
        colored = subprocess.check_output(setting("interactive.diffFilter").split(),
                                          input=patch, env=env, cwd=self.user_dir, text=True)
        self.assertIn("\x1b[", colored)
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
        result = self.run_install(code='OS=macos; DRY_RUN=true; install_packages')
        self.assertIn("--cask ghostty", result.stdout)
        self.assertIn("--cask zed", result.stdout)

    def test_unknown_option_fails_before_writes(self):
        result = self.run_install("--dryrun", success=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
