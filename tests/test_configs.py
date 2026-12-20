"""Parse application configs and load code without plugins or network access."""
import base64
import json
import os
import plistlib
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import tomllib
import unittest

REPO = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_toml_configs(self):
        for path in (REPO / 'home/dot_config').rglob('*.toml'):
            with self.subTest(path=str(path.relative_to(REPO))):
                with path.open('rb') as stream:
                    tomllib.load(stream)

    def test_json_configs(self):
        # Zed intentionally uses JSON with comments and trailing commas.
        paths = [REPO / 'home/private_dot_claude/settings.json',
                 REPO / 'install/packages/winget.json',
                 REPO / 'home/dot_config/fish/vendor/manifest.json']
        for path in paths:
            with self.subTest(path=str(path.relative_to(REPO))):
                json.loads(path.read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('chezmoi'), 'chezmoi is not installed')
    def test_windows_pulse_deployment(self):
        with tempfile.TemporaryDirectory(prefix='windows pulse ') as temporary:
            home = Path(temporary)
            env = dict(os.environ, HOME=temporary, USERPROFILE=temporary,
                       XDG_CONFIG_HOME=str(home / '.config'), XDG_CACHE_HOME=str(home / 'cache'),
                       DOTFILES_SKIP_PDFJS='1')

            def chezmoi(*args, disabled=()):
                data = json.dumps({'chezmoi': {'os': 'windows'}, 'disabledTools': disabled})
                return subprocess.run(['chezmoi', '--source', str(REPO), '--destination', temporary,
                                       '--no-tty', '--override-data', data, *args], cwd=home, env=env,
                                      capture_output=True, text=True, timeout=20, check=True).stdout

            chezmoi('apply', '--include=dirs,files')
            for name in ('Pulse', 'Colors', 'Path', 'KeyBindings', 'Shortcuts', 'Microsoft.PowerShell_profile'):
                self.assertTrue((home / 'Documents/PowerShell' / (name + '.ps1')).is_file())
            if shutil.which('bat'):
                scripts = chezmoi('diff', '--include=scripts', '--no-pager')
                self.assertIn('.chezmoiscripts/bat.cmd', scripts)
                self.assertIn('@bat.exe cache --build', scripts)
                self.assertIn('@exit /b %errorlevel%', scripts)
                self.assertNotIn('bat.ps1', scripts)
                self.assertNotIn('bat.cmd', chezmoi('diff', '--include=scripts', '--no-pager', disabled=['bat']))
            self.assertTrue((home / '.claude/CLAUDE.md').is_file())
            self.assertFalse((home / '.claude/settings.json').exists())
            self.assertFalse((home / '.config/fish').exists())
            terminal, = home.glob('AppData/Local/Packages/*/LocalState/settings.json')
            settings = json.loads(terminal.read_text(encoding='utf-8'))
            self.assertEqual(settings['profiles']['defaults']['cursorShape'], 'bar')
            self.assertEqual({x['keys'] for x in settings['keybindings'] if x['id'] == 'unbound'},
                             {'ctrl+c', 'ctrl+v'})
            base = tomllib.loads((home / '.config/starship.toml').read_text(encoding='utf-8'))
            palette = base['palettes']['pulse']
            self.assertEqual(settings['profiles']['defaults']['colorScheme'], 'Pulse')
            scheme, = [item for item in settings['schemes'] if item['name'] == 'Pulse']
            themes = home / '.config/rex/themes'
            iterm = (themes / 'Pulse.itermcolors').read_bytes()
            page = (themes / 'Pulse.html').read_text(encoding='utf-8')
            self.assertIn('base64,' + base64.b64encode(iterm).decode(), page)
            self.assertIn('Merino Dark', page)
            rex = plistlib.loads(iterm)
            merino = ('484F58 FF7B72 3FB950 D29922 58A6FF BC8CFF 39C5CF B1BAC4 '
                      '6E7681 FFA198 56D364 E3B341 79C0FF D2A8FF 56D4DD FFFFFF').split()
            roaming = home / 'AppData/Roaming'
            zed = json.loads((roaming / 'Zed/themes/Pulse.json').read_text())['themes'][0]['style']
            for i, color in enumerate(('black', 'red', 'green', 'yellow', 'blue', 'purple', 'cyan', 'white')):
                for offset, key in ((0, color), (8, 'bright' + color.title())):
                    rgb = rex[f'Ansi {i + offset} Color']
                    value = '#' + ''.join(f'{round(rgb[c + " Component"] * 255):02X}' for c in ('Red', 'Green', 'Blue'))
                    self.assertEqual(value, '#' + merino[i + offset])
                    self.assertEqual(scheme[key], value)
                    ansi = ('bright_' if offset else '') + color.replace('purple', 'magenta')
                    self.assertEqual(zed['terminal.ansi.' + ansi], value)
            self.assertEqual(scheme['cursorColor'], palette['signal'])
            self.assertEqual(zed['syntax']['keyword']['color'], palette['branch'])
            self.assertEqual(zed['editor.active_line_number'], palette['path'])
            self.assertEqual(zed['editor.active_line.background'], '#151C25')
            self.assertEqual(zed['border'], '#36495C')
            self.assertEqual(scheme['selectionBackground'], '#1C354B')
            syntax = (roaming / 'bat/themes/Pulse.tmTheme').read_bytes()
            self.assertEqual(plistlib.loads(syntax)['name'], 'Pulse')
            self.assertEqual(syntax, (home / '.codex/themes/Pulse.tmTheme').read_bytes())
            self.assertEqual(syntax, (roaming / 'yazi/config/Pulse.tmTheme').read_bytes())
            yazi = tomllib.loads((roaming / 'yazi/config/theme.toml').read_text())
            self.assertEqual(yazi['mgr']['syntect_theme'], '~/AppData/Roaming/yazi/config/Pulse.tmTheme')
            claude = json.loads((home / '.claude/themes/pulse.json').read_text())['overrides']
            self.assertEqual(claude['diffAddedWord'], palette['plus_word'])
            self.assertEqual(claude['diffRemovedWord'], palette['minus_word'])
            self.assertEqual(claude['diffAdded'], '#11251F')
            self.assertEqual(claude['diffRemoved'], '#281B24')
            self.assertEqual(claude['permission'], palette['warm'])
            self.assertEqual(yazi['indicator']['current']['bg'], palette['selection'])
            self.assertEqual(yazi['mode']['normal_main']['fg'], palette['signal'])
            tabs = yazi['tabs']
            self.assertEqual(tabs['active']['fg'], palette['path'])
            self.assertEqual(tabs['active']['bg'], palette['selection'])
            self.assertNotIn('bg', tabs['inactive'])
            self.assertEqual(tabs['sep_inner'], {'open': '', 'close': ''})
            self.assertEqual(tabs['sep_outer'], {'open': '', 'close': ''})
            colors = (home / 'Documents/PowerShell/Colors.ps1').read_text()
            self.assertIn("Command = '" + palette['added'] + "'", colors)
            self.assertIn("bg+:" + palette['selection'], colors)
            for name in ('pulse-session', 'pulse-narrow'):
                config = home / '.config/starship' / (name + '.toml')
                layout = tomllib.loads(config.read_text(encoding='utf-8'))
                self.assertEqual(layout['palettes'], base['palettes'])
                self.assertNotIn('$cmd_duration', layout['format'])
                self.assertIn('$python$conda', layout['format'])
                self.assertNotIn('right_format', layout)
            managed = chezmoi('managed', disabled=['powershell', 'starship', 'windows-terminal', 'codex', 'rex'])
            for name in ('Pulse.ps1', 'pulse-session.toml', 'WindowsTerminal_', '.codex', '.config/rex'):
                self.assertNotIn(name, managed)

    @unittest.skipUnless(shutil.which('chezmoi'), 'chezmoi is not installed')
    def test_pulse_without_starship_or_bat(self):
        with tempfile.TemporaryDirectory(prefix='pulse minimal ') as temporary:
            root = Path(temporary)
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=str(root / '.config'),
                       XDG_CACHE_HOME=str(root / 'cache'), DOTFILES_SKIP_PDFJS='1')
            for name in ('NO_COLOR', 'FZF_DEFAULT_OPTS', 'FZF_DEFAULT_OPTS_FILE'):
                env.pop(name, None)
            subprocess.run(['chezmoi', '--source', str(REPO), '--destination', temporary, '--no-tty',
                            '--override-data', '{"chezmoi":{"os":"linux"},"disabledTools":["starship","bat"]}',
                            'apply', '--include=dirs,files'], cwd=root, env=env, check=True)
            config = root / '.config'
            self.assertFalse((config / 'bat').exists())
            self.assertFalse((config / 'starship.toml').exists())
            self.assertTrue((config / 'yazi/Pulse.tmTheme').is_file())
            if shutil.which('delta'):
                self.assertIn('syntax-theme = TwoDark', (root / '.gitconfig.delta').read_text())
            if shutil.which('fish') and shutil.which('fzf'):
                script = """
                    source ~/.config/fish/colors.fish
                    test "$fish_color_command" = 95D9B4; or exit 1
                    string match -q '*--layout=reverse*bg+:#1C354B*hl:#B6DCFA,hl+:#60E1EE:bold*border:#36495C*' -- "$FZF_DEFAULT_OPTS"; or exit 2
                    echo auth.ts | fzf --filter auth; or exit 3
                    set -gx FZF_DEFAULT_OPTS --no-sort
                    source ~/.config/fish/colors.fish
                    test "$FZF_DEFAULT_OPTS" = --no-sort
                """
                subprocess.run(['fish', '--no-config', '-c', script], env=env, cwd=root,
                               capture_output=True, check=True, timeout=10)

    @unittest.skipUnless(shutil.which('nvim') and shutil.which('chezmoi'), 'requires nvim and chezmoi')
    def test_pulse_neovim_highlights_and_tabs(self):
        with tempfile.TemporaryDirectory(prefix='pulse tabs ') as temporary:
            root = Path(temporary)
            config = root / '.config'
            config.mkdir()
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=str(config), DOTFILES_SKIP_PDFJS='1',
                       XDG_CACHE_HOME=str(root / 'cache'), XDG_STATE_HOME=str(root / 'state'),
                       XDG_DATA_HOME=str(root / 'share'))
            subprocess.run(['chezmoi', '--source', str(REPO), '--no-tty', 'apply', '--include=dirs,files',
                            str(config / 'nvim')], cwd=root, env=env, check=True)
            subprocess.run(['nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n', '-l',
                            str(REPO / 'tests/pulse.lua')], env=env, cwd=root, check=True, timeout=10)

    def test_git_attributes_for_windows_scripts(self):
        paths = ('example.cmd', 'example.CMD', 'example.bat', 'example.BAT', 'example.sh')
        result = subprocess.run(['git', 'check-attr', 'eol', '--', *paths], cwd=REPO,
                                capture_output=True, text=True, check=True)
        endings = [line.rsplit(': ', 1)[1] for line in result.stdout.splitlines()]
        self.assertEqual(endings, ['crlf', 'crlf', 'crlf', 'crlf', 'lf'])

    @unittest.skipUnless(shutil.which('oxfmt'), 'oxfmt is not installed')
    def test_zed_jsonc_syntax_and_format(self):
        result = subprocess.run(['oxfmt', '--check', 'home/dot_config/zed/settings.json'], cwd=REPO,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(all(shutil.which(c) for c in ('bat', 'eza', 'chezmoi')), 'bat/eza/chezmoi required')
    def test_bat_and_eza_without_user_theme_cache(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-cli-') as temporary:
            root = Path(temporary)
            sample = root / 'sample.txt'
            (root / '.config').mkdir()
            sample.write_text('example\n')
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=str(root / '.config'),
                       XDG_CACHE_HOME=str(root / 'cache'),
                       BAT_CONFIG_PATH=str(REPO / 'home/dot_config/bat/config'),
                       EZA_CONFIG_DIR=str(root / '.config/eza'), DOTFILES_SKIP_PDFJS='1')
            subprocess.run(['chezmoi', '--source', str(REPO), '--no-tty', 'apply', '--include=dirs,files',
                            str(root / '.config/eza')], env=env, cwd=root, check=True)
            for command in (
                ['bat', '--paging=never', '--color=never', str(sample)],
                ['eza', '--color=never', '--icons=auto', str(root)],
            ):
                with self.subTest(tool=command[0]):
                    result = subprocess.run(command, env=env, capture_output=True,
                                            text=True, timeout=20)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, '')
                    self.assertNotIn('\x1b[', result.stdout)

    @unittest.skipUnless(shutil.which('starship'), 'Starship is not installed')
    def test_prompt_for_remote_detached_head_and_merge(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-prompt-') as temporary:
            root = Path(temporary)
            env = dict(os.environ, HOME=temporary, XDG_CACHE_HOME=str(root / 'cache'),
                       STARSHIP_CONFIG=str(REPO / 'home/dot_config/starship.toml'),
                       GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1',
                       SSH_CONNECTION='127.0.0.1 12345 127.0.0.1 22', TERM='xterm-256color')
            env.pop('PULSE_HOST', None)

            def run(*command):
                return subprocess.run(command, cwd=root, env=env, capture_output=True,
                                      text=True, timeout=20, check=True)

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
                       TERM_PROGRAM='rex', VIRTUAL_ENV='/example/py312', DOTFILES_SKIP_PDFJS='1')
            for name in ('SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY', 'STARSHIP_CONFIG',
                         'PULSE_HOST', 'PULSE_GAP', 'STARSHIP_CACHE'):
                env.pop(name, None)
            subprocess.run(['chezmoi', '--source', str(REPO), '--no-tty', 'apply',
                            str(config / 'starship.toml'), str(config / 'starship/pulse-narrow.toml'),
                            str(config / 'fish/colors.fish'), str(config / 'fish/pulse.fish')], env=env, cwd=root, check=True)

            def render(command, cols=96, lines=24, platform='Linux'):
                script = r'''
                    set -l platform $argv[1]
                    starship init fish | source
                    source "$__fish_config_dir/colors.fish"
                    source "$__fish_config_dir/pulse.fish"
                    set -g COLUMNS $argv[2]
                    set -g LINES $argv[3]
                    set -g CMD_DURATION 12500
                    emit fish_postexec "$argv[4]"
                    false
                    fish_prompt
                    echo LEFT_END
                    fish_right_prompt
                    echo RIGHT_END
                    fish_prompt --final-rendering
                    test "$CMD_DURATION" = 12500; and not set -q STARSHIP_CONFIG
                '''
                result = subprocess.run(['fish', '--no-config', '-i', '-c', script, platform,
                                         str(cols), str(lines), command], env=env, cwd=root,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, '')
                plain = re.sub(r'\x1b\[[0-9;]*[mJ]', '', result.stdout)
                left, rest = plain.split('LEFT_END\n')
                right, history = rest.split('RIGHT_END\n')
                return left, right, history

            host = '@' + socket.gethostname().split('.')[0]
            left, _, history = render('codex exec test')
            self.assertTrue(left.startswith('\n◆  ' + host), left)
            self.assertIn('py312  12s  ×1\n╰❯ ', left)
            self.assertEqual(history, host + ' ~ › ')
            for command in ('nvim app.py', 'codex', 'claude', 'cmg'):
                left, _, _ = render(command, platform='Darwin')
                self.assertTrue(left.startswith('◇  ~'), left)
                self.assertNotIn('12s', left)
                self.assertNotIn(host, left)
            left, right, _ = render('uv run pytest', cols=48, lines=18)
            self.assertTrue(left.startswith('◆'), left)
            self.assertNotIn('py312', left)
            self.assertIn('py312', right)
            self.assertIn('×1\n╰❯ ', left)

    @unittest.skipUnless(shutil.which('nvim'), 'Neovim is not installed')
    def test_neovim_clipboard_selection(self):
        options = REPO / 'home/dot_config/nvim/lua/wudyma/config/options.lua'
        with tempfile.TemporaryDirectory(prefix='dotfiles-clipboard-') as root:
            env = dict(os.environ, HOME=root, XDG_CONFIG_HOME=root, XDG_DATA_HOME=root,
                       XDG_STATE_HOME=root, XDG_CACHE_HOME=root, OPTIONS_PATH=str(options))
            for name in ('TERM_PROGRAM', 'REX_BLOCK', 'NVIM_REX_CLIPBOARD', 'SSH_TTY',
                         'SSH_CONNECTION', 'PROVIDER_OVERRIDE'):
                env.pop(name, None)
            for session, expected in (
                ({}, 'auto'),
                ({'TERM_PROGRAM': 'rex'}, 'osc52' if sys.platform == 'linux' else 'auto'),
                ({'REX_BLOCK': '1', 'NVIM_REX_CLIPBOARD': 'osc52'}, 'osc52'),
                ({'TERM_PROGRAM': 'Windows_Terminal'}, 'auto'),
                ({'SSH_TTY': '/dev/pts/1'}, 'osc52'),
                ({'SSH_CONNECTION': '192.0.2.1 12345 192.0.2.2 22'}, 'osc52'),
                ({'SSH_TTY': '/dev/pts/1', 'PROVIDER_OVERRIDE': 'tmux'}, 'tmux'),
            ):
                with self.subTest(session=session):
                    result = subprocess.run([
                        'nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n',
                        '-c', 'lua vim.g.clipboard = vim.env.PROVIDER_OVERRIDE; '
                              'dofile(vim.env.OPTIONS_PATH); '
                              'assert((vim.g.clipboard or "auto") == vim.env.EXPECTED, "clipboard provider"); '
                              'assert(vim.tbl_contains(vim.opt.clipboard:get(), "unnamedplus"), "unnamedplus"); '
                              'if vim.g.clipboard == "osc52" then '
                              'assert(vim.fn["provider#clipboard#Executable"]() == "OSC 52") end',
                        '-c', 'if !empty(v:errmsg) | cquit 1 | endif', '-c', 'qa!',
                    ], env=dict(env, EXPECTED=expected, **session), capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which('nvim'), 'Neovim is not installed')
    def test_neovim_lua_syntax_and_options(self):
        with tempfile.TemporaryDirectory(prefix='dotfiles-nvim-') as temporary:
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=temporary,
                       XDG_DATA_HOME=temporary, XDG_STATE_HOME=temporary,
                       XDG_CACHE_HOME=temporary, DOTFILES_LUA_ROOT=str(REPO / 'home/dot_config/nvim'))
            result = subprocess.run(
                ['nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n',
                 '-c', 'lua for _, p in ipairs(vim.fn.glob(vim.env.DOTFILES_LUA_ROOT '
                 '.. "/**/*.lua", false, true)) do local ok, err = loadfile(p); '
                 'if not ok then io.stderr:write(err); vim.cmd("cquit 1") end end',
                 '-c', 'lua dofile(vim.env.DOTFILES_LUA_ROOT .. "/lua/wudyma/config/options.lua")',
                 '-c', 'if !empty(v:errmsg) | cquit 1 | endif',
                 '-c', 'qa!'], env=env, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
