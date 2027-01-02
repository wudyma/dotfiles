"""Offline smoke tests for shell startup and vendored plugin integrity."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]


class VendorTests(unittest.TestCase):
    def test_vendored_plugins_match_manifest(self):
        root = REPO / 'home/dot_config/fish/vendor'
        manifest = json.loads((root / 'manifest.json').read_text())
        for name, plugin in manifest.items():
            self.assertRegex(plugin['commit'], r'^[0-9a-f]{40}$')
            for file, expected in plugin['files'].items():
                self.assertEqual(hashlib.sha256((root / name / file).read_bytes()).hexdigest(), expected, file)
            self.assertTrue(any(file.lower().startswith('license') for file in plugin['files']))

    def test_neovim_lockfile_is_tracked_and_matches_plugins(self):
        lockfile = REPO / 'home/dot_config/nvim/nvim-pack-lock.json'
        self.assertTrue(lockfile.is_file())
        result = subprocess.run(
            ['git', 'check-ignore', '--no-index', 'home/dot_config/nvim/nvim-pack-lock.json'],
            cwd=REPO, capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        init = (REPO / 'home/dot_config/nvim/lua/wudyma/plugins/init.lua').read_text()
        declared = {
            repo.rsplit('/', 1)[1]: 'https://github.com/' + repo
            for repo in re.findall(r'gh\("([^"]+)"\)', init)
        }
        plugins = json.loads(lockfile.read_text())['plugins']
        self.assertEqual(set(plugins), set(declared))
        for name, entry in plugins.items():
            self.assertEqual(entry['src'], declared[name], name)
            self.assertRegex(entry['rev'], r'^[0-9a-f]{40}$', name)


class ShellTests(unittest.TestCase):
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

    def test_shell_syntax(self):
        for shell, paths in (
            ('fish', list((REPO / 'home/dot_config/fish').rglob('*.fish'))),
            ('zsh', [self.root / '.zshenv', *self.zsh.iterdir()]),
        ):
            executable = shutil.which(shell)
            if not executable:
                self.skipTest(f'{shell} is not installed')
            for path in paths:
                result = subprocess.run([executable, '-n', str(path)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, f'{path}: {result.stderr}')

    def test_fish_noninteractive_only_sets_environment(self):
        result = self.run_shell('fish', 'source "$XDG_CONFIG_HOME/fish/config.fish"; printf "%s %s" "$TERM" "$EDITOR"')
        self.assertEqual(result.stdout, 'screen-256color nvim')
        self.assertFalse(self.marker.exists())

    def test_macos_fish_exports_the_deployed_eza_theme_directory(self):
        self.env.pop('EZA_CONFIG_DIR', None)
        self.env['MACOS_FISH'] = str(REPO / 'home/dot_config/fish/config-macos.fish')
        probe = 'source "$MACOS_FISH"; printenv EZA_CONFIG_DIR; or true'
        self.assertEqual(self.run_shell('fish', probe).stdout, '')
        theme = self.root / '.config/eza/theme.yml'
        theme.parent.mkdir()
        theme.touch()
        self.assertEqual(self.run_shell('fish', probe).stdout.strip(), str(theme.parent))
        self.env['EZA_CONFIG_DIR'] = '/custom/eza'
        self.assertEqual(self.run_shell('fish', probe).stdout.strip(), '/custom/eza')

    def test_macos_zsh_eza_theme_and_overrides(self):
        self.env.pop('EZA_CONFIG_DIR', None)
        probe = 'OSTYPE=darwin; source "$ZDOTDIR/.zshrc"; printenv EZA_CONFIG_DIR || true'
        self.assertEqual(self.run_shell('zsh', probe).stdout, '')
        theme = self.root / '.config/eza/theme.yml'
        theme.parent.mkdir()
        theme.touch()
        self.assertEqual(self.run_shell('zsh', probe).stdout.strip(), str(theme.parent))
        self.env['EZA_CONFIG_DIR'] = '/custom/eza'
        self.assertEqual(self.run_shell('zsh', probe).stdout.strip(), '/custom/eza')
        (self.zsh / 'local.zsh').write_text('export EZA_CONFIG_DIR=/local/eza\n')
        self.assertEqual(self.run_shell('zsh', probe).stdout.strip(), '/local/eza')

    def test_zsh_noninteractive_only_sets_environment(self):
        result = self.run_shell('zsh', 'source "$ZDOTDIR/.zshrc"; printf "%s %s" "$TERM" "$EDITOR"')
        self.assertEqual(result.stdout, 'screen-256color nvim')
        self.assertFalse(self.marker.exists())

    def test_shells_preserve_locale_and_local_environment_overrides(self):
        (self.config / 'fish/config-local.fish').write_text(
            'set -gx EDITOR local-editor\nset -gx EZA_CONFIG_DIR /local/eza\n')
        (self.root / '.zshrc.local').write_text(
            'export EDITOR=local-editor\nexport EZA_CONFIG_DIR=/local/eza\n')
        for shell, code in (
            ('fish', 'source "$XDG_CONFIG_HOME/fish/config.fish"; '
             'printf "%s|%s|%s|%s" "$LANG" "$LC_CTYPE" "$EDITOR" "$EZA_CONFIG_DIR"'),
            ('zsh', 'source "$ZDOTDIR/.zshrc"; '
             'printf "%s|%s|%s|%s" "$LANG" "$LC_CTYPE" "$EDITOR" "$EZA_CONFIG_DIR"'),
        ):
            with self.subTest(shell=shell):
                result = self.run_shell(shell, code)
                self.assertEqual(result.stdout, 'C|C|local-editor|/local/eza')
                self.assertEqual(result.stderr, '')

    def test_cd_preserves_the_callers_environment(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        (self.bin / 'nvim').symlink_to(self.bin / 'git')
        self.env['VIRTUAL_ENV'] = '/manual'
        (self.root / 'workspace/node_modules/.bin').mkdir(parents=True)
        (self.root / 'workspace/bun.lock').touch()
        (self.root / 'workspace/examples/.venv/bin').mkdir(parents=True)
        (self.root / 'workspace/examples/pyproject.toml').touch()
        # A user may have edited these old files, so withdrawal can leave them behind.
        (self.root / '.config/project-env').mkdir()
        (self.root / '.config/project-env/shell.lua').touch()
        (self.config / 'fish/project.fish').write_text('nvim\n')
        (self.zsh / 'project.zsh').write_text('nvim\n')
        for shell, code in (
            ('fish', '''
                source "$XDG_CONFIG_HOME/fish/config.fish"
                set -l initial "$PATH"
                for dir in ~/workspace ~/workspace/examples ~
                    cd "$dir"; or exit 1
                    test "$PATH" = "$initial"; and test "$VIRTUAL_ENV" = /manual; or exit 2
                end
            '''),
            ('zsh', '''
                source "$ZDOTDIR/.zshrc"
                initial=$PATH
                for dir in ~/workspace ~/workspace/examples ~; do
                    cd "$dir" || exit 1
                    [[ $PATH = "$initial" && $VIRTUAL_ENV = /manual ]] || exit 2
                done
            '''),
        ):
            with self.subTest(shell=shell):
                self.run_shell(shell, code, interactive=True)
                self.assertFalse(self.marker.exists())

    @unittest.skipUnless(os.name == 'posix', 'requires a Unix terminal')
    def test_rex_cursor_handoff(self):
        import pty

        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        self.render_integrations(['nvim', 'starship'])
        for name in ('TMUX', 'STY', 'ZELLIJ', 'NVIM'):
            self.env.pop(name, None)
        for shell, flags, startup, events in (
            ('fish', '--no-config', '$XDG_CONFIG_HOME/fish/config.fish',
             'emit fish_postexec; emit fish_preexec dst; printf APP; emit fish_postexec dst; emit fish_focus_in'),
            ('zsh', '-f', '$ZDOTDIR/.zshrc',
             'for hook in $precmd_functions; do $hook; done; '
             'for hook in $preexec_functions; do $hook dst; done; printf APP; '
             'for hook in $precmd_functions; do $hook; done'),
        ):
            if not shutil.which(shell):
                self.skipTest(f'{shell} is not installed')
            code = f'source "{startup}"; printf START; {events}; printf END'
            for term, program, block, enabled in (
                ('xterm-rex', '', '', True),
                ('xterm-256color', 'rex', '', True),
                ('xterm-256color', '', 'test', True),
                ('xterm-256color', '', '', False),
                ('tmux-256color', 'rex', 'test', False),
            ):
                with self.subTest(shell=shell, term=term, program=program, block=block):
                    env = dict(self.env, TERM=term, TERM_PROGRAM=program, REX_BLOCK=block)
                    master, slave = pty.openpty()
                    try:
                        result = subprocess.run([shutil.which(shell), flags, '-i', '-c', code], env=env,
                                                stdout=slave, stderr=subprocess.PIPE, timeout=8)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        os.set_blocking(master, False)
                        output = os.read(master, 4096)
                        expected = b'\x1b[?12;25sAPP\x1b[?12;25r' if enabled else b'APP'
                        self.assertIn(b'START' + expected + b'END', output)
                        self.assertNotRegex(output + result.stderr, rb'\x1b(?:\[\d* q|\[\?12[hl]|\]1?12\b)')
                    finally:
                        os.close(slave)
                        os.close(master)
            with patch.dict(self.env, TERM='xterm-rex'):
                self.assertIn('STARTAPPEND', self.run_shell(shell, code, interactive=True).stdout)

    def test_rex_neovim_saves_blink_around_alternate_screen(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        self.env.pop('NVIM_TERMDEFS', None)
        self.env.update(TERM_PROGRAM='', REX_BLOCK='')
        expected = {'enter_ca_mode': '\x1b[?12s\x1b[?1049h\x1b[22;0;0t',
                    'exit_ca_mode': '\x1b[?1049l\x1b[23;0;0t\x1b[?12r'}
        for shell, startup in (('fish', '$XDG_CONFIG_HOME/fish/config.fish'), ('zsh', '$ZDOTDIR/.zshrc')):
            def termdefs():
                code = f'source "{startup}"; printf "%s" "$NVIM_TERMDEFS"'
                return self.run_shell(shell, code, interactive=True).stdout

            with self.subTest(shell=shell):
                self.render_integrations([])
                self.assertEqual(termdefs(), '')
                for name, value in [('TERM', 'xterm-rex'), ('TERM_PROGRAM', 'rex'), ('REX_BLOCK', '1')]:
                    with patch.dict(self.env, {name: value}):
                        self.assertEqual(json.loads(termdefs()), expected)
                with patch.dict(self.env, TERM_PROGRAM='rex', NVIM_TERMDEFS='{}'):
                    self.assertEqual(termdefs(), '{}')
                self.render_integrations(['nvim'])
                with patch.dict(self.env, TERM_PROGRAM='rex'):
                    self.assertEqual(termdefs(), '')

    def test_reloading_shell_config_does_not_duplicate_paths(self):
        for directory in ('bin', '.local/bin', '.bun/bin', '.cargo/bin'):
            (self.root / directory).mkdir(parents=True, exist_ok=True)
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        for shell, code in (
            ('fish', 'source "$XDG_CONFIG_HOME/fish/config.fish"; '
             'source "$XDG_CONFIG_HOME/fish/config.fish"; '
             'printf "%s\\n" $PATH; printf "FUNCTIONS\\n"; printf "%s\\n" $fish_function_path'),
            ('zsh', 'source "$ZDOTDIR/.zshrc"; source "$ZDOTDIR/.zshrc"; '
             'printf "%s\\n" "${path[@]}"'),
        ):
            with self.subTest(shell=shell):
                result = self.run_shell(shell, code, interactive=True)
                paths = result.stdout.split('FUNCTIONS\n')[0].splitlines()
                self.assertEqual(len(paths), len(set(paths)), paths)
                for directory in ('.local/bin', '.bun/bin', '.cargo/bin'):
                    self.assertIn(str(self.root / directory), paths)
                if shell == 'fish':
                    functions = result.stdout.split('FUNCTIONS\n')[1].splitlines()
                    self.assertEqual(len(functions), len(set(functions)), functions)

    def test_chezmoi_shortcuts(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        for name, body in {
            'chezmoi': 'case "$*" in\n'
                       '  status) echo status ;;\n'
                       '  execute-template*) echo inventory ;;\n'
                       '  "git -- rev-parse --show-toplevel") echo "$HOME/my dots" ;;\n'
                       '  *) exit 1 ;;\nesac\n',
            'lazygit': 'printf "%s\\n" "$@"\n',
        }.items():
            stub = self.bin / name
            stub.write_text('#!/bin/sh\n' + body)
            stub.chmod(0o755)
        for shell, startup in (
            ('fish', 'source "$XDG_CONFIG_HOME/fish/config.fish"'),
            ('zsh', 'source "$ZDOTDIR/.zshrc"'),
        ):
            with self.subTest(shell=shell):
                result = self.run_shell(shell, startup + "\ncm status\ncm tools\ncm tools --all\ncm tools --check\ncmg log", interactive=True)
                self.assertEqual(result.stdout.splitlines(),
                                 ['status', 'inventory', 'inventory', 'inventory', '-p', str(self.root / 'my dots'), 'log'])

    @unittest.skipUnless(shutil.which('chezmoi') and shutil.which('fzf'), 'requires chezmoi and fzf')
    def test_project_picker(self):
        dots = self.root / 'custom checkout'
        project = self.root / 'repos/github.com/team/project [中]'
        other = self.root / 'repos/github.com/other/project [中]'
        for path in (dots, project, other):
            path.mkdir(parents=True)
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        self.env.update(LANG='C.UTF-8', LC_CTYPE='C.UTF-8', DOTS=str(dots), PROJECT=str(project), OTHER=str(other))
        self.env.pop('FZF_DEFAULT_OPTS_FILE', None)
        picker = self.root / '.config/ghq/pick'
        picker.parent.mkdir(parents=True)
        picker.write_bytes(subprocess.check_output(
            [shutil.which('chezmoi'), '--source', str(REPO), 'execute-template'],
            input=(REPO / 'home/dot_config/ghq/executable_pick.tmpl').read_bytes(), env=self.env))
        picker.chmod(0o755)
        for name, body in {
            'chezmoi': 'echo "$DOTS"',
            'ghq': 'case "$1" in root) echo "$HOME/repos";; '
                   'list) printf "%s\\n" "$DOTS" "$PROJECT" "$PROJECT" "$OTHER";; esac',
        }.items():
            stub = self.bin / name
            stub.write_text('#!/bin/sh\n' + body + '\n')
            stub.chmod(0o755)
        (self.bin / 'fzf').symlink_to(shutil.which('fzf'))
        for query, expected in [('dotfiles', [dots]), ('project', [project, other]),
                                ('team', [project]), ('github.com/', [])]:
            result = subprocess.run([str(picker)], capture_output=True, text=True,
                                    env=dict(self.env, FZF_DEFAULT_OPTS='--filter=' + query))
            self.assertEqual(result.stdout.splitlines(), list(map(str, expected)), result.stderr)
            self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)

        for shell, startup in (
            ('fish', 'source "$XDG_CONFIG_HOME/fish/config.fish"; function commandline; end; '
                     'source "$XDG_CONFIG_HOME/fish/functions/fzf_change_directory.fish"'),
            ('zsh', 'source "$ZDOTDIR/.zshrc"; function zle() { :; }'),
        ):
            for query, expected in [('team', project), ('dotfiles', dots), ('not-found', self.root)]:
                with self.subTest(shell=shell, query=query):
                    self.env['FZF_DEFAULT_OPTS'] = '--filter=' + query
                    result = self.run_shell(shell, startup + '\ncd "$HOME"; fzf_change_directory; pwd', interactive=True)
                    self.assertEqual(result.stdout.strip(), str(expected), result.stderr)

    def test_fish_fresh_clone_has_complete_fzf_bindings(self):
        # Init tools are unavailable; only fzf's presence is needed to load bindings.
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        stub = self.bin / 'fzf'
        stub.write_text('#!/bin/sh\nexit 0\n')
        stub.chmod(0o755)
        result = self.run_shell('fish', '''
            source "$XDG_CONFIG_HOME/fish/config.fish"
            source "$XDG_CONFIG_HOME/fish/functions/fish_user_key_bindings.fish"
            fish_user_key_bindings
            for func in _fzf_search_directory _fzf_search_git_log _fzf_search_git_status _fzf_search_history _fzf_search_processes _fzf_search_variables
                functions -q $func; or exit 1
            end
            source "$XDG_CONFIG_HOME/fish/config.fish"
            bind ctrl-r
            bind ctrl-t
            bind alt-c
            for key in ctrl-v ctrl-d ctrl-o
                bind --user $key 2>/dev/null; and exit 2
            end
            printf 'TERM=%s' "$TERM"
        ''', interactive=True)
        self.assertIn('_fzf_search_history', result.stdout)
        self.assertIn('bind ctrl-t _fzf_search_directory', result.stdout)
        self.assertIn('bind alt-c fzf_cd_directory', result.stdout)
        self.assertIn('TERM=screen-256color', result.stdout)
        self.assertFalse(self.marker.exists())
        self.assertNotIn('Unknown command', result.stderr)

    def test_fzf_preview_in_noninteractive_fish_child(self):
        self.render_integrations(['starship', 'bat'])
        (self.bin / 'zoxide').unlink()
        (self.bin / 'fzf').symlink_to(self.bin / 'sudo')
        (self.bin / 'eza').symlink_to(self.bin / 'sudo')
        for key in ('fzf_preview_file_cmd', 'fzf_preview_dir_cmd'):
            self.env.pop(key, None)
        (self.root / 'sample file.txt').write_text('preview works\n')
        (self.root / 'sample.txt').write_text('git preview works\n')
        # Just like fzf, start a separate fish -c with the deployed config.
        result = self.run_shell('fish', """
            source "$XDG_CONFIG_HOME/fish/config.fish"
            cd "$HOME"
            set -l child (status fish-path)
            $child -c '
                set -q _fzf_search_vars_command; and exit 1
                test "$fzf_preview_file_cmd" = "head -n 500 --"; or exit 2
                string match -q "eza *" -- "$fzf_preview_dir_cmd"; or exit 3
                _fzf_preview_file "sample file.txt"; or exit 4
                _fzf_preview_changed_file "?? sample.txt"
            '
        """, interactive=True)
        self.assertIn('preview works', result.stdout)
        self.assertIn('Untracked', result.stdout)
        self.assertIn('git preview works', result.stdout)
        self.assertNotIn('Unknown command', result.stderr)
        self.assertFalse(self.marker.exists())

    @unittest.skipUnless(shutil.which('bat'), 'requires bat')
    def test_rex_cat_uses_pulse_for_code_markdown_and_gutter(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        (self.bin / 'bat').symlink_to(shutil.which('bat'))
        for name in list(self.env):
            if name.startswith('BAT_') or name in ('NO_COLOR', 'COLORTERM'):
                self.env.pop(name)
        self.env.update(TERM='xterm-rex', XDG_CONFIG_HOME=str(self.root / '.config'), DOTFILES_SKIP_PDFJS='1')
        subprocess.run([shutil.which('chezmoi'), '--source', str(REPO), '--no-tty', 'apply', '--include=dirs,files',
                        str(self.root / '.config/bat')], cwd=self.root, env=self.env, check=True)
        subprocess.run(['bat', 'cache', '--build'], cwd=self.root, env=self.env, check=True, capture_output=True)
        sample = self.root / 'sample file.py'
        sample.write_text('return 42\n')
        readme = self.root / 'README.md'
        readme.write_text('# dotfiles\n\nUse `home/` with **Rex** and [docs](guide.md).\n\n'
                          '```python\ndef greet():\n    return 7\n```\n')
        args = ['--paging=never', '--color=always', '--decorations=always', '--style=numbers,grid',
                '--terminal-width=60']
        reference = subprocess.check_output(['bat', '--theme=Pulse', *args, sample, readme], text=True,
                                            env=dict(self.env, COLORTERM='truecolor'))
        palette = tomllib.loads((REPO / 'home/dot_config/starship.toml').read_text())['palettes']['pulse']

        def foreground(color):
            rgb = ';'.join(map(str, bytes.fromhex(palette[color][1:])))
            return f'\x1b[38;2;{rgb}m'

        self.assertIn(foreground('gutter'), reference.splitlines()[0])
        for color, token in [('gutter', '```'), ('branch', 'return'), ('signal', 'dotfiles'),
                             ('added', 'home/'), ('branch', 'Rex'), ('blue', 'docs'), ('muted', 'guide.md'),
                             ('branch', 'python'), ('blue', 'greet'), ('warm', '7')]:
            self.assertIn(foreground(color) + token, reference)
        self.assertNotIn('\x1b[38;5;238m', reference)
        # Zsh expands aliases when it parses a command, after startup has completed.
        (self.root / 'show').write_text(f'cat {" ".join(args)} "$HOME/sample file.py" "$HOME/README.md"\n')
        for shell, startup in (('fish', '$HOME/config/fish/config.fish'), ('zsh', '$ZDOTDIR/.zshrc')):
            with self.subTest(shell=shell):
                command = f'source "{startup}"; source "$HOME/show"'
                result = self.run_shell(shell, command, interactive=True)
                self.assertEqual(result.stdout, reference)
                self.assertEqual(result.stderr, '')

    def test_shell_integrations_obey_opt_out_even_with_commands_installed(self):
        for name in ('bat', 'eza', 'fzf', 'nvim'):
            (self.bin / name).symlink_to(self.bin / 'sudo')
        (self.bin / 'zoxide').unlink()
        self.render_integrations(['git', 'bat', 'eza', 'starship', 'nvim', 'claude'])
        self.env.pop('fzf_preview_file_cmd', None)
        self.env.pop('fzf_preview_dir_cmd', None)
        self.run_shell('fish', '''
            source "$XDG_CONFIG_HOME/fish/config.fish"
            source "$XDG_CONFIG_HOME/fish/functions/fish_user_key_bindings.fish"
            fish_user_key_bindings
            for key in ctrl-alt-l ctrl-alt-s
                bind --user $key 2>/dev/null; and exit 1
            end
            for name in g gst ga gd grt cat vim c
                functions -q $name; and exit 2
            end
            functions ls | string match -q '*eza*'; and exit 3
            set -q fzf_preview_dir_cmd; and exit 4
            test "$fzf_preview_file_cmd" = 'head -n 500 --'
        ''', interactive=True)
        self.run_shell('zsh', '''
            source "$ZDOTDIR/.zshrc"
            for name in g gst ga gd grt cat vim c ls; do
                (( $+aliases[$name] || $+functions[$name] )) && exit 1
            done
            [[ " $plugins " != *" git "* && " $plugins " != *" web-search "* ]]
        ''', interactive=True)
        self.assertFalse(self.marker.exists())

    @unittest.skipUnless(shutil.which('zsh'), 'requires zsh')
    def test_zsh_login_and_interactive_paths_and_rex_prompt(self):
        self.env.pop('ZDOTDIR', None)
        for key in ('FZF_DEFAULT_OPTS', 'FZF_DEFAULT_OPTS_FILE', 'NO_COLOR',
                    'TERM_PROGRAM', 'SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY'):
            self.env.pop(key, None)
        self.env.update(REX_BLOCK='test', COLORTERM='inherited', LANG='C.UTF-8', LC_CTYPE='C.UTF-8',
                        PULSE_HOST='◆', PULSE_REX_REMOTE='0')
        (self.zsh.parent / 'starship').mkdir(exist_ok=True)
        shutil.copyfile(REPO / 'home/dot_config/starship/rex-remote.sh', self.zsh.parent / 'starship/rex-remote.sh')
        (self.zsh / 'homebrew.zsh').write_text('path=("$HOME/brew" $path)\n')
        (self.bin / 'starship').write_text('#!/bin/sh\nexit 0\n')
        (self.bin / 'zoxide').unlink()
        script = '''
            [[ $path[1] == "$HOME/bin" && $path[2] == "$HOME/brew" ]] || exit 1
            [[ $COLORTERM == inherited && -z $PULSE_HOST ]] || exit 2
            [[ $FZF_DEFAULT_OPTS == *--color=* ]] || exit 3
            [[ $aliases[gst] == "git status" && $aliases[gd] == "git diff" ]] || exit 4
            print -r -- "$PATH"
        '''
        paths = [subprocess.check_output(['zsh', flags, script], env=self.env, text=True, cwd=self.root)
                 for flags in ('-dic', '-dlic')]
        self.assertEqual(*paths)
        for settings in ({'PULSE_REX_REMOTE': '1'}, {'SSH_CLIENT': 'test'}):
            result = subprocess.check_output(['zsh', '-dic', 'print -r -- "$PULSE_HOST"'],
                                             env=dict(self.env, **settings), text=True, cwd=self.root)
            self.assertEqual(result.strip(), '◆')

    def test_fish_shortcuts_without_zsh(self):
        # Even when a plugin checkout exists, Fish must never call Zsh.
        (self.root / '.oh-my-zsh').mkdir()
        (self.root / '.oh-my-zsh/oh-my-zsh.sh').touch()
        (self.bin / 'zsh').symlink_to(self.bin / 'sudo')
        self.env.update(TERM='xterm-256color')
        for name in ('git', 'starship', 'zoxide'):
            (self.bin / name).unlink()
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(self.root)], check=True)
        argument = 'spaced ; $(echo literal) [file]'
        (self.root / argument).touch()
        self.env['ARGUMENT'] = argument
        archive = self.root / 'sample.txt.gz'
        archive.write_bytes(gzip.compress(b'archive contents'))
        result = self.run_shell('fish', '''
            set -p fish_function_path "$XDG_CONFIG_HOME/fish/functions"
            source "$XDG_CONFIG_HOME/fish/config.fish"
            function fish_clipboard_copy
                command cat > "$HOME/clipboard"
            end
            cd "$HOME/config"; grt; and test "$PWD" = "$HOME"; or exit 1
            ga -- "$ARGUMENT"; and git ls-files --error-unmatch -- "$ARGUMENT"; or exit 2
            mkcd "$HOME/picked directory"; and test "$PWD" = "$HOME/picked directory"; or exit 3
            copypath "$ARGUMENT"; or exit 4
            x "$HOME/sample.txt.gz"; or exit 6
            functions -q omz; and exit 7
            functions -q omz_run; and exit 8
            gst --short; or exit 9
            for name in bass gca! gtl gccd web_search git_main_branch google lsa d 1
                functions -q $name; and exit 10
            end
            functions -q g gst ga gd grt copyfile
        ''', interactive=True)
        self.assertEqual((self.root / 'picked directory/sample.txt').read_bytes(), b'archive contents')
        self.assertIn(argument, result.stdout)
        self.assertEqual((self.root / 'clipboard').read_text(), str(self.root / 'picked directory' / argument))
        self.assertFalse(self.marker.exists(), result.stderr)

    @unittest.skipUnless(shutil.which('zsh'), 'requires zsh')
    def test_zsh_native_startup_and_local_overrides(self):
        # No pre-set ZDOTDIR or explicit source. -d skips system-wide startup files.
        env = self.env.copy()
        env.pop('ZDOTDIR')
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        (self.zsh / 'homebrew.zsh').write_text('(( ++brew_count ))\n')
        (self.root / '.zshrc.local').write_text('export EDITOR=legacy\n')
        (self.zsh / 'local.zsh').write_text('export EDITOR=local\n')

        def run(flags):
            return subprocess.check_output(
                ['zsh', flags, 'print -r -- "$ZDOTDIR|${brew_count:-0}|${EDITOR:-unset}|${+functions[cm]}"'],
                cwd=self.root, env=env, text=True, timeout=10).strip()

        env.pop('EDITOR', None)
        self.assertEqual(run('-dc'), f'{self.zsh}|0|unset|0')
        self.assertEqual(run('-dlc'), f'{self.zsh}|1|unset|0')
        for flags in ('-dic', '-dlic'):
            self.assertEqual(run(flags), f'{self.zsh}|1|local|1')
        (self.zsh / 'local.zsh').unlink()
        self.assertEqual(run('-dic'), f'{self.zsh}|1|legacy|1')
        self.assertFalse(self.marker.exists())

    def test_zsh_new_omz_uses_data_and_state_directories(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        omz = self.root / 'data/oh-my-zsh'
        omz.mkdir(parents=True)
        (omz / 'oh-my-zsh.sh').write_text('print -r -- "$ZSH|$HISTFILE|$ZSH_COMPDUMP"\n')
        result = self.run_shell('zsh', 'source "$ZDOTDIR/.zshrc"', interactive=True)
        self.assertTrue(result.stdout.startswith(
            f'{omz}|{self.root}/state/zsh/history|{self.root}/cache/oh-my-zsh/.zcompdump-'), result.stdout)
        self.assertTrue((self.root / 'state/zsh').is_dir())
        self.assertFalse((self.root / '.oh-my-zsh').exists())

    def test_zsh_without_omz_starts_offline(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        result = self.run_shell('zsh', 'source "$ZDOTDIR/.zshrc"; printf "%s" "$TERM"', interactive=True)
        self.assertEqual(result.stdout, 'screen-256color')
        self.assertFalse(self.marker.exists())
        self.assertFalse((self.root / '.oh-my-zsh').exists())

    def test_zsh_highlighting_loads_after_navigation_and_prompt_widgets(self):
        for name, variable in (('zoxide', 'NAV_WIDGET_READY'), ('starship', 'PROMPT_WIDGET_READY')):
            stub = self.bin / name
            stub.write_text(f'#!/bin/sh\nprintf "typeset -g {variable}=1\\n"\n')
            stub.chmod(0o755)
        plugin = self.root / '.oh-my-zsh/custom/plugins/zsh-syntax-highlighting'
        plugin.mkdir(parents=True)
        (plugin / 'zsh-syntax-highlighting.zsh').write_text(
            '[[ $NAV_WIDGET_READY == 1 && $PROMPT_WIDGET_READY == 1 ]] || return 92\n'
            'print -r -- ready > "$DOTFILES_TEST_MARKER"\n')
        self.run_shell('zsh', 'source "$ZDOTDIR/.zshrc"', interactive=True)
        self.assertEqual(self.marker.read_text(), 'ready\n')
