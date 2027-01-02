"""Installer regression tests. All writes stay inside temporary directories."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest
import zipfile

REPO = Path(__file__).resolve().parents[1]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="dotfiles test ")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.user_dir = self.root / "user"
        self.user_dir.mkdir()
        self.repo = self.root / "repo with spaces"
        shutil.copytree(REPO / "install", self.repo / "install")
        shutil.copytree(REPO / "home", self.repo / "home")
        shutil.copyfile(REPO / ".chezmoiroot", self.repo / ".chezmoiroot")
        self.script = self.repo / "install/install.sh"
        # Exclude user startup files and tools; fail loudly on unexpected effects.
        self.bin = self.root / "bin"
        self.bin.mkdir()
        if shutil.which("chezmoi"):
            (self.bin / "chezmoi").symlink_to(shutil.which("chezmoi"))
        for command in ("curl", "git", "sudo", "chsh", "npm", "fish"):
            stub = self.bin / command
            stub.write_text('#!/bin/sh\necho unexpected-command >&2\nexit 97\n')
            stub.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.user_dir), DOTFILES_SKIP_PDFJS="1",
                        PATH=f"{self.bin}:/usr/bin:/bin", SHELL="/bin/bash")
        self.env.pop("BASH_ENV", None)
        self.env.pop("ENV", None)

    def run_install(self, *args, code=None, success=True):
        command = ["/bin/bash", str(self.script), *args]
        if code is not None:
            command = ["/bin/bash", "-c", 'source "$1"; ' + code,
                       "test", str(self.script), *args]
        result = subprocess.run(command, env=self.env, text=True, capture_output=True,
                                stdin=subprocess.DEVNULL, start_new_session=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("unexpected-command", result.stderr)
        return result

    def test_full_dry_run_does_not_write_or_download(self):
        self.run_install("--dry-run")
        self.assertEqual(list(self.user_dir.iterdir()), [])

    def test_font_modes(self):
        self.env.update(DISPLAY="", WAYLAND_DISPLAY="")
        self.assertIn("headless", self.run_install(code="OS=linux; install_nerd_font").stdout)
        self.assertIn("Maple Mono", self.run_install("--dry-run", "--fonts-only").stdout)
        self.run_install(code="OS=macos; NO_FONTS=true; install_nerd_font")
        for mode in ("--links-only", "--plugins-only", "--no-fonts"):
            self.assertEqual(self.run_install("--fonts-only", mode, success=False).returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])

    @unittest.skipUnless(shutil.which("jq") and shutil.which("unzip"), "requires jq and unzip")
    def test_font_upgrade_verification_and_rollback(self):
        manifest = self.repo / "install/packages/maple-mono.json"
        spec = json.loads(manifest.read_text())
        archive = self.root / spec["archive"]
        with zipfile.ZipFile(archive, "w") as package:
            for name in spec["files"]:
                package.writestr(name, name.encode())
                spec["files"][name] = hashlib.sha256(name.encode()).hexdigest()
        spec["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.env.update(ARCHIVE=str(archive), XDG_STATE_HOME=str(self.root / "state"))
        (self.bin / "curl").write_text('#!/bin/sh\n/bin/cp "$ARCHIVE" "$4"\n')
        fonts = self.user_dir / "Library/Fonts"
        fonts.mkdir(parents=True)
        legacy = fonts / "MapleMono-NF-CN-Regular.ttf"
        other = fonts / "MapleMono-NF-CN-Custom.ttf"
        legacy.write_text("old")
        other.write_text("custom")
        code = "OS=macos; install_nerd_font"
        failed = self.run_install(code=code, success=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("checksum mismatch", failed.stdout)
        self.assertEqual(legacy.read_text(), "old")
        manifest.write_text(json.dumps(spec))
        # Fail the second copy after moving the previous static face.
        failed = self.run_install(code='cp() { [[ $1 != *Italic* ]] && /bin/cp "$@"; }; ' + code, success=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(legacy.read_text(), "old")
        self.assertEqual(set(fonts.iterdir()), {legacy, other})
        self.run_install(code=code)
        self.assertFalse(legacy.exists())
        self.assertEqual(other.read_text(), "custom")
        saved, = (self.root / "state/dotfiles/fonts").glob("*/" + legacy.name)
        self.assertEqual(saved.read_text(), "old")
        for name in spec["files"]:
            self.assertEqual((fonts / name).read_text(), name)
        italic = "MapleMono-NF-CN-Italic[wght].ttf"
        (fonts / italic).write_text("corrupt")
        self.run_install(code=code)
        self.assertEqual((fonts / italic).read_text(), italic)
        (self.bin / "curl").write_text("#!/bin/sh\nexit 98\n")
        self.assertIn("Already verified", self.run_install(code=code).stdout)

    def test_links_dry_run_does_not_write(self):
        self.run_install("--links-only", "-n")
        self.assertEqual(list(self.user_dir.iterdir()), [])

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_links_initializes_chezmoi_once_for_normal_cm_commands(self):
        config = self.user_dir / ".config/chezmoi/chezmoi.toml"
        self.env["XDG_CONFIG_HOME"] = str(config.parent.parent)
        (self.bin / "delta").symlink_to("/bin/false")
        self.run_install("--links-only")
        settings = tomllib.loads(config.read_text())
        self.assertEqual(settings["sourceDir"], str(self.repo))
        self.assertEqual(settings["edit"]["command"], "nvim")
        self.assertEqual(settings["diff"], {"pager": "delta", "pagerArgs": ["--line-numbers"]})
        tools = subprocess.check_output(["chezmoi", "execute-template", '{{ template "tools" . }}'],
                                        env=self.env, cwd=self.user_dir, text=True)
        self.assertRegex(tools, r"(?m)^fish +enabled ")
        local = 'sourceDir = "~/other checkout"\n[edit]\ncommand = "vim"\n'
        config.write_text(local)
        result = self.run_install("--links-only")
        self.assertIn("sourceDir", result.stdout)
        self.assertEqual(config.read_text(), local)

    @unittest.skipUnless(shutil.which("chezmoi"), "requires chezmoi")
    def test_links_keeps_preexisting_conflicts(self):
        local = self.user_dir / ".config/fish/config.fish"
        local.parent.mkdir(parents=True)
        local.write_text("local customizations\n")
        result = self.run_install("--links-only", success=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("config.fish", result.stdout + result.stderr)
        self.assertEqual(local.read_text(), "local customizations\n")
        self.assertFalse((self.user_dir / ".local/state/chezmoi/dotfiles-sha256.json").exists())

    @unittest.skipUnless(shutil.which("chezmoi"), "chezmoi is not installed")
    def test_apply_is_idempotent_and_keeps_local_settings(self):
        local = self.user_dir / ".zshrc.local"
        local.write_text("personal settings\n")
        for _ in range(2):
            self.run_install("--links-only")
        self.assertEqual(local.read_text(), "personal settings\n")
        for name in ("bat/config", "nvim/init.lua", "fish/config.fish"):
            target = self.user_dir / ".config" / name
            self.assertFalse(target.parent.is_symlink())
            self.assertEqual(target.read_bytes(), (self.repo / "home/dot_config" / name).read_bytes())
        self.assertFalse((self.user_dir / "AppData").exists())
        self.assertTrue((self.user_dir / "repos").is_dir())
        self.assertTrue(os.access(self.user_dir / ".config/ghq/pick", os.X_OK))
        self.assertFalse((self.user_dir / ".config/ghq/pick.ps1").exists())
        self.assertEqual((self.user_dir / ".ssh/sockets").stat().st_mode & 0o777, 0o700)

    @unittest.skipUnless(sys.platform == "linux" and shutil.which("chezmoi"), "Linux and chezmoi only")
    def test_standalone_preview_and_checked_assets(self):
        # Exercise the real template and checksum handling without network or npm.
        dest = self.user_dir
        self.env.update(XDG_CONFIG_HOME=str(dest / ".config"), XDG_CACHE_HOME=str(dest / ".cache"))
        self.run_install("--links-only")
        skill = dest / ".agents/skills/remote-preview"
        viewer = dest / ".local/share/remote-preview/pdfjs"
        self.assertTrue((skill / "SKILL.md").is_file())
        self.assertFalse(skill.is_symlink())
        self.assertFalse(viewer.exists())
        for cmd in ("preview", "pls", "ropen"):
            self.assertTrue(os.access(dest / ".local/bin" / cmd, os.X_OK))
        for name in ("live.py", "preview.py", "pls.py", "viewer.html", "viewer.css", "viewer.js"):
            self.assertTrue((skill / "scripts" / name).is_file())
        archive = self.root / "mock.tgz"
        with tarfile.open(archive, "w:gz") as bundle:
            for name in ("legacy/build/pdf.mjs", "legacy/build/pdf.worker.mjs", "cmaps/a.bcmap",
                         "LICENSE", "ignored.js"):
                entry = tarfile.TarInfo("package/" + name)
                entry.size = 4
                bundle.addfile(entry, io.BytesIO(b"\xff\x00ab" if name.endswith(".bcmap") else b"test"))
        source = self.repo / "home/.chezmoiexternal.toml"
        manifest = re.sub(r'https://registry[^"]+', archive.as_uri(), source.read_text())
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.env.pop("DOTFILES_SKIP_PDFJS")
        args = ["chezmoi", "--source", str(self.repo), "--no-tty", "apply",
                "--parent-dirs", str(viewer)]
        for checksum in ("0" * 64, digest):
            source.write_text(re.sub(r'[a-f0-9]{64}', checksum, manifest))
            result = subprocess.run(args, cwd=self.root, env=self.env, capture_output=True, text=True)
            if checksum != digest:
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((viewer / "legacy/build/pdf.mjs").exists())
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("legacy/build/pdf.mjs", "legacy/build/pdf.worker.mjs", "cmaps/a.bcmap", "LICENSE"):
            self.assertEqual((viewer / name).read_bytes(), b"\xff\x00ab" if name.endswith(".bcmap") else b"test")
        self.assertFalse((viewer / "ignored.js").exists())

        # Offline withdrawal also covers binary fonts and CMaps, preserving edits.
        config = dest / ".config/chezmoi/chezmoi.toml"
        config.parent.mkdir(exist_ok=True)
        config.write_text('[data]\ndisabledTools = ["remote-preview"]\n')
        (viewer / "LICENSE").write_text("edited")
        # Seed the external archive cache directly. file: URLs skip the cache.
        url = "https://offline.invalid/pdfjs.tgz"
        source.write_text(source.read_text().replace(archive.as_uri(), url))
        cached = dest / ".cache/chezmoi/external" / hashlib.sha256(url.encode()).hexdigest()
        cached.parent.mkdir(parents=True, exist_ok=True)
        archive.rename(cached)
        result = subprocess.run(args[:5], cwd=self.root, env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((viewer / "cmaps/a.bcmap").exists(), result.stdout + result.stderr)
        self.assertEqual((viewer / "LICENSE").read_text(), "edited")
        self.assertFalse(skill.exists())
        self.assertTrue((dest / ".local/bin/ropen").is_file())
        backup, = (dest / ".local/state/dotfiles").glob("disabled-*")
        self.assertEqual((backup / ".local/share/remote-preview/pdfjs/cmaps/a.bcmap").read_bytes(), b"\xff\x00ab")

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
        tools = tomllib.loads((self.repo / "home/.chezmoidata.toml").read_text())["toolPaths"]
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
        manifest = self.repo / "home/.chezmoitemplates/retired-shell-files.json"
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
             "execute-template", '{{ includeTemplate ".chezmoitemplates/withdraw.json.tmpl" . }}'],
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

    @unittest.skipUnless(all(shutil.which(c) for c in ("chezmoi", "delta", "bat")), "requires chezmoi, delta and bat")
    def test_delta_uses_bat_theme_and_preserves_patch_lines(self):
        for command in ("delta", "bat"):
            (self.bin / command).symlink_to(shutil.which(command))
        self.env["XDG_CACHE_HOME"] = str(self.user_dir / ".cache")
        self.env["XDG_CONFIG_HOME"] = str(self.user_dir / ".config")
        self.run_install("--links-only")
        env = dict(self.env, GIT_CONFIG_NOSYSTEM="1", COLORTERM="truecolor")
        env.pop("GIT_CONFIG_GLOBAL", None)
        env.pop("DELTA_FEATURES", None)

        def setting(key):
            return subprocess.check_output(
                [shutil.which("git"), "config", "--global", "--includes", "--get", key],
                env=env, cwd=self.user_dir, text=True).strip()

        self.assertEqual(setting("core.pager"), "delta")
        theme = setting("delta.syntax-theme")
        self.assertEqual(theme, "Pulse")
        themes = subprocess.check_output(["delta", "--list-syntax-themes"], env=env, text=True)
        self.assertIn(theme, themes)
        self.assertIn(f'--theme="{theme}"', (self.user_dir / ".config/bat/config").read_text())
        config = (self.user_dir / ".config/lazygit/config.yml").read_text()
        self.assertIn("delta --paging=never", config)
        patch = "--- a/test.py\n+++ b/test.py\n@@ -1 +1 @@\n-print(1)\n+print(2)\n"
        colored = subprocess.check_output(setting("interactive.diffFilter").split(),
                                          input=patch, env=env, cwd=self.user_dir, text=True)
        self.assertIn("\x1b[", colored)
        self.assertIn("48;2;17;37;31", colored)
        self.assertIn("48;2;40;27;36", colored)
        self.assertIn("48;2;32;83;67", colored)
        self.assertIn("48;2;98;48;63", colored)
        self.assertEqual(re.sub(r"\x1b\[[0-9;]*[mK]", "", colored), patch)

    def test_plugins_dry_run_does_not_write_or_download(self):
        self.env.pop("ZSH", None)
        self.env["XDG_DATA_HOME"] = str(self.user_dir / "data")
        result = self.run_install("--plugins-only", "--dry-run")
        self.assertIn(str(self.user_dir / "data/oh-my-zsh"), result.stdout)
        self.assertEqual(list(self.user_dir.iterdir()), [])
        (self.user_dir / ".oh-my-zsh").mkdir()
        result = self.run_install("--plugins-only", "--dry-run")
        self.assertIn(str(self.user_dir / ".oh-my-zsh"), result.stdout)

    def test_incompatible_modes_fail(self):
        result = self.run_install("--links-only", "--plugins-only", success=False)
        self.assertEqual(result.returncode, 2)

    def test_package_failures_are_reported(self):
        brew = self.bin / "brew"
        brew.write_text("#!/bin/sh\nexit 1\n")
        brew.chmod(0o755)
        result = self.run_install(code='OS=linux; install_packages; finish', success=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Setup completed with", result.stdout)
        self.assertIn("brew install --formula fish", result.stdout)

    def test_platform_packages(self):
        result = self.run_install(code='OS=linux; DRY_RUN=true; install_packages')
        self.assertNotIn("--cask", result.stdout)
        self.assertIn("--formula pandoc", result.stdout)
        result = self.run_install(code='OS=macos; DRY_RUN=true; install_packages')
        self.assertNotIn("--cask", result.stdout)
        self.assertNotIn("--formula peco", result.stdout)
        self.assertNotIn("--formula pandoc", result.stdout)

    def test_unknown_option_fails_before_writes(self):
        result = self.run_install("--dryrun", success=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(list(self.user_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
