"""Offline checks for native project detection in Pulse and Neovim."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

CONFIG = Path(__file__).resolve().parents[1] / 'home/dot_config'


class Projects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='project env ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.env = dict(HOME=str(self.home), PATH=os.environ['PATH'], TERM='xterm-256color',
                        XDG_CONFIG_HOME=str(self.home / '.config'), XDG_CACHE_HOME=str(self.home / 'cache'),
                        STARSHIP_CONFIG=str(self.home / 'starship.toml'), DOTFILES_NVIM=str(CONFIG / 'nvim'))
        if shutil.which('chezmoi'):
            Path(self.env['STARSHIP_CONFIG']).write_bytes(subprocess.check_output(
                ['chezmoi', '--source', str(CONFIG.parents[1]), 'execute-template',
                 '{{ includeTemplate "dot_config/starship.toml.tmpl" . }}'], env=self.env, cwd=self.home))

    @unittest.skipUnless(shutil.which('starship') and shutil.which('chezmoi'), 'requires Starship and chezmoi')
    def test_native_project_markers(self):
        for marker, label in (
            ('uv.lock', 'py'), ('pyproject.toml', 'py'), ('package.json', 'node'),
            ('bun.lock', 'bun'), ('deno.json', 'deno'), ('Cargo.toml', 'rust'),
            ('go.mod', 'go'), ('build.zig', 'zig'), ('pom.xml', 'jvm'), ('app.csproj', '.NET'),
            ('Gemfile', 'ruby'), ('composer.json', 'php'), ('Package.swift', 'swift'),
            ('mix.exs', 'elixir'), ('pubspec.yaml', 'dart'), ('Project.toml', 'julia'),
            ('.luarc.json', 'lua'), ('CMakeLists.txt', 'c/c++'),
        ):
            with self.subTest(marker=marker):
                root = self.home / marker
                root.mkdir()
                (root / marker).write_text('{}')
                if label in ('bun', 'deno'):
                    (root / 'package.json').write_text('{}')
                result = subprocess.run(['starship', 'prompt'], cwd=root, env=self.env,
                                        check=True, capture_output=True, text=True, timeout=5)
                plain = re.sub(r'\x1b\[[0-9;]*[mJ]', '', result.stdout)
                self.assertIn('  ' + label, plain)
                if label in ('bun', 'deno'):
                    self.assertNotIn('  node', plain)
                self.assertNotIn('WARN', result.stderr)

    @unittest.skipUnless(shutil.which('starship') and shutil.which('chezmoi') and os.name == 'posix',
                         'requires Unix Starship and chezmoi')
    def test_python_version_only_reads_metadata(self):
        venv = self.home / '.venv'
        binaries = venv / 'bin'
        binaries.mkdir(parents=True)
        for name in ('python', 'python3', 'python2', 'uv'):
            exe = binaries / name
            exe.write_text('#!/bin/sh\ntouch unexpected-runtime\nexit 1\n')
            exe.chmod(0o755)
        self.env['PATH'] = f'{binaries}:' + self.env['PATH']
        config = venv / 'pyvenv.cfg'
        pin = self.home / '.python-version'
        (self.home / 'pyproject.toml').write_text('[project]\nrequires-python = ">=3.10"\n')
        pin.write_text('3.12.10\n')

        def prompt():
            output = subprocess.check_output(['starship', 'prompt'], cwd=self.home,
                                             env=self.env, text=True, timeout=5)
            self.assertFalse((self.home / 'unexpected-runtime').exists())
            return re.sub(r'\x1b\[[0-9;]*[mJ]', '', output).splitlines()[0]

        for metadata, label in (
            ('version_info = 3.13.4\n', 'py 3.13'),
            ('version = 3.14.1\r\n', 'py 3.14'),
            ('version = invalid\n', 'py 3.12'),
        ):
            config.write_text(metadata)
            self.assertTrue(prompt().endswith(label))
        config.unlink()
        pin.write_text('3.12$(touch unexpected-runtime)\n')
        self.assertTrue(prompt().endswith('  py'))
        pin.unlink()
        self.assertTrue(prompt().endswith('  py'))

    @unittest.skipUnless(shutil.which('nvim') and os.name == 'posix', 'requires Unix Neovim')
    def test_neovim_buffer_isolation(self):
        subprocess.run(['nvim', '-u', 'NONE', '-i', 'NONE', '-l', Path(__file__).with_name('nvim-project.lua')],
                       cwd=self.home, env=dict(self.env, VIRTUAL_ENV='/manual'), check=True, timeout=8)
