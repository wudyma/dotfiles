"""Parse application configs and load code without plugins or network access."""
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
import unicodedata
import unittest

REPO = Path(__file__).resolve().parents[1]


class ConfigTests(unittest.TestCase):
    def test_toml_configs(self):
        for path in (REPO / 'home/dot_config').rglob('*.toml'):
            with self.subTest(path=str(path.relative_to(REPO))):
                with path.open('rb') as stream:
                    tomllib.load(stream)

    def test_json_configs(self):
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
            for name in ('Pulse', 'Colors', 'Path', 'KeyBindings', 'Shortcuts', 'Integrations', 'Microsoft.PowerShell_profile'):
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
            self.assertFalse((home / '.zshenv').exists())
            self.assertFalse((home / '.config/zsh').exists())
            self.assertTrue((home / '.config/ghq/pick.ps1').is_file())
            self.assertFalse((home / '.config/ghq/pick').exists())
            terminal, = home.glob('AppData/Local/Packages/*/LocalState/settings.json')
            settings = json.loads(terminal.read_text(encoding='utf-8'))
            self.assertEqual(settings['profiles']['defaults']['cursorShape'], 'bar')
            self.assertEqual(settings['profiles']['defaults']['font'],
                             {'face': 'Maple Mono NF CN', 'size': 14, 'weight': 400, 'cellHeight': '1.43'})
            self.assertEqual(settings['profiles']['defaults']['opacity'], 95)
            self.assertEqual(settings['profiles']['defaults']['intenseTextStyle'], 'bold')
            self.assertEqual({x['keys'] for x in settings['keybindings'] if x['id'] == 'unbound'},
                             {'ctrl+c', 'ctrl+v'})
            base = tomllib.loads((home / '.config/starship.toml').read_text(encoding='utf-8'))
            palette = base['palettes']['pulse']
            self.assertEqual(settings['profiles']['defaults']['colorScheme'], 'Pulse')
            scheme, = [item for item in settings['schemes'] if item['name'] == 'Pulse']
            merino = ('484F58 FF7B72 3FB950 D29922 58A6FF BC8CFF 39C5CF B1BAC4 '
                      '6E7681 FFA198 56D364 E3B341 79C0FF D2A8FF 56D4DD FFFFFF').split()
            roaming = home / 'AppData/Roaming'
            for i, color in enumerate(('black', 'red', 'green', 'yellow', 'blue', 'purple', 'cyan', 'white')):
                for offset, key in ((0, color), (8, 'bright' + color.title())):
                    self.assertEqual(scheme[key], '#' + merino[i + offset])
            self.assertEqual(scheme['cursorColor'], palette['signal'])
            self.assertEqual(scheme['selectionBackground'], '#1C354B')
            syntax = (roaming / 'bat/themes/Pulse.tmTheme').read_bytes()
            codex = plistlib.loads((home / '.codex/themes/Pulse.tmTheme').read_bytes())
            editor = codex['settings'][0]['settings']
            self.assertEqual(codex['name'], 'Pulse')
            self.assertEqual(editor['gutterForeground'], palette['gutter'])
            self.assertEqual(syntax, (home / '.codex/themes/Pulse.tmTheme').read_bytes())
            self.assertEqual(syntax, (roaming / 'yazi/config/Pulse.tmTheme').read_bytes())
            yazi = tomllib.loads((roaming / 'yazi/config/theme.toml').read_text())
            self.assertEqual(yazi['mgr']['syntect_theme'], '~/AppData/Roaming/yazi/config/Pulse.tmTheme')
            claude = json.loads((home / '.claude/themes/pulse.json').read_text())['overrides']
            self.assertTrue((home / '.claude/statusline.jq').is_file())
            self.assertEqual(claude['claude'], editor['caret'])
            self.assertEqual(claude['rate_limit_fill'], palette['signal'])
            self.assertEqual(claude['briefLabelYou'], palette['path'])
            self.assertTrue(set(claude.values()) <= set(palette.values()))
            self.assertEqual(claude['diffAddedWord'], palette['plus_word'])
            self.assertEqual(claude['diffRemovedWord'], palette['minus_word'])
            self.assertEqual(claude['diffAdded'], '#11251F')
            self.assertEqual(claude['diffRemoved'], '#281B24')
            self.assertEqual(claude['permission'], palette['warm'])
            pi = json.loads((home / '.pi/agent/themes/Pulse.json').read_text())
            self.assertEqual((pi['name'], pi['appearance']), ('Pulse', 'dark'))
            self.assertEqual(pi['vars'], palette)
            colors = {key: palette[value] for key, value in pi['colors'].items()}
            self.assertEqual(colors['accent'], claude['claude'])
            self.assertEqual(colors['userMessageBg'], claude['userMessageBackground'])
            self.assertEqual(colors['toolSuccessBg'], claude['diffAdded'])
            self.assertEqual(colors['toolErrorBg'], claude['diffRemoved'])
            self.assertEqual(colors['mdCode'], palette['added'])
            self.assertEqual(colors['syntaxKeyword'], palette['branch'])
            self.assertEqual(colors['syntaxFunction'], palette['blue'])
            self.assertEqual(colors['syntaxNumber'], palette['warm'])
            self.assertEqual({k: palette[v] for k, v in pi['export'].items()},
                             {'pageBg': palette['surface'], 'cardBg': palette['panel'], 'infoBg': palette['chip']})
            self.assertFalse((home / '.pi/agent/settings.json').exists())
            dsh = json.loads((home / '.dsh-tui/themes/pulse.json').read_text())
            self.assertEqual((dsh['name'], dsh['displayName'], dsh['base']), ('pulse', 'Pulse', 'dark'))
            theme = dsh['colors']
            self.assertTrue(set(theme.values()) <= set(palette.values()))
            self.assertEqual(theme['cursor'], editor['caret'])
            self.assertEqual(theme['userPromptLabel'], palette['path'])
            self.assertEqual(theme['subtle'], palette['comment'])
            self.assertEqual(theme['accent'], editor['caret'])
            self.assertEqual(theme['promptBorder'], editor['gutterForeground'])
            self.assertEqual(theme['selectionBg'], editor['selection'])
            self.assertEqual(theme['inputBackground'], editor['lineHighlight'])
            for key in ('text', 'toolNameMutate', 'toolNameExec'):
                self.assertEqual(theme[key], editor['foreground'], key)
            for key in ('permission', 'userMessageBackground', 'diffAdded', 'diffRemoved'):
                self.assertEqual(theme[key], claude[key], key)
            # Split diffs paint the changed word as text over the dimmed row.
            scopes = {scope: item['settings']['foreground'] for item in codex['settings'][1:]
                      for scope in item['scope'].split(', ')}
            for key, scope in [('diffAdded', 'markup.inserted'), ('diffRemoved', 'markup.deleted')]:
                self.assertEqual(theme[key + 'Word'], scopes[scope])
                self.assertEqual(theme[key + 'Dimmed'], theme[key])
            for token, scope in [('Comment', 'comment'), ('Keyword', 'keyword'), ('String', 'string'),
                                 ('Function', 'entity.name.function'), ('Type', 'entity.name.type'),
                                 ('Variable', 'variable'), ('Operator', 'keyword.operator'),
                                 ('Punctuation', 'punctuation'), ('Number', 'constant.numeric'),
                                 ('Constant', 'constant.other.symbol')]:
                self.assertEqual(theme['syntax' + token], scopes[scope], token)
            self.assertFalse((home / '.dsh-tui/theme.json').exists())
            self.assertEqual(json.loads((home / '.dsh-tui/settings.json').read_text()),
                             {'version': 1, 'values': {'pageMargin': 'none'}})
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
            for name in ('pulse-session', 'pulse-medium', 'pulse-medium-session', 'pulse-narrow'):
                config = home / '.config/starship' / (name + '.toml')
                layout = tomllib.loads(config.read_text(encoding='utf-8'))
                self.assertEqual(layout['palettes'], base['palettes'])
                self.assertEqual('$cmd_duration' in layout['format'], name == 'pulse-medium')
                modules = base['format'].split('$fill')[1].split('$cmd_duration')[0]
                self.assertIn(modules, layout['format'])
                self.assertIn('custom.py_version_windows', modules)
                self.assertNotIn('right_format', layout)
                if name.startswith('pulse-medium'):
                    self.assertIn('$fill', layout['format'])
                    self.assertEqual(layout['directory']['truncation_symbol'], '')
                    self.assertEqual(layout['git_branch']['truncation_length'], 12)
                    self.assertEqual(layout['git_branch']['format'], base['git_branch']['format'])
            managed = chezmoi('managed', disabled=['powershell', 'starship', 'windows-terminal',
                                                   'codex', 'pi', 'dsh-tui'])
            for name in ('Pulse.ps1', 'pulse-medium', 'pulse-session.toml', 'WindowsTerminal_',
                         '.codex', '.pi/agent', '.dsh-tui'):
                self.assertNotIn(name, managed)

            integrations = home / 'Documents/PowerShell/Integrations.ps1'
            self.assertIn('$dotfilesDisabled = @(\n)', integrations.read_text())
            self.assertIn('$env:NVIM_TERMDEFS = ', integrations.read_text())
            self.assertNotIn('`e[5 q', (integrations.parent / 'Pulse.ps1').read_text())
            off = ['eza', 'git', 'starship', 'nvim', 'claude', 'bat', 'fzf', 'zoxide']
            chezmoi('apply', '--include=dirs,files', disabled=off)
            self.assertCountEqual(re.findall(r"^    '([^']+)'$", integrations.read_text(), re.M), off)
            self.assertNotIn('NVIM_TERMDEFS', integrations.read_text())
            # Reconstruct the JSON written by cmd. A bare "echo" would append
            # "ECHO is off." and break the next read of the manifest.
            scripts = chezmoi('diff', '--include=scripts', '--no-pager', disabled=off)
            lines = [line[6:] for line in scripts.splitlines() if line.startswith('+echo ')]
            self.assertNotIn('', lines)
            recorded = json.loads('\n'.join(lines))
            self.assertIn('Documents/PowerShell/Integrations.ps1', recorded)
            self.assertNotIn('.dsh-tui/settings.json', recorded)
            self.assertNotIn('Documents/PowerShell/Project.ps1', recorded)
            self.assertNotIn('.config/starship.toml', recorded)

    @unittest.skipUnless(os.name == 'posix' and shutil.which('chezmoi') and shutil.which('jq'),
                         'requires a Unix shell, chezmoi and jq')
    def test_claude_pulse_statusline(self):
        with tempfile.TemporaryDirectory(prefix='pulse claude ') as temporary:
            home = Path(temporary)
            env = dict(HOME=temporary, PATH=os.environ['PATH'], USER='alice', HOSTNAME='atlas.local',
                       XDG_CONFIG_HOME=str(home / '.config'), DOTFILES_SKIP_PDFJS='1')
            cm = ['chezmoi', '--source', str(REPO), '--no-tty', '--override-data',
                  '{"disabledTools":["starship","codex"]}']
            subprocess.run([*cm, 'apply', '--include=dirs,files', str(home / '.claude')],
                           cwd=home, env=env, check=True)
            settings = json.loads((home / '.claude/settings.json').read_text())
            self.assertEqual(settings['theme'], 'custom:pulse')
            command = settings['statusLine']['command']
            self.assertEqual(command, 'jq -r -f "$HOME/.claude/statusline.jq"')
            theme = json.loads((home / '.claude/themes/pulse.json').read_text())['overrides']
            sample = {'model': {'display_name': 'Claude Opus 4.8 (1M context)'}, 'effort': {'level': 'high'},
                      'workspace': {'current_dir': str(home / 'repos/github.com/owner/dotfiles')},
                      'context_window': {'used_percentage': 37.2}, 'session_name': '统一配色'}

            def render(data, columns=120, **extra):
                return subprocess.check_output(['sh', '-c', command], cwd=home, input=json.dumps(data),
                                               env={**env, 'COLUMNS': str(columns), **extra},
                                               text=True, timeout=5).rstrip('\n')

            def ansi(key):
                return '\033[38;2;' + ';'.join(map(str, bytes.fromhex(theme[key][1:]))) + 'm'

            self.assertEqual(render({}, NO_COLOR='1'), 'Claude · ~')
            self.assertEqual(render(sample, NO_COLOR='1', TERM_PROGRAM='rex'),
                             'Opus 4.8 high · alice@atlas …/owner/dotfiles · 37% ctx · 统一配色')
            self.assertEqual(render(sample, 80, NO_COLOR='1', SSH_TTY='/dev/pts/1'),
                             'Opus 4.8 high · @atlas dotfiles · 37% ctx')
            self.assertEqual(render(sample, 40, NO_COLOR='1'), 'Opus 4.8 · dotfiles · 37%')
            line = render(sample)
            self.assertIn(ansi('claude') + 'Opus 4.8', line)
            self.assertIn(ansi('planMode') + ' high', line)
            self.assertNotIn('atlas', line)
            for pct, key in [(0, 'remember'), (70, 'warning'), (90, 'error')]:
                sample['context_window']['used_percentage'] = pct
                self.assertIn(ansi(key) + f'{pct}% ctx', render(sample))
            sample['context_window']['used_percentage'] = None
            self.assertNotIn('%', render(sample))
            sample['workspace']['current_dir'] = '/tmp/' + '教学项目' * 15
            sample['session_name'] = '中文\n标题\033[2J' * 10
            for cols in (34, 52, 72, 100, 132):
                line = render(sample, cols, NO_COLOR='1', REX_BLOCK='1')
                self.assertNotRegex(line, r'[\x00-\x1f]')
                self.assertLessEqual(sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in line), cols - 4)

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
    def test_neovim_pulse_and_context(self):
        with tempfile.TemporaryDirectory(prefix='pulse tabs ') as temporary:
            root = Path(temporary)
            config = root / '.config'
            config.mkdir()
            env = dict(os.environ, HOME=temporary, XDG_CONFIG_HOME=str(config), DOTFILES_SKIP_PDFJS='1',
                       XDG_CACHE_HOME=str(root / 'cache'), XDG_STATE_HOME=str(root / 'state'),
                       XDG_DATA_HOME=str(root / 'share'))
            subprocess.run(['chezmoi', '--source', str(REPO), '--no-tty', 'apply', '--include=dirs,files',
                            str(config / 'nvim')], cwd=root, env=env, check=True)
            for script in ('pulse.lua', 'nvim-context.lua', 'nvim-floats.lua'):
                subprocess.run(['nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n', '-l',
                                str(REPO / 'tests' / script)], env=env, cwd=root, check=True, timeout=10)
            # Use installed parser binaries when available, keeping config and state isolated.
            env['XDG_DATA_HOME'] = os.environ.get('XDG_DATA_HOME') or str(Path.home() / '.local/share')
            subprocess.run(['nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n', '-l',
                            str(REPO / 'tests/nvim-imports.lua')], env=env, cwd=root, check=True, timeout=10)

    def test_git_attributes_for_windows_scripts(self):
        paths = ('example.cmd', 'example.CMD', 'example.bat', 'example.BAT', 'example.sh')
        result = subprocess.run(['git', 'check-attr', 'eol', '--', *paths], cwd=REPO,
                                capture_output=True, text=True, check=True)
        endings = [line.rsplit(': ', 1)[1] for line in result.stdout.splitlines()]
        self.assertEqual(endings, ['crlf', 'crlf', 'crlf', 'crlf', 'lf'])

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

    @unittest.skipUnless(shutil.which('nvim'), 'Neovim is not installed')
    def test_neovim_terminal_clipboard_and_cursor(self):
        options = REPO / 'home/dot_config/nvim/lua/wudyma/config/options.lua'
        with tempfile.TemporaryDirectory(prefix='dotfiles-clipboard-') as root:
            env = dict(os.environ, HOME=root, XDG_CONFIG_HOME=root, XDG_DATA_HOME=root,
                       XDG_STATE_HOME=root, XDG_CACHE_HOME=root, OPTIONS_PATH=str(options))
            for name in ('TERM_PROGRAM', 'REX_BLOCK', 'NVIM_REX_CLIPBOARD', 'SSH_TTY',
                         'SSH_CONNECTION', 'PROVIDER_OVERRIDE'):
                env.pop(name, None)
            env['TERM'] = 'xterm-256color'
            for session, expected in (
                ({}, 'auto'),
                ({'TERM': 'xterm-rex'}, 'auto'),
                ({'TERM_PROGRAM': 'rex'}, 'osc52' if sys.platform == 'linux' else 'auto'),
                ({'REX_BLOCK': '1', 'NVIM_REX_CLIPBOARD': 'osc52'}, 'osc52'),
                ({'TERM_PROGRAM': 'Windows_Terminal'}, 'auto'),
                ({'SSH_TTY': '/dev/pts/1'}, 'osc52'),
                ({'SSH_CONNECTION': '192.0.2.1 12345 192.0.2.2 22'}, 'osc52'),
                ({'SSH_TTY': '/dev/pts/1', 'PROVIDER_OVERRIDE': 'tmux'}, 'tmux'),
            ):
                with self.subTest(session=session):
                    rex = 'TERM' in session or session.get('TERM_PROGRAM') == 'rex' or 'REX_BLOCK' in session
                    result = subprocess.run([
                        'nvim', '--headless', '-u', 'NONE', '-i', 'NONE', '-n',
                        '-c', 'lua vim.g.clipboard = vim.env.PROVIDER_OVERRIDE; '
                              'dofile(vim.env.OPTIONS_PATH); '
                              'local cursor = vim.opt.guicursor:get(); '
                              'if vim.env.TEST_REX == "1" then '
                              'for _, style in ipairs({"n-v-ve-sm:block-blinkon0", '
                              '"i-c-ci:ver25-blinkwait700-blinkoff400-blinkon250", '
                              '"r-cr:hor20-blinkon0", "a:Cursor/lCursor"}) do '
                              'assert(vim.tbl_contains(cursor, style), style) end '
                              'else assert(vim.tbl_contains(cursor, "n-v-c:block"), "other terminals") end; '
                              'assert((vim.g.clipboard or "auto") == vim.env.EXPECTED, "clipboard provider"); '
                              'assert(vim.tbl_contains(vim.opt.clipboard:get(), "unnamedplus"), "unnamedplus"); '
                              'if vim.g.clipboard == "osc52" then '
                              'assert(vim.fn["provider#clipboard#Executable"]() == "OSC 52") end',
                        '-c', 'if !empty(v:errmsg) | cquit 1 | endif', '-c', 'qa!',
                    ], env=dict(env, EXPECTED=expected, TEST_REX=str(int(rex)), **session),
                        capture_output=True, text=True, timeout=10)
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
