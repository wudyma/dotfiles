"""Offline checks for the shared resolver and directory-change hooks."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HOME = Path(__file__).resolve().parents[1] / 'home'


@unittest.skipUnless(shutil.which('nvim') and os.name == 'posix', 'requires Unix Neovim')
class Projects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='project env ')
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.shared = self.home / '.config/project-env'
        shutil.copytree(HOME / 'dot_config/project-env', self.shared)
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home / 'state'),
                        XDG_CONFIG_HOME=str(self.home / '.config'), XDG_CACHE_HOME=str(self.home / 'cache'))
        for name in ('PULSE_PROJECT', 'DOT_PROJECT_VENV', 'DOT_PROJECT_PATH', 'VIRTUAL_ENV', 'CONDA_PREFIX'):
            self.env.pop(name, None)
        self.repo = self.home / 'repo [中]=one'
        self.package = self.repo / 'course'
        self.py = self.package / 'examples'
        self.venv = self.py / '.venv'
        for directory in (self.repo / '.git', self.repo / 'node_modules/.bin',
                          self.package / 'node_modules/.bin', self.venv / 'bin', self.py / 'src'):
            directory.mkdir(parents=True)
        (self.repo / 'bun.lock').touch()
        (self.package / 'package.json').write_text('{}')
        (self.py / 'pyproject.toml').touch()
        (self.venv / 'pyvenv.cfg').write_text('version_info = 3.13.1\nuv = 0.9\n')
        (self.venv / 'bin/python').symlink_to('/bin/true')
        self.env['COURSE'] = str(self.package)

    def resolve(self, path, *args, **extra):
        result = subprocess.run(['nvim', '-l', self.shared / 'shell.lua', path, *args],
                                cwd=self.home, env={**self.env, **extra}, capture_output=True,
                                text=True, check=True, timeout=5)
        return dict(line.split('=', 1) for line in result.stdout.splitlines())

    def test_scope_and_reversibility(self):
        initial = self.env['PATH']
        self.assertEqual(self.resolve(self.py)['PATH'], initial)
        js = self.resolve(self.package, 'trust')
        self.assertTrue(js['PULSE_PROJECT'].startswith('bun'))
        bins = [str(d / 'node_modules/.bin') for d in (self.package, self.repo)]
        self.assertEqual(js['PATH'].split(':')[:2], bins)
        py = self.resolve(self.py / 'src', **{k: v for k, v in js.items() if v})
        self.assertEqual(py['PULSE_PROJECT'], 'py 3.13')
        self.assertEqual(py['PATH'], f'{self.venv}/bin:{initial}')
        self.assertEqual(py['VIRTUAL_ENV'], str(self.venv))
        self.assertEqual(self.resolve(self.py, **py), py)
        self.assertEqual(self.resolve(self.home, **py)['PATH'], initial)
        manual = self.resolve(self.py, VIRTUAL_ENV='/manual')
        self.assertEqual(manual['VIRTUAL_ENV'], '/manual')
        self.assertEqual(manual['PATH'], initial)
        self.assertFalse(self.resolve(self.py, CONDA_PREFIX='/manual')['VIRTUAL_ENV'])
        (self.py / 'src/.git').touch()
        self.assertFalse(self.resolve(self.py / 'src', **py)['VIRTUAL_ENV'])
        self.assertEqual(self.resolve(self.py, 'untrust', **py)['PATH'], initial)
        self.assertEqual(self.resolve(self.package)['PATH'], initial)

    def test_other_languages_and_missing_interpreter(self):
        (self.venv / 'bin/python').unlink()
        self.assertFalse(self.resolve(self.py, 'trust')['VIRTUAL_ENV'])
        for name, contents, label in [
            ('go.mod', 'module sample\n\ngo 1.25\n', 'go 1.25'),
            ('rust-toolchain.toml', '[toolchain]\nchannel = "stable"\n', 'rust stable'),
            ('Example.csproj', '', 'dotnet'), ('pom.xml', '', 'jvm'),
            ('CMakeLists.txt', '', 'c++'), ('build.zig', '', 'zig'),
            ('Gemfile', '', 'ruby'), ('composer.json', '', 'php'),
            ('deno.json', '', 'deno'), ('Package.swift', '', 'swift'),
        ]:
            directory = self.repo / ('test-' + name)
            directory.mkdir()
            (directory / name).write_text(contents)
            self.assertEqual(self.resolve(directory)['PULSE_PROJECT'], label)
        (self.repo / 'bun.lock').unlink()
        self.assertTrue(self.resolve(self.package)['PULSE_PROJECT'].startswith('node'))

    def test_git_scope_without_language_marker_at_root(self):
        (self.repo / 'bun.lock').unlink()
        self.assertTrue(self.resolve(self.py, 'trust')['VIRTUAL_ENV'])
        self.assertFalse(self.resolve(self.repo, 'untrust')['PULSE_PROJECT'])
        self.assertFalse(self.resolve(self.py)['VIRTUAL_ENV'])
        self.resolve(self.repo, 'untrust')  # Already revoked.
        self.assertFalse(self.resolve(self.repo, 'trust')['PULSE_PROJECT'])
        self.assertTrue(self.resolve(self.package)['DOT_PROJECT_PATH'])

    def test_failed_untrust_is_reported(self):
        self.resolve(self.py, 'trust')
        record, = (self.home / '.local/state/project-env').iterdir()
        # unlink must fail even for a privileged test runner.
        record.unlink()
        record.mkdir()
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.resolve(self.repo, 'untrust')
        self.assertIn('Could not revoke trust', failure.exception.stderr)

    def test_nested_shell_detaches_before_resolving_nvim_and_on_failure(self):
        (self.venv / 'bin/nvim').symlink_to('/bin/false')
        (self.package / 'node_modules/.bin/nvim').symlink_to('/bin/false')
        inherited = self.resolve(self.py, 'trust')
        self.env.update(inherited, ORIGINAL_PATH=self.env['PATH'])
        for shell, flags, script in [
            ('fish', ['--no-config', '-c'], f"""
                source "{HOME}/dot_config/fish/project.fish"
                cd "$COURSE"
                echo $PULSE_PROJECT
                cd "$HOME"
                test "$PATH" = "$ORIGINAL_PATH"; and not set -q VIRTUAL_ENV; or exit 1
                cd "$COURSE/examples"
                set -gx VIRTUAL_ENV /manual
                project-env invalid; and exit 2
                test "$PATH" = "$ORIGINAL_PATH"; and test "$VIRTUAL_ENV" = /manual; or exit 3
                not set -q PULSE_PROJECT; and not set -q DOT_PROJECT_PATH
            """),
            ('zsh', ['-f', '-c'], f"""
                source "{HOME}/dot_config/zsh/project.zsh"
                cd "$COURSE"
                echo "$PULSE_PROJECT"
                cd "$HOME"
                [[ $PATH = "$ORIGINAL_PATH" && -z $VIRTUAL_ENV ]] || exit 1
                cd "$COURSE/examples"
                export VIRTUAL_ENV=/manual
                project-env invalid && exit 2
                [[ $PATH = "$ORIGINAL_PATH" && $VIRTUAL_ENV = /manual && -z $PULSE_PROJECT$DOT_PROJECT_PATH ]]
            """),
        ]:
            with self.subTest(shell=shell):
                if not shutil.which(shell):
                    self.skipTest(f'{shell} unavailable')
                proc = subprocess.run([shell, *flags, script], cwd=self.py, env=self.env,
                                      capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertTrue(proc.stdout.startswith('bun'), proc.stdout + proc.stderr)
                self.assertIn('Usage: project-env', proc.stderr)

    def test_neovim_buffer_isolation(self):
        self.resolve(self.py, 'trust')
        shutil.copytree(HOME / 'dot_config/nvim/lua', self.home / '.config/nvim/lua')
        subprocess.run(['nvim', '-l', Path(__file__).with_name('nvim-project.lua')],
                       cwd=self.home, env=self.env, check=True, timeout=8)

    def check_hook(self, shell, flags, script):
        if not shutil.which(shell):
            self.skipTest(f'{shell} unavailable')
        proc = subprocess.run([shell, *flags, script], cwd=self.py, env=self.env,
                              text=True, capture_output=True, timeout=12)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.splitlines(), ['py 3.13', str(self.venv), 'bun', 'clean'], proc.stderr)

    def test_fish(self):
        self.check_hook('fish', ['--no-config', '-c'], f'''
            set saved "$PATH"
            source "{HOME}/dot_config/fish/project.fish"
            echo $PULSE_PROJECT
            project-env trust
            echo $VIRTUAL_ENV
            cd "$COURSE"
            string split ' ' "$PULSE_PROJECT" | head -1
            cd "$HOME"
            test "$PATH" = "$saved"; and not set -q VIRTUAL_ENV; and echo clean
        ''')

    def test_zsh(self):
        self.check_hook('zsh', ['-f', '-c'], f'''
            saved=$PATH
            source "{HOME}/dot_config/zsh/project.zsh"
            echo $PULSE_PROJECT
            project-env trust
            echo $VIRTUAL_ENV
            cd "$COURSE"
            echo "${{PULSE_PROJECT%% *}}"
            cd "$HOME"
            [[ $PATH = "$saved" && -z $VIRTUAL_ENV ]] && echo clean
        ''')

    def test_powershell(self):
        self.check_hook('pwsh', ['-NoProfile', '-NonInteractive', '-Command'], f'''
            $saved = $env:PATH
            $global:LASTEXITCODE = 47
            . "{HOME}/Documents/PowerShell/Project.ps1"
            $env:PULSE_PROJECT
            project-env trust
            $env:VIRTUAL_ENV
            Set-Location -LiteralPath $env:COURSE
            ($env:PULSE_PROJECT -split ' ')[0]
            Set-Location -LiteralPath $HOME
            if ($env:PATH -eq $saved -and !$env:VIRTUAL_ENV -and $LASTEXITCODE -eq 47) {{ 'clean' }}
        ''')
