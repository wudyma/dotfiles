"""Exercise Neovim helpers without plugins, network access or a real RPC socket."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TESTS = Path(__file__).resolve().parent
CONFIG = TESTS.parent / "home/dot_config/nvim"


@unittest.skipUnless(shutil.which("nvim") and os.name == "posix", "requires Unix Neovim")
class EditorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="editor test ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], DOTFILES_NVIM=str(CONFIG))

    def test_package_float_keymaps_follow_window_focus(self):
        subprocess.run(["nvim", "-u", "NONE", "-i", "NONE", "-l", TESTS / "nvim-editor.lua"],
                       cwd=self.home, env=self.env, check=True, timeout=8)

    def test_lazygit_editor_commands(self):
        editor = self.home / "nvim"
        editor.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        editor.chmod(0o755)
        filename = "sample file.ts"
        socket = "rpc socket"
        for shell in ("sh", "zsh", "fish"):
            if not shutil.which(shell):
                continue
            with self.subTest(shell=shell):
                env = dict(self.env, SHELL=shutil.which(shell))
                subprocess.run(["nvim", "-u", "NONE", "-i", "NONE", "-l", "-"], input="""
                    vim.opt.runtimepath:prepend(vim.env.DOTFILES_NVIM)
                    local git = require("wudyma.utils.lazygit")
                    vim.fn.writefile({ git.edit_command(), git.edit_command({ at_line = true }) }, "commands")
                """, text=True, cwd=self.home, env=env, check=True, timeout=8)
                env["PATH"] = str(self.home) + os.pathsep + env["PATH"]
                commands = (self.home / "commands").read_text().splitlines()
                self.assertEqual(len(commands), 2)
                for at_line, cmd in enumerate(commands):
                    cmd = cmd.replace("{{filename}}", f'"{filename}"').replace("{{line}}", "17")
                    args = ["--server", socket]
                    expected = (args + ["--remote-send", "q"]
                                + args + ["--remote-send", '<Cmd>lua require("wudyma.utils.lazygit").focus_origin()<CR>']
                                + args + ["--remote", filename])
                    if at_line:
                        expected += args + ["--remote-send", ":17<CR>"]
                    local = (["+17"] if at_line else []) + ["--", filename]
                    for variables, calls in ((env, local), (dict(env, NVIM=socket), expected)):
                        out = subprocess.check_output([shell, "-c", cmd], cwd=self.home,
                                                      env=variables, text=True, timeout=5)
                        self.assertEqual(out.splitlines(), calls)
