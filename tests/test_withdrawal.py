"""Safe withdrawal, backups and migrations across configurations."""
import hashlib
import json
import shutil
import subprocess
import sys
import unittest

if __package__:
    from .installer_fixture import InstallerFixture
else:
    from installer_fixture import InstallerFixture


class WithdrawalTests(InstallerFixture):
    @unittest.skipUnless(sys.platform == "linux" and shutil.which("chezmoi"), "Linux and chezmoi only")
    def test_sequential_withdrawal_uses_last_verified_content(self):
        home = self.user_dir
        self.env["XDG_CONFIG_HOME"] = str(home / ".config")
        for name in ("delta", "bat"):
            (self.bin / name).symlink_to("/bin/true")

        def cm(*args, off=()):
            return subprocess.check_output(
                ["chezmoi", "--source", str(self.repo), "--no-tty", "--no-pager",
                 "--override-data", json.dumps({"disabledTools": off}), *args],
                env=self.env, cwd=home, input="", text=True, timeout=15)

        off = ["bat", "ropen"]
        cm("apply", off=off)
        state = home / ".local/state/chezmoi/dotfiles-sha256.json"
        recorded = json.loads(state.read_text())
        self.assertIn("TwoDark", (home / ".gitconfig.delta").read_text())
        yazi = home / ".config/yazi"
        original = {p: (home / p).read_bytes() for p in (
            ".gitconfig.delta", ".config/yazi/keymap.toml", ".config/yazi/yazi.toml", ".config/yazi/package.toml")}
        for path, contents in original.items():
            self.assertEqual(recorded[path], hashlib.sha256(contents).hexdigest())
        # A scripts-only run must never bless a user's edit as deployed content.
        (yazi / "theme.toml").write_text("# local theme\n")
        cm("apply", "--include=scripts", off=off)
        self.assertEqual(json.loads(state.read_text()), recorded)
        # Changing the source before withdrawal should not strand the installed version.
        (self.repo / "home/dot_config/yazi/package.toml").write_text("# updated\n")
        off += ["yazi", "delta"]
        cm("apply", "--dry-run", off=off)
        self.assertEqual(json.loads(state.read_text()), recorded)
        self.assertTrue((home / ".gitconfig.delta").exists())
        cm("apply", off=off)
        cm("apply", off=off)
        backup, = (home / ".local/state/dotfiles").glob("disabled-*")
        for path, contents in original.items():
            self.assertFalse((home / path).exists(), path)
            self.assertEqual((backup / path).read_bytes(), contents)
        self.assertEqual((yazi / "theme.toml").read_text(), "# local theme\n")
        report = cm("execute-template", '{{ template "tools" (set . "toolsMode" "check") }}', off=off)
        self.assertRegex(report, r"(?m)^yazi +disabled .*remaining .config/yazi/theme.toml")
        self.assertNotIn("remaining .gitconfig.delta", report)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("chezmoi"), "Linux and chezmoi only")
    def test_withdraw_before_first_deployment_record(self):
        for name in ("delta", "bat"):
            (self.bin / name).symlink_to("/bin/true")
        for tools, flags in [
            (["bat", "remote-preview"], ["--include=dirs,files"]),
            (["bat", "remote-preview", "delta", "yazi"], []),
        ]:
            subprocess.run(["chezmoi", "--source", str(self.repo), "--no-tty", "--override-data",
                            json.dumps({"disabledTools": tools}), "apply", *flags], check=True,
                           env=self.env, cwd=self.user_dir, capture_output=True, timeout=15)
        self.assertFalse((self.user_dir / ".gitconfig.delta").exists())
        self.assertFalse((self.user_dir / ".config/yazi").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_zsh_migration_and_overlapping_tool_switches(self):
        home = self.user_dir
        config = home / ".config/chezmoi/chezmoi.toml"
        config.parent.mkdir(parents=True)
        self.env.update(XDG_CONFIG_HOME=str(config.parent.parent), XDG_CACHE_HOME=str(home / ".cache"))
        self.env.pop("ZDOTDIR", None)

        def select(*disabled):
            config.write_text(f'sourceDir = {json.dumps(str(self.repo))}\n[data]\ndisabledTools = {json.dumps(disabled)}\n')

        def cm(*args):
            result = subprocess.run(["chezmoi", "--no-tty", *args], cwd=home, env=self.env,
                                    input="all-overwrite\n", text=True, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout

        # The old .zprofile and the relocated Homebrew helper have identical bytes.
        old = (self.repo / "home/dot_config/zsh/homebrew.zsh").read_bytes()
        (home / ".zprofile").write_bytes(old)
        (home / ".zshrc").write_text("# personal changes\n")
        (home / ".zshrc.linux").symlink_to(home / ".zshrc")
        select()
        cm("apply", "--include=scripts")
        self.assertTrue((home / ".zprofile").exists())
        cm("apply")
        self.assertFalse((home / ".zprofile").exists())
        backup, = (home / ".local/state/dotfiles").glob("disabled-*/.zprofile")
        self.assertEqual(backup.read_bytes(), old)
        self.assertEqual((home / ".zshrc").read_text(), "# personal changes\n")
        self.assertTrue((home / ".zshrc.linux").is_symlink())
        self.assertFalse((home / ".zshrc.local").exists())
        check = '{{ template "tools" (set . "toolsMode" "check") }}'
        (home / ".config/zsh/.zshrc").unlink()
        self.assertIn("missing .config/zsh/.zshrc", cm("execute-template", check))
        cm("apply")
        for disabled in (("zoxide", "fzf", "zsh"), ("zsh",)):
            select(*disabled)
            cm("apply")
            self.assertFalse((home / ".zshenv").exists())
            self.assertFalse((home / ".config/zsh").exists())
            self.assertTrue((home / ".config/fish/config.fish").is_file())
            self.assertEqual((home / ".config/fish/fzf.fish").is_file(), "fzf" not in disabled)
            self.assertRegex(cm("execute-template", check), r"(?m)^zsh +disabled ")
            select()
            cm("apply")
            self.assertTrue((home / ".zshenv").is_file())
            self.assertTrue((home / ".config/zsh/.zshrc").is_file())
            self.assertTrue((home / ".config/zsh/fzf.zsh").is_file())
            self.assertTrue((home / ".config/zsh/zoxide.zsh").is_file())
            self.assertRegex(cm("execute-template", check), r"(?m)^zsh +enabled ")
            self.assertEqual(cm("status"), "")

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_retired_shell_files(self):
        config = self.user_dir / ".config"
        self.env["XDG_CONFIG_HOME"] = str(config)
        vendor = config / "fish/vendor"
        old_readme = vendor / "fzf/README.md"
        old_readme.parent.mkdir(parents=True)
        original = (self.repo / "home/dot_config/fish/vendor/fzf/README.md").read_bytes()
        old_readme.write_bytes(original)
        (vendor / "manifest.json").write_text("personal edits\n")
        legacy = config / "fish/functions/gccd.fish"
        legacy.parent.mkdir()
        legacy.symlink_to(old_readme)
        self.run_install("--links-only")
        self.run_install("--links-only")
        backup, = (self.user_dir / ".local/state/dotfiles").glob("disabled-*")
        self.assertEqual((backup / old_readme.relative_to(self.user_dir)).read_bytes(), original)
        self.assertFalse(old_readme.exists())
        self.assertTrue(legacy.is_symlink())
        self.assertEqual((vendor / "manifest.json").read_text(), "personal edits\n")
        self.assertFalse((vendor / "bass").exists())
        self.assertFalse((config / "starship/starship.seth.toml").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_retired_project_hooks(self):
        self.env["XDG_CONFIG_HOME"] = str(self.user_dir / ".config")
        manifest = self.repo / "home/.chezmoitemplates/deployment/retired-files.json"
        retired = json.loads(manifest.read_text())
        shared = [".config/project-env/project.lua", ".config/project-env/shell.lua"]
        unix = [".config/zsh/project.zsh", ".config/fish/project.fish"]
        windows = "Documents/PowerShell/Project.ps1"
        for name in shared + unix + [windows]:
            path = self.user_dir / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("old " + name)
            retired[name].append(hashlib.sha256(path.read_bytes()).hexdigest())
        manifest.write_text(json.dumps(retired))
        plan = subprocess.check_output(
            ["chezmoi", "--source", str(self.repo), "--override-data", '{"chezmoi":{"os":"windows"}}',
             "execute-template", '{{ includeTemplate ".chezmoitemplates/deployment/withdraw.json.tmpl" . }}'],
            env=self.env, cwd=self.root)
        self.assertCountEqual(json.loads(plan), shared + [windows])
        self.assertEqual(json.loads(plan)[windows]["root"], "Documents/PowerShell")

        edited = self.user_dir / unix[0]
        edited.write_text("local edits")
        self.run_install("--links-only")
        self.run_install("--links-only")
        backup, = (self.user_dir / ".local/state/dotfiles").glob("disabled-*")
        for name in shared + [unix[1]]:
            self.assertFalse((self.user_dir / name).exists())
            self.assertEqual((backup / name).read_text(), "old " + name)
        self.assertFalse((self.user_dir / ".config/project-env").exists())
        self.assertEqual(edited.read_text(), "local edits")
        self.assertTrue((self.user_dir / windows).exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_withdraw_disabled_tools_and_restore(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = []\n')
        self.run_install("--links-only")

        paths = [".zshenv", ".config/zsh/.zprofile", ".config/zsh/.zshrc", ".config/zsh/linux.zsh",
                 ".config/zsh/homebrew.zsh", ".config/zsh/fzf.zsh", ".config/zsh/zoxide.zsh",
                 ".config/ghq/gitconfig", ".config/ghq/pick",
                 ".config/starship.toml",
                 ".config/starship/pulse-medium.toml", ".config/fish/config.fish",
                 ".config/fish/integrations.fish", ".config/zsh/integrations.zsh"]
        originals = {p: (self.user_dir / p).read_bytes() for p in paths}
        keep = [".zshrc.local", ".config/zsh/local.zsh", ".zsh_history", "repos/untouched", ".config/fish/config-linux.fish",
                ".config/fish/config-local.fish", ".config/fish/fish_variables"]
        for name in keep:
            (self.user_dir / name).write_text("personal edits\n")
        personal = {p: (self.user_dir / p).read_bytes() for p in keep}
        # A replaced file and a redirected directory must not be followed.
        bat = self.user_dir / ".config/bat/config"
        bat.rename(self.root / "bat-config")
        bat.symlink_to(self.root / "bat-config")
        eza = self.user_dir / ".config/eza"
        eza.rename(self.root / "eza")
        eza.symlink_to(self.root / "eza", target_is_directory=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "starship", "fish", "bat", "eza", "ghq"]\n')

        def chezmoi(*args, answers=""):
            result = subprocess.run(["chezmoi", "--source", str(self.repo), "--no-pager", "--no-tty", *args],
                                    env=self.env, capture_output=True, text=True, input=answers)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result

        self.assertIn(".config/starship.toml", chezmoi("diff", "-i", "scripts").stdout)
        chezmoi("apply", "--dry-run")
        chezmoi("apply", str(self.user_dir / ".gitconfig"))
        self.assertTrue(all((self.user_dir / p).exists() for p in originals))
        backups = self.user_dir / ".local/state/dotfiles"
        self.assertFalse(backups.exists())
        chezmoi("apply")
        chezmoi("apply")
        backup, = backups.glob("disabled-*")
        for path, content in originals.items():
            self.assertFalse((self.user_dir / path).exists(), path)
            self.assertEqual((backup / path).read_bytes(), content)
        self.assertFalse((self.user_dir / ".config/zed").exists())
        self.assertFalse((self.user_dir / ".config/starship").exists())
        for path, content in personal.items():
            self.assertEqual((self.user_dir / path).read_bytes(), content)
        self.assertTrue(bat.is_symlink() and bat.is_file())
        self.assertTrue(eza.is_symlink() and (eza / "theme.yml").is_file())
        self.assertNotIn("withdraw", chezmoi("status").stdout)
        config.write_text('[data]\ndisabledTools = ["fish", "bat", "eza"]\n')
        # chezmoi asks before recreating previously deployed paths now missing.
        chezmoi("apply", answers="all-overwrite\n")
        for path, content in originals.items():
            if path == ".config/zsh/integrations.zsh":
                restored = (self.user_dir / path).read_text()
                self.assertNotIn("alias cat=bat", restored)
                self.assertNotIn("alias ls=eza", restored)
                self.assertIn("starship init zsh", restored)
            elif not path.startswith(".config/fish/"):
                self.assertEqual((self.user_dir / path).read_bytes(), content)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_removed_source_is_reported_then_reclaimed_only_on_opt_out(self):
        self.cm("apply")
        names = ["extract.fish", "copyfile.fish", "copypath.fish"]
        relative = ".config/fish/functions/"
        for name in names:
            (self.repo / "home/dot_config/fish/functions" / name).unlink()
        original, edited, linked = [self.user_dir / relative / name for name in names]
        saved = original.read_bytes()
        edited.write_text("# my helper\n")
        linked.unlink()
        linked.symlink_to(original)
        self.cm("apply")
        self.assertIn("remaining " + relative + names[0], self.inventory())
        off = ["fish"]
        self.cm("apply", "--dry-run", disabled=off)
        self.assertTrue(original.exists())
        self.cm("apply", disabled=off)
        self.assertFalse(original.exists())
        backup, = self.user_dir.glob(".local/state/dotfiles/disabled-*/" + relative + names[0])
        self.assertEqual(backup.read_bytes(), saved)
        self.assertEqual(edited.read_text(), "# my helper\n")
        self.assertTrue(linked.is_symlink())
        report = self.inventory(disabled=off)
        self.assertRegex(report, r"(?m)^fish +disabled .*remaining " + relative + names[1])
        self.assertNotIn("remaining " + relative + names[0], report)
        self.cm("apply", disabled=off)
        self.assertNotIn(relative + names[0],
                         json.loads((self.user_dir / ".local/state/chezmoi/dotfiles-sha256.json").read_text()))

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_ghostty_migration_preserves_custom_config(self):
        manifest = self.repo / "home/.chezmoitemplates/deployment/retired-files.json"
        retired = json.loads(manifest.read_text())
        name = ".config/ghostty/config.ghostty"
        self.assertIn("ea47a37cfee363563c94aa6db6df60f36011a13aee439f63f12fe11a399c1d37", retired[name])
        legacy = b"theme = fixture\n"
        retired[name].append(hashlib.sha256(legacy).hexdigest())
        manifest.write_text(json.dumps(retired))
        path = self.user_dir / name
        path.parent.mkdir(parents=True)
        path.write_bytes(legacy + b"# user\n")
        self.cm("apply")
        self.assertTrue(path.exists())
        self.assertIn("remaining " + name, self.inventory())
        path.write_bytes(legacy)
        self.cm("apply")
        self.assertFalse(path.parent.exists())
        backup, = self.user_dir.glob(".local/state/dotfiles/disabled-*/" + name)
        self.assertEqual(backup.read_bytes(), legacy)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_deployment_history_respects_machine_local_files_and_rejects_traversal(self):
        local = self.user_dir / ".config/fish/config-local.fish"
        local.parent.mkdir(parents=True)
        local.write_text("# my settings\n")
        state = self.user_dir / ".local/state/chezmoi/dotfiles-sha256.json"
        state.parent.mkdir(parents=True)
        digest = hashlib.sha256(local.read_bytes()).hexdigest()
        state.write_text(json.dumps({".config/fish/config-local.fish": digest}))
        self.cm("apply", disabled=["fish"])
        self.assertTrue(local.is_file())
        for path in ("../other", ".config/fish/../../other", "/absolute", "a//b", "a/./b"):
            with self.subTest(path=path):
                state.write_text(json.dumps({path: digest}))
                result = self.cm("diff", "--include=scripts", disabled=["fish"], check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid entry", result.stderr)
