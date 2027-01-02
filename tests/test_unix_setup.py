"""Offline checks for Unix setup and interactive file previews."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == "posix", "Unix only")
class UnixSetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="unix setup ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.env = {"HOME": str(self.home), "PATH": str(self.bin)}
        # Never pick up a system Bun, package manager or configured ghq.
        for name in ("bash", "cp", "dirname", "head", "mkdir", "mktemp", "mv", "rm", "touch", "uname"):
            (self.bin / name).symlink_to(shutil.which(name))
        for name in ("curl", "git", "npm", "sudo", "brew"):
            self.stub(name, 'echo "unexpected command $0" >&2; exit 99')

    def stub(self, name, code):
        path = self.bin / name
        path.write_text("#!/bin/sh\nset -eu\n" + code + "\n")
        path.chmod(0o755)

    def run_setup(self, code, expected=0):
        result = subprocess.run(
            ["/bin/bash", "-c", 'source "$1"; ' + code, "test", str(REPO / "install/install.sh")],
            env=self.env, cwd=self.home, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertNotIn("unexpected command", result.stderr)
        return result.stdout

    def test_git_lfs_is_installed_on_both_platforms(self):
        for platform in ("macos", "linux"):
            output = self.run_setup(f"OS={platform}; DRY_RUN=true; install_packages")
            self.assertIn("brew install --formula git-lfs", output)

    def test_oh_my_zsh_retries_after_fetch_fails(self):
        self.stub("git", """
            case "$3" in
                init) ;;
                fetch) test -f "$HOME/online" ;;
                checkout) touch "$2/oh-my-zsh.sh" ;;
                *) exit 98 ;;
            esac
        """)
        omz = self.home / ".local/share/oh-my-zsh"
        self.run_setup("main --plugins-only", expected=1)
        self.assertFalse(omz.exists())
        (self.home / "online").touch()
        self.run_setup("main --plugins-only")
        self.assertTrue((omz / "oh-my-zsh.sh").is_file())
        self.assertTrue((omz / "custom/plugins/zsh-autosuggestions").is_dir())
        self.assertTrue((omz / "custom/plugins/zsh-syntax-highlighting").is_dir())

    def test_incomplete_oh_my_zsh_preserves_user_files(self):
        local = self.home / ".local/share/oh-my-zsh/custom/local.zsh"
        local.parent.mkdir(parents=True)
        local.write_text("# personal\n")
        output = self.run_setup("main --plugins-only", expected=1)
        self.assertIn("oh-my-zsh.sh", output)
        self.assertEqual(local.read_text(), "# personal\n")
        self.assertFalse((local.parent / "plugins").exists())

    def test_new_bun_is_used_immediately_and_on_retry(self):
        self.env["BUN_INSTALL"] = str(self.home / "custom bun")
        self.stub("uv", "exit 0")
        self.stub("bun-fixture", 'echo "$*" >> "$HOME/bun-args"')
        self.stub("curl", """
            test "$2" = https://bun.sh/install
            mkdir -p "$BUN_INSTALL/bin"
            cp "$HOME/bin/bun-fixture" "$BUN_INSTALL/bin/bun"
        """)
        self.run_setup("OS=linux; install_extra_tools; finish")
        self.stub("curl", "exit 98")
        self.run_setup("OS=macos; install_extra_tools; finish")
        self.assertEqual((self.home / "bun-args").read_text().splitlines(),
                         ["add -g @anthropic-ai/claude-code"] * 2)

    def test_missing_bun_binary_is_reported_without_using_npm(self):
        self.stub("uv", "exit 0")
        self.stub("curl", "exit 0")
        output = self.run_setup("OS=macos; install_extra_tools; finish", expected=1)
        self.assertIn("failed to install bun", output)
        self.assertIn("Skipping Claude Code", output)

    def test_ghq_respects_local_root_and_handles_missing_command(self):
        config = self.home / ".config/ghq/gitconfig"
        config.parent.mkdir(parents=True)
        config.touch()
        self.stub("ghq", 'test "$1" = root; echo "$HOME/my projects"')
        self.run_setup("initialize_ghq")
        self.assertFalse((self.home / "repos").exists())
        self.assertFalse((self.home / "my projects").exists())
        self.stub("ghq", "exit 1")
        self.assertIn("Could not resolve", self.run_setup("initialize_ghq"))
        self.assertFalse((self.home / "repos").exists())
        (self.bin / "ghq").unlink()
        self.run_setup("initialize_ghq")
        self.assertTrue((self.home / "repos").is_dir())
        (self.home / "repos").rmdir()
        self.stub("ghq", 'echo "$HOME/repos"')
        self.run_setup("initialize_ghq")
        self.assertTrue((self.home / "repos").is_dir())

    @unittest.skipUnless(shutil.which("fish"), "requires Fish")
    def test_fzf_preview_preserves_literal_paths(self):
        self.stub("fzf", "exit 1")
        sample = self.home / "O'Brien $notes (draft) [1].txt"
        sample.write_text("preview works\n")
        folder = self.home / "O'Brien files"
        folder.mkdir()
        command = r"""
            source "$argv[1]"
            source "$argv[1]"
            set -g fzf_preview_file_cmd 'head -n 1 --'
            set -g fzf_preview_dir_cmd 'printf "%s\n"'
            _fzf_preview_file "$argv[2]"; or exit 1
            _fzf_preview_file "$argv[3]"; or exit 2
        """
        result = subprocess.run(
            [shutil.which("fish"), "--no-config", "-c", command,
             str(REPO / "home/dot_config/fish/fzf.fish"), str(sample), str(folder)],
            env=self.env, cwd=self.home, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ["preview works", str(folder)])
