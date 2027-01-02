"""Rendered Starship prompts and interactive session behavior."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


class PromptTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('starship') and shutil.which('chezmoi'), 'requires Starship and chezmoi')
    def test_prompt_for_remote_detached_head_and_merge(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-prompt-') as temporary:
            root = Path(temporary)
            env = dict(os.environ, HOME=temporary, XDG_CACHE_HOME=str(root / 'cache'),
                       STARSHIP_CONFIG=str(root / 'starship.toml'),
                       GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1',
                       SSH_CONNECTION='127.0.0.1 12345 127.0.0.1 22', TERM='xterm-256color')
            env.pop('PULSE_HOST', None)

            def run(*command):
                return subprocess.run(command, cwd=root, env=env, capture_output=True,
                                      text=True, timeout=20, check=True)

            Path(env['STARSHIP_CONFIG']).write_text(
                run('chezmoi', '--source', str(REPO), 'execute-template',
                    '{{ includeTemplate "dot_config/starship.toml.tmpl" . }}').stdout)
            run('git', 'init', '-q')
            run('git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                '-c', 'commit.gpgSign=false', 'commit', '--allow-empty', '-qm', 'fixture')
            run('git', 'checkout', '--detach', '-q', 'HEAD')
            commit = run('git', 'rev-parse', 'HEAD').stdout.strip()
            (root / '.git/MERGE_HEAD').write_text(commit + '\n')
            result = run('starship', 'prompt', '--cmd-duration', '12000')
            plain = re.sub(r'\x1b\[[0-9;]*m', '', result.stdout)
            self.assertIn('@' + socket.gethostname().split('.')[0], plain)
            self.assertIn(commit[:7], plain)
            self.assertIn('MERGING', plain)
            self.assertIn('12s', plain)
            self.assertEqual(result.stderr, '')
            hostname = run('starship', 'module', 'hostname').stdout
            self.assertIn('\x1b[38;2;153;173;194m@\x1b[38;2;242;198;129m', hostname)
            for name in ('SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY'):
                env.pop(name, None)
            self.assertEqual(run('starship', 'module', 'hostname').stdout, '')

    @unittest.skipUnless(all(shutil.which(c) for c in ('fish', 'starship', 'chezmoi')),
                         'Fish, Starship and chezmoi are required')
    def test_pulse_fish_prompt(self):
        with tempfile.TemporaryDirectory(prefix='pulse test ') as temporary:
            root = Path(temporary)
            config = root / '.config'
            (config / 'fish').mkdir(parents=True)
            (config / 'starship').mkdir()
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=str(config),
                       XDG_CACHE_HOME=str(root / 'cache'), TERM='xterm-256color',
                       TERM_PROGRAM='rex', REX_BLOCK='', PULSE_REX_REMOTE='1',
                       VIRTUAL_ENV='/example/py312', DOTFILES_SKIP_PDFJS='1')
            for name in ('SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY', 'STARSHIP_CONFIG',
                         'PULSE_HOST', 'PULSE_GAP', 'STARSHIP_CACHE'):
                env.pop(name, None)
            subprocess.run(['chezmoi', '--source', str(REPO), '--no-tty', 'apply',
                            str(config / 'starship.toml'), str(config / 'starship'),
                            str(config / 'fish/colors.fish'), str(config / 'fish/pulse.fish')], env=env, cwd=root, check=True)

            self.assertFalse((config / 'starship/pulse-medium-session.toml').exists())

            def render(command, cols=100, lines=24, platform='Linux', cwd=root):
                script = r'''
                    set -l platform $argv[1]
                    starship init fish | source
                    source "$__fish_config_dir/colors.fish"
                    source "$__fish_config_dir/pulse.fish"
                    set -g COLUMNS $argv[2]
                    set -g LINES $argv[3]
                    set -g CMD_DURATION 12500
                    if test -n "$argv[4]"
                        emit fish_postexec "$argv[4]"
                        false
                    end
                    fish_prompt
                    echo LEFT_END
                    fish_right_prompt
                    echo RIGHT_END
                    fish_prompt --final-rendering
                    test "$CMD_DURATION" = 12500; and not set -q STARSHIP_CONFIG
                '''
                result = subprocess.run(['fish', '--no-config', '-i', '-c', script, platform,
                                        str(cols), str(lines), command], env=dict(env, PWD=str(cwd)), cwd=cwd,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, '')
                plain = re.sub(r'\x1b\[[0-9;]*[mJ]', '', result.stdout)
                left, rest = plain.split('LEFT_END\n')
                right, history = rest.split('RIGHT_END\n')
                return left, right, history

            host = '@' + socket.gethostname().split('.')[0]
            # Rex can start at 80 columns before resizing to the phone's width.
            # Padding after the directory would wrap and leave a stale prompt.
            left, right, _ = render('', cols=80)
            self.assertEqual(left, f'◆ {host} ~\n╰❯ ')
            self.assertIn('py312', right)
            left, _, history = render('codex exec test')
            self.assertTrue(left.startswith('\n◆ ' + host), left)
            self.assertIn('py312  12s  ×1\n╰❯ ', left)
            self.assertEqual(history, host + ' ~ › ')
            workspace = root / 'workspace'
            workspace.mkdir()
            (workspace / 'package.json').write_text('{}')
            (workspace / 'bun.lock').touch()
            examples = workspace / 'examples'
            examples.mkdir()
            (examples / '.python-version').write_text('3.13.4\n')
            for width in (60, 80, 110):
                left, right, _ = render('ls', cols=width, cwd=workspace)
                self.assertEqual((left + right).count('  bun'), 1)
                self.assertNotIn('  node', left + right)
                self.assertEqual((left + right).count('py312'), 1)
                self.assertEqual('  bun' in right, width < 100)
                del env['VIRTUAL_ENV']
                left, right, _ = render('ls', cols=width, cwd=examples)
                self.assertEqual((left + right).count('py 3.13'), 1)
                self.assertEqual('py 3.13' in right, width < 100)
                env['VIRTUAL_ENV'] = '/example/py312'
            env.update(TERM_PROGRAM='', REX_BLOCK='test')
            self.assertTrue(render('codex')[0].startswith('◆ ' + host))
            env.update(TERM_PROGRAM='rex', REX_BLOCK='')
            del env['PULSE_REX_REMOTE']
            for platform in ('Linux', 'Darwin'):
                left, _, history = render('', platform=platform)
                self.assertTrue(left.startswith('◇ ~'), left)
                self.assertNotIn(host, history)
            env.update(SSH_TTY='/dev/ttys001', PULSE_REX_REMOTE='0')
            left, _, _ = render('', platform='Darwin')
            self.assertTrue(left.startswith('◆ '), left)
            self.assertIn(host, left)  # Starship may insert the SSH username before @host.
            del env['SSH_TTY']
            for command in ('nvim app.py', 'codex', 'claude', 'c', 'claude-yolo', 'cmg', 'dsh-tui', 'dst', 'pi'):
                left, _, _ = render(command, platform='Darwin')
                self.assertTrue(left.startswith('◇ ~'), left)
                self.assertNotIn('12s', left)
                self.assertNotIn(host, left)
            env['PULSE_REX_REMOTE'] = '1'
            for command in ('c -p test', 'claude --print test', 'claude-yolo -p test',
                            'dsh-tui run test', 'dst -p test', 'dst cli', 'pi --print test'):
                left, right, _ = render(command, cols=80)
                self.assertTrue(left.startswith('\n◆ ' + host), left)
                self.assertIn('×1', left)
                self.assertIn('py312  12s', right)
            left, right, _ = render('c', cols=80)
            self.assertTrue(left.startswith('◆ ' + host), left)
            self.assertNotIn('12s', left + right)
            repo = root / 'repos/github.com/wudyma/dotfiles'
            repo.mkdir(parents=True)
            subprocess.run(['git', 'init', '-q', '-b', 'feature/preview-download-buttons'],
                           env=env, cwd=repo, check=True)
            for cols in (71, 72, 99, 100):
                with self.subTest(cols=cols):
                    left, right, _ = render('git status', cols=cols, cwd=repo)
                    self.assertNotIn('github.com', left)
                    path = '…/wudyma/dotfiles' if cols >= 100 else 'wudyma/dotfiles' if cols >= 72 else 'dotfiles'
                    self.assertIn(f'{host} {path} ', left)
                    self.assertEqual('' in left, cols >= 72)
                    self.assertEqual('12s' in left, cols >= 100)
                    self.assertEqual('12s' in right, 72 <= cols < 100)
                    self.assertEqual('py312' in right, cols < 100)
                    self.assertEqual('py312' in left, cols >= 100)
                    if 72 <= cols < 100:
                        self.assertIn('feature/prev…', left)
                    elif cols >= 100:
                        self.assertIn('feature/preview-dow…', left)
            other = root / 'repos/gitlab.com/wudyma/dotfiles'
            other.mkdir(parents=True)
            left, _, _ = render('git status', cwd=other)
            self.assertIn('…/gitlab.com/wudyma/dotfiles', left)
            left, _, _ = render('git status', cols=80, cwd=other)
            self.assertIn(' gitlab.com/wudyma/dotfiles ', left)
            left, right, _ = render('uv run pytest', cols=48, lines=18)
            self.assertTrue(left.startswith('◆ ' + host), left)
            self.assertNotIn('py312', left)
            self.assertIn('py312', right)
            self.assertIn('×1\n╰❯ ', left)
