"""Shell startup, cursor handling and machine overrides."""
import json
import os
import shutil
import subprocess
import unittest
from unittest.mock import patch

if __package__:
    from .shell_fixture import REPO, ShellFixture
else:
    from shell_fixture import REPO, ShellFixture


class ShellTests(ShellFixture):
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
