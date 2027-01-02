"""Shared temporary home and isolated command fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class InstallerFixture(unittest.TestCase):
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
                        PATH=f"{self.bin}:/usr/bin:/bin", SHELL="/bin/bash",
                        XDG_CONFIG_HOME=str(self.user_dir / ".config"),
                        XDG_CACHE_HOME=str(self.root / "cache"), GIT_CONFIG_NOSYSTEM="1")
        for name in ("BASH_ENV", "ENV", "GHQ_ROOT", "GIT_CONFIG_GLOBAL"):
            self.env.pop(name, None)

    def cm(self, *args, disabled=(), platform=sys.platform, check=True):
        data = {"chezmoi": {"os": platform}, "disabledTools": list(disabled)}
        return subprocess.run(
            ["chezmoi", "--source", str(self.repo), "--no-tty", "--no-pager",
             "--override-data", json.dumps(data), *args],
            cwd=self.user_dir, env=self.env, input="", text=True, capture_output=True,
            check=check, timeout=20)

    def inventory(self, mode="check", **kwargs):
        return self.cm("execute-template", '{{ template "tools" (set . "toolsMode" "' +
                       mode + '") }}', **kwargs).stdout

    def run_install(self, *args, code=None, success=True):
        command = ["/bin/bash", str(self.script), *args]
        if code is not None:
            command = ["/bin/bash", "-c", 'source "$1"; ' + code,
                       "test", str(self.script), *args]
        result = subprocess.run(command, env=self.env, text=True, capture_output=True,
                                stdin=subprocess.DEVNULL, start_new_session=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("unexpected-command", result.stderr)
        return result
