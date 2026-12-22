"""Offline checks for the opt-in Neovim migration."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

cleanup = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'install/cleanup-nvim.py'))['cleanup']


class NeovimCleanup(unittest.TestCase):
    def test_only_clean_matching_plugins_are_moved(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            config, data, state = root / 'config', root / 'data', root / 'state'
            source = config / 'lua/wudyma/plugins'
            source.mkdir(parents=True)
            (source / 'init.lua').write_text('-- test')
            folder = data / 'site/pack/core/opt'
            plugins = {}
            for repo in ('zbirenbaum/copilot.lua', 'folke/trouble.nvim', 'user/local.nvim'):
                name = repo.split('/')[1]
                plugin = folder / name
                plugin.mkdir(parents=True)
                url = 'https://github.com/' + repo

                def git(*args):
                    return subprocess.check_output(['git', '-c', 'commit.gpgsign=false', '-c', 'user.name=Tests',
                                                    '-c', 'user.email=tests@example.org', *args],
                                                   cwd=plugin, text=True).strip()

                git('init', '-q')
                git('remote', 'add', 'origin', url)
                git('commit', '-qm', 'initial', '--allow-empty')
                plugins[name] = {'rev': git('rev-parse', 'HEAD'), 'src': url}
            lock = config / 'nvim-pack-lock.json'
            lock.write_text(json.dumps({'plugins': plugins}))
            old = lock.read_bytes()
            (folder / 'trouble.nvim/local').write_text('keep')
            server = data / 'copilot.lua/lsp'
            server.mkdir(parents=True)
            cleanup(config, data, state, False)
            self.assertFalse(state.exists())
            self.assertEqual(lock.read_bytes(), old)
            cleanup(config, data, state, True)
            cleanup(config, data, state, True)
            backup, = state.glob('nvim-retired-*')
            self.assertEqual((backup / lock.name).read_bytes(), old)
            self.assertTrue((backup / server.relative_to(data)).exists())
            self.assertFalse((folder / 'copilot.lua').exists())
            self.assertTrue((folder / 'local.nvim').exists())
            self.assertTrue((folder / 'trouble.nvim/local').exists())
            self.assertEqual(set(json.loads(lock.read_text())['plugins']), {'trouble.nvim', 'local.nvim'})
