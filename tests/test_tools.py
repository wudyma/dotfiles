"""Tool inventory and opt-outs."""
import json
import shutil
import subprocess
import sys
import tomllib
import unittest

if __package__:
    from .installer_fixture import InstallerFixture
else:
    from installer_fixture import InstallerFixture


class ToolTests(InstallerFixture):
    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_tool_inventory(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "zed", "rex", "project-env"]\n')
        output = subprocess.check_output(
            ["chezmoi", "--source", str(self.repo), "execute-template", '{{ template "tools" . }}'],
            env=self.env, text=True, cwd=self.root)
        rows = [line.split(maxsplit=2) for line in output.splitlines()[1:]]
        tools = tomllib.loads((self.repo / "home/.chezmoidata/tools.toml").read_text())["toolPaths"]
        self.assertEqual([name for name, _, _ in rows], sorted(tools))
        self.assertIn(["fish", "enabled", ".config/fish"], rows)
        self.assertIn(["zsh", "disabled", ".zshenv, .config/zsh"], rows)
        for name, _, paths in rows:
            if name in ("fzf", "zoxide"):
                self.assertNotIn(".config/zsh", paths)
        self.assertIn(["ghq", "enabled", ".config/ghq"], rows)
        self.assertIn(["pi", "enabled", ".pi"], rows)
        self.assertIn(["dsh-tui", "enabled", ".dsh-tui"], rows)
        self.assertNotIn("zed", output)  # old disabledTools entries still work
        self.assertNotIn("rex", tools)
        self.assertNotIn("project-env", output)
        subprocess.run(["chezmoi", "--source", str(self.repo), "managed"], env=self.env,
                       cwd=self.root, stdout=subprocess.DEVNULL, check=True)
        self.assertIn(["windows-terminal", "skipped", "not applicable on this platform"], rows)
        self.assertFalse((self.user_dir / ".config/fish").exists())

        for platform in ("linux", "darwin", "windows"):
            for mode in ("all", "check"):
                data = json.dumps({"chezmoi": {"os": platform}, "toolsMode": mode})
                output = subprocess.check_output(
                    ["chezmoi", "--source", str(self.repo), "--override-data", data,
                     "execute-template", '{{ template "tools" . }}'], env=self.env, text=True, cwd=self.root)
                self.assertRegex(output, r"(?m)^zsh +disabled ")
                self.assertNotIn("Zed", output)
                if mode == "all":
                    for name in ("ripgrep", "gh", "folke/snacks.nvim", "tree-sitter-cli", "Maple Mono"):
                        self.assertIn(name, output)
                    self.assertEqual("PSFzf" in output, platform == "windows")
                    self.assertEqual("vscode" in output, platform == "windows")
                    self.assertEqual("pandoc" in output, platform == "linux")
                else:
                    self.assertIn("missing .gitconfig", output)
                    self.assertRegex(output, r"(?m)^remote-preview +" + ("skipped" if platform == "windows" else "enabled"))
        self.assertFalse((self.user_dir / ".gitconfig").exists())

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("chezmoi"), "Linux and chezmoi only")
    def test_independent_tools_disable_and_restore(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        config.parent.mkdir(parents=True)
        for name in ("delta", "fzf", "zoxide", "ghq"):
            (self.bin / name).write_text("#!/bin/sh\nexit 97\n")
            (self.bin / name).chmod(0o755)

        def apply(disabled):
            config.write_text('[diff]\npager = "delta"\n[data]\ndisabledTools = ' + json.dumps(disabled) + '\n')
            result = subprocess.run(["chezmoi", "--source", str(self.repo), "--no-tty", "apply"],
                                    input="all-overwrite\n", cwd=self.root, env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        def read(name):
            return (self.user_dir / name).read_text()

        paths = [".gitconfig.delta", ".pi/agent/themes/Pulse.json", ".dsh-tui/themes/pulse.json",
                 ".config/fish/vendor/fzf", ".config/fish/fzf.fish", ".config/ghq/pick",
                 ".config/fish/zoxide.fish", ".config/zsh/fzf.zsh", ".config/zsh/zoxide.zsh",
                 ".local/bin/preview", ".local/bin/pls", ".local/bin/ropen", ".agents/skills/remote-preview"]
        pi_settings = self.user_dir / ".pi/agent/settings.json"
        pi_settings.parent.mkdir(parents=True)
        local = '{"theme":"system","defaultModel":"local-model"}\n'
        pi_settings.write_text(local)
        dsh_pref = self.user_dir / ".dsh-tui/theme.json"
        dsh_pref.parent.mkdir(parents=True)
        dsh_pref.write_text('{"theme":"dark"}')
        settings = self.user_dir / ".dsh-tui/settings.json"
        prefs = {"version": 1, "values": {"lang": "zh", "pageMargin": "normal", "statusBar": {"cost": False}},
                 "imported": {"from": "local", "at": 123}}
        settings.write_text(json.dumps(prefs))
        apply([])
        prefs["values"]["pageMargin"] = "none"
        self.assertEqual(json.loads(settings.read_text()), prefs)
        self.assertNotIn(".dsh-tui/settings.json", json.loads(read(".local/state/chezmoi/dotfiles-sha256.json")))
        self.assertTrue(all((self.user_dir / p).exists() for p in paths))
        apply(["delta", "fzf", "zoxide", "remote-preview", "ropen", "pi", "dsh-tui"])
        self.assertEqual(dsh_pref.read_text(), '{"theme":"dark"}')
        self.assertEqual(json.loads(settings.read_text()), prefs)
        check = subprocess.check_output(["chezmoi", "--source", str(self.repo), "execute-template",
                                         '{{ template "tools" (set . "toolsMode" "check") }}'],
                                        env=self.env, text=True, cwd=self.root)
        self.assertNotIn("remaining .dsh-tui", check)
        prefs["values"]["lang"] = "en"
        settings.write_text(json.dumps(prefs))
        self.assertEqual(pi_settings.read_text(), local)
        self.assertFalse((self.user_dir / ".config/fish/vendor").exists())
        for path in paths:
            self.assertFalse((self.user_dir / path).exists(), path)
        self.assertIn("root = ~/repos", read(".config/ghq/gitconfig"))
        self.assertNotIn("delta --paging", read(".config/lazygit/config.yml"))
        self.assertNotIn("FZF_DEFAULT_OPTS", read(".config/fish/colors.fish"))
        self.assertNotIn("bass", read(".config/fish/config.fish"))
        self.assertEqual(tomllib.loads(read(".config/yazi/keymap.toml"))["mgr"]["prepend_keymap"], [])
        self.assertEqual(list(tomllib.loads(read(".config/yazi/yazi.toml"))["opener"]), ["edit"])
        for template, expected in [('{{ template "cm-diff" . }}', "plain"),
                                   ('{{ template "tools" (set . "toolsMode" "check") }}', "picker off (fzf)")]:
            output = subprocess.check_output(["chezmoi", "--source", str(self.repo), "execute-template", template],
                                             env=self.env, text=True, cwd=self.root)
            self.assertIn(expected, output)
        for disabled, opener in [(["remote-preview"], "client"), (["ropen"], "live")]:
            apply(disabled)
            yazi = tomllib.loads(read(".config/yazi/yazi.toml"))
            self.assertEqual(list(yazi["opener"]), ["edit", opener])
            self.assertEqual(yazi["open"]["prepend_rules"][0]["use"], [opener, "open"])
        apply([])
        self.assertTrue(all((self.user_dir / p).exists() for p in paths))
        self.assertEqual(pi_settings.read_text(), local)
        self.assertEqual(dsh_pref.read_text(), '{"theme":"dark"}')
        self.assertEqual(settings.read_text(), json.dumps(prefs))

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_machine_local_tool_selection(self):
        config_dir = self.user_dir / ".config"
        self.env["XDG_CONFIG_HOME"] = str(config_dir)
        config = config_dir / "chezmoi/chezmoi.toml"
        config.parent.mkdir(parents=True)
        config.write_text('[data]\ndisabledTools = ["zsh", "starship"]\n')
        preview = self.run_install("--dry-run")
        self.assertNotIn("--formula zsh", preview.stdout)
        self.assertNotIn("ohmyzsh.git", preview.stdout)
        self.assertIn("--formula fish", preview.stdout)
        self.run_install("--links-only")
        self.assertTrue((config_dir / "fish/config.fish").is_file())
        self.assertFalse(list(self.user_dir.glob(".z*")))
        for name in ("zed", "starship", "starship.toml"):
            self.assertFalse((config_dir / name).exists())
        config.write_text('[data]\ndisabledTools = ["fish"]\n')
        self.run_install("--links-only")
        self.assertTrue((self.user_dir / ".zshenv").is_file())
        self.assertTrue((config_dir / "zsh/.zshrc").is_file())
        self.assertEqual(list(self.user_dir.glob(".z*")), [self.user_dir / ".zshenv"])
        self.assertTrue((config_dir / "starship.toml").is_file())
        self.assertFalse((config_dir / "fish").exists())
        config.write_text('[data]\ndisabledTools = ["typo"]\n')
        result = self.run_install("--links-only", success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unknown disabledTools entry", result.stderr)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_every_deployed_file_has_an_owner(self):
        groups = tomllib.loads((self.repo / "home/.chezmoidata/tools.toml").read_text())["toolPaths"]
        launcher = "AppData/Local/dotfiles/bin/codex.cmd"
        delegate = self.user_dir / "AppData/Local/dotfiles/bin/codex-winget.cmd"
        delegate.parent.mkdir(parents=True)
        delegate.touch()
        roots = [root for paths in groups.values() for root in paths]
        for os_name in ("linux", "darwin", "windows"):
            with self.subTest(platform=os_name):
                def managed(disabled):
                    result = self.cm("managed", "--include=files,symlinks", "--format=json",
                                     "--path-style=all", platform=os_name, disabled=disabled)
                    return {p.replace("\\", "/") for p in json.loads(result.stdout)}
                installer = {launcher} if os_name == "windows" else set()
                paths = managed([])
                self.assertGreater(len(paths), 50)
                uncovered = {p for p in paths if not any(p == r or p.startswith(r + "/") for r in roots)}
                self.assertEqual(uncovered, installer)
                self.assertEqual(managed(groups.keys()), installer)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_windows_launcher_is_distinct_from_theme(self):
        local = self.user_dir / "AppData/Local"
        directory = local / "dotfiles/bin"
        directory.mkdir(parents=True)
        delegate = directory / "codex-winget.cmd"
        delegate.write_text('@"%LOCALAPPDATA%\\Microsoft\\WinGet\\Links\\codex.exe" %*\r\n')
        def report(mode="check"):
            return self.inventory(mode, platform="windows", disabled=["codex"])
        self.assertIn("WinGet fallback", report("all"))
        self.assertIn("missing codex.cmd", report())
        (directory / "codex.cmd").touch()
        self.assertIn("missing WinGet target", report())
        target = local / "Microsoft/WinGet/Links/codex.exe"
        target.parent.mkdir(parents=True)
        target.touch()
        self.assertRegex(report(), r"(?m)^codex\.cmd +installer +- +ok$")
        delegate.write_text("@echo custom\n")
        self.assertIn("check custom codex-winget.cmd", report())

    @unittest.skipUnless(all(shutil.which(c) for c in ("chezmoi", "git", "ghq")), "requires git and ghq")
    def test_health_checks_global_includes_and_respects_overrides(self):
        (self.bin / "git").unlink()
        for command in ("git", "ghq"):
            (self.bin / command).symlink_to(shutil.which(command))
        for name in ("delta", "fzf"):
            (self.bin / name).symlink_to("/bin/true")
        self.cm("apply")
        report = self.inventory()
        self.assertIn("root ~/repos", report)
        self.assertIn("Git pager active", report)
        off = ["git"]
        self.cm("apply", disabled=off)
        report = self.inventory(disabled=off)
        self.assertIn("check ghq.root", report)
        self.assertIn("Git pager inactive", report)
        (self.user_dir / ".gitconfig").write_text("[ghq]\nroot = ~/custom\n[include]\npath = ~/.gitconfig.delta\n")
        report = self.inventory(disabled=off)
        self.assertIn("root ~/custom", report)
        self.assertIn("Git pager active", report)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_health_checks_lfs_and_nvim_lock(self):
        self.cm("apply")
        lock = self.user_dir / ".config/nvim/nvim-pack-lock.json"
        lock.write_text('{"plugins":{}}\n')
        self.env["PATH"] = str(self.bin)
        report = self.inventory()
        self.assertIn("needs git-lfs", report)
        self.assertIn("lockfile modified", report)
        self.assertIn("git-lfs", (self.repo / "install/packages/formulae.txt").read_text().splitlines())
        (self.bin / "git-lfs").symlink_to("/bin/true")
        self.assertNotIn("needs git-lfs", self.inventory())

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_palette_is_shared_without_starship(self):
        source = self.repo / "home/.chezmoidata/pulse.toml"
        palette = tomllib.loads(source.read_text())["pulse"]
        source.write_text(source.read_text().replace(palette["signal"], "#102938"))
        self.cm("apply", "--include=dirs,files", disabled=["starship"])
        self.assertFalse((self.user_dir / ".config/starship.toml").exists())
        for name in (".config/nvim/lua/wudyma/config/palette.lua", ".pi/agent/themes/Pulse.json",
                     ".dsh-tui/themes/pulse.json", ".config/lazygit/config.yml"):
            self.assertIn("#102938", (self.user_dir / name).read_text(), name)
        self.cm("apply", "--include=dirs,files")
        base = tomllib.loads((self.user_dir / ".config/starship.toml").read_text())
        self.assertEqual(base["palettes"]["pulse"]["signal"], "#102938")
