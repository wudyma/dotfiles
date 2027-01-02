"""Source integrity, plugin locks and repository layout."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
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

    def test_neovim_lockfile_is_tracked_and_matches_plugins(self):
        lockfile = REPO / 'home/dot_config/nvim/nvim-pack-lock.json'
        self.assertTrue(lockfile.is_file())
        relative = lockfile.relative_to(REPO).as_posix()
        subprocess.run(['git', 'ls-files', '--error-unmatch', '--', relative],
                       cwd=REPO, check=True, stdout=subprocess.DEVNULL)
        result = subprocess.run(['git', 'check-ignore', '--no-index', '--', relative],
                                cwd=REPO, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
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
