"""Shared temporary home and isolated command fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class ShellFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='dotfiles shell ')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.config = self.root / 'config'
        shutil.copytree(REPO / 'home/dot_config/fish', self.config / 'fish',
                        ignore=shutil.ignore_patterns('fish_variables', 'config-local.fish', '__pycache__'))
        self.zsh = self.root / '.config/zsh'
        self.zsh.mkdir(parents=True)
        shutil.copyfile(REPO / 'home/dot_zshenv', self.root / '.zshenv')
        for src in (REPO / 'home/dot_config/zsh').iterdir():
            if src.is_file() and src.name != 'local.zsh' and src.suffix != '.tmpl':
                shutil.copyfile(src, self.zsh / src.name.replace('dot_', '.', 1))
        # Isolate optional-tool tests from Homebrew installed on the test machine.
        for name in ('config-macos.fish', 'config-linux.fish'):
            (self.config / 'fish' / name).write_text('# platform fixture\n')
        (self.zsh / 'homebrew.zsh').write_text('# Homebrew fixture\n')
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.marker = self.root / 'unexpected'
        for name in ('curl', 'git', 'sudo', 'starship', 'zoxide'):
            stub = self.bin / name
            stub.write_text('#!/bin/sh\nprintf "%s\\n" "$0" >> "$DOTFILES_TEST_MARKER"\nexit 91\n')
            stub.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.root), XDG_CONFIG_HOME=str(self.config),
                        XDG_DATA_HOME=str(self.root / 'data'), XDG_CACHE_HOME=str(self.root / 'cache'),
                        PATH=f'{self.bin}:/usr/bin:/bin', TERM='screen-256color',
                        LANG='C', LC_CTYPE='C',
                        DOTFILES_TEST_MARKER=str(self.marker), ZDOTDIR=str(self.zsh),
                        XDG_STATE_HOME=str(self.root / 'state'))
        for name in ('ZSH', 'ZSH_CUSTOM', 'ZSH_CACHE_DIR', 'ZSH_COMPDUMP', 'HISTFILE', 'BASH_ENV', 'ENV', 'TMUX', 'CI', 'LC_ALL'):
            self.env.pop(name, None)

        self.render_integrations([])

    def render_integrations(self, disabled):
        if not shutil.which('chezmoi'):
            self.skipTest('requires chezmoi to render shell integrations')
        for shell, folder in [('fish', self.config / 'fish'), ('zsh', self.zsh)]:
            target = folder / ('integrations.' + shell)
            source = REPO / 'home/dot_config' / shell / (target.name + '.tmpl')
            target.write_bytes(subprocess.check_output(
                [shutil.which('chezmoi'), '--source', str(REPO), '--override-data',
                 json.dumps({'disabledTools': disabled}), 'execute-template'],
                input=source.read_bytes(), cwd=self.root, env=self.env))

    def run_shell(self, shell, code, interactive=False):
        executable = shutil.which(shell)
        if not executable:
            self.skipTest(f'{shell} is not installed')
        args = [executable, '--no-config'] if shell == 'fish' else [executable, '-f']
        if interactive:
            args.append('-i')
        result = subprocess.run(args + ['-c', code], env=self.env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result
