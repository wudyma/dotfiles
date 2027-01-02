"""Interactive commands, bindings, aliases and previews."""
import gzip
import shutil
import subprocess
import tomllib
import unittest

if __package__:
    from .shell_fixture import REPO, ShellFixture
else:
    from shell_fixture import REPO, ShellFixture


class IntegrationTests(ShellFixture):
    def test_chezmoi_shortcuts(self):
        for name in ('starship', 'zoxide'):
            (self.bin / name).unlink()
        installer = self.root / 'my dots/install/install.sh'
        installer.parent.mkdir(parents=True)
        installer.write_text('echo "install $*"\n')
        for name, body in {
            'chezmoi': 'case "$*" in\n'
                       '  status) echo status ;;\n'
                       '  *config.sourceDir*) echo "$HOME/my dots" ;;\n'
                       '  *fontsMode*check*) echo upstream ;;\n'
                       '  *fonts*) echo local ;;\n'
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
                result = self.run_shell(shell, startup + """
cm status
cm tools
cm tools --all
cm tools --check
cm fonts
cm fonts --check
cm fonts --update
cm fonts --update --check
cmg log
""", interactive=True)
                self.assertIn('Usage: cm fonts', result.stderr)
                self.assertEqual(result.stdout.splitlines(),
                                 ['status', 'inventory', 'inventory', 'inventory', 'local', 'upstream',
                                  'install --fonts-only', '-p', str(self.root / 'my dots'), 'log'])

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
        palette = tomllib.loads((REPO / 'home/.chezmoidata/pulse.toml').read_text())['pulse']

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
