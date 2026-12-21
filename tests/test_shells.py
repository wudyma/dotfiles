"""Offline smoke tests for shell startup and vendored plugin integrity."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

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

    def test_default_neovim_lockfile_is_local(self):
        result = subprocess.run(
            ['git', 'check-ignore', '--no-index', 'home/dot_config/nvim/nvim-pack-lock.json'],
            cwd=REPO, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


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
            if src.is_file() and src.name != 'local.zsh':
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
            for func in _fzf_search_directory _fzf_search_git_log _fzf_search_git_status _fzf_search_history _fzf_search_processes _fzf_search_variables bass
                functions -q $func; or exit 1
            end
            source "$XDG_CONFIG_HOME/fish/config.fish"
            bind ctrl-r
            bind ctrl-o
            bind ctrl-t
            printf 'TERM=%s' "$TERM"
        ''', interactive=True)
        self.assertIn('_fzf_search_history', result.stdout)
        for key in ('ctrl-o', 'ctrl-t'):
            self.assertIn(f'bind {key} _fzf_search_directory', result.stdout)
        self.assertIn('TERM=screen-256color', result.stdout)
        self.assertFalse(self.marker.exists())
        self.assertNotIn('Unknown command', result.stderr)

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
        browser = self.bin / 'xdg-open'
        browser.write_text('#!/bin/sh\nprintf "%s" "$1" > "$HOME/url"\n')
        browser.chmod(0o755)
        self.env.update(BROWSER=str(browser))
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
            google 'two words'; or exit 5
            x "$HOME/sample.txt.gz"; or exit 6
            functions -q omz; and exit 7
            functions -q omz_run; and exit 8
            gst --short; or exit 9
            test (git_main_branch) = main; or exit 10
            functions -q gst gca! gtl gccd copyfile web_search
        ''', interactive=True)
        self.assertEqual((self.root / 'picked directory/sample.txt').read_bytes(), b'archive contents')
        self.assertIn(argument, result.stdout)
        self.assertEqual((self.root / 'clipboard').read_text(), str(self.root / 'picked directory' / argument))
        self.assertEqual((self.root / 'url').read_text(), 'https://www.google.com/search?q=two+words')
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
