#!/usr/bin/env python3
"""Tests for hooks/ktdelta-format.sh and its hooks.json entry using a fake ktdelta on an isolated PATH."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = ROOT_DIR / "hooks" / "ktdelta-format.sh"
HOOKS_JSON = ROOT_DIR / "hooks" / "hooks.json"
SH = shutil.which("sh")
TOOLS = ("cat", "grep", "mkdir")
INSTALL_COMMAND = "curl -fsSL https://github.com/hungnb94/ktdelta/releases/latest/download/install.sh | sh"


class KtdeltaHookCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "bin"
        self.home = self.tmp / "home"
        self.markers = self.tmp / "markers"
        self.log = self.tmp / "calls.log"
        for folder in (self.bin, self.home, self.markers):
            folder.mkdir()
        for tool in TOOLS:
            real = shutil.which(tool)
            if real is None:
                self.skipTest(f"{tool} not available")
            (self.bin / tool).symlink_to(real)

    def fake_ktdelta(self, folder=None, exit_code=0, stderr="", stdout=""):
        folder = folder or self.bin
        folder.mkdir(parents=True, exist_ok=True)
        (self.tmp / "stderr").write_text(stderr, encoding="utf-8")
        (self.tmp / "stdout").write_text(stdout, encoding="utf-8")
        path = folder / "ktdelta"
        path.write_text(
            "#!/bin/sh\n"
            f'printf \'%s\\n\' "$0 $*" >> "{self.log}"\n'
            f'cat > "{self.tmp}/stdin"\n'
            f'cat "{self.tmp}/stdout"\n'
            f'cat "{self.tmp}/stderr" >&2\n'
            f"exit {exit_code}\n",
            encoding="utf-8",
        )
        path.chmod(0o755)
        return path

    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def run_hook(self, payload, session="s1", **env):
        base = {"PATH": str(self.bin), "HOME": str(self.home), "TMPDIR": str(self.markers)}
        if session is not None:
            base["CLAUDE_CODE_SESSION_ID"] = session
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run(
            [SH, str(SCRIPT)], input=stdin, env={**base, **env},
            capture_output=True, text=True, timeout=10,
        )

    def payload(self, file_path="/proj/App.kt", **tool_input):
        return {"cwd": "/proj", "tool_input": {"file_path": file_path, **tool_input}}

    def assertSilent(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class TestFormat(KtdeltaHookCase):
    def test_event_is_passed_to_ktdelta_unchanged(self):
        ktdelta = self.fake_ktdelta()
        event = json.dumps(self.payload(new_string='val a = "é\\n"'))
        self.assertSilent(self.run_hook(event))
        self.assertEqual(self.calls(), [f"{ktdelta} hook claude"])
        self.assertEqual((self.tmp / "stdin").read_text(encoding="utf-8"), event)

    def test_install_folder_is_used_when_not_on_path(self):
        ktdelta = self.fake_ktdelta(self.home / ".local" / "bin")
        self.assertSilent(self.run_hook(self.payload()))
        self.assertEqual(self.calls(), [f"{ktdelta} hook claude"])

    def test_path_wins_over_install_folder(self):
        self.fake_ktdelta(self.home / ".local" / "bin")
        on_path = self.fake_ktdelta()
        self.run_hook(self.payload())
        self.assertEqual(self.calls(), [f"{on_path} hook claude"])


class TestFlag(KtdeltaHookCase):
    def test_off_values_skip_ktdelta(self):
        self.fake_ktdelta()
        for env in (
            {"CLAUDE_WORKFLOW_KTDELTA": "off"},
            {"CLAUDE_WORKFLOW_KTDELTA": "0"},
            {"CLAUDE_WORKFLOW_KTLINT": "off"},
            {"CLAUDE_WORKFLOW_KTDELTA": "on", "CLAUDE_WORKFLOW_KTLINT": "off"},
        ):
            with self.subTest(env=env):
                self.assertSilent(self.run_hook(self.payload(), **env))
        self.assertEqual(self.calls(), [])

    def test_other_values_run_ktdelta(self):
        self.fake_ktdelta()
        cases = (
            {"CLAUDE_WORKFLOW_KTDELTA": ""},
            {"CLAUDE_WORKFLOW_KTDELTA": "on"},
            {"CLAUDE_WORKFLOW_KTDELTA": "1"},
            {"CLAUDE_WORKFLOW_KTLINT": "file"},
            {"CLAUDE_WORKFLOW_KTLINT": "changed"},
        )
        for env in cases:
            with self.subTest(env=env):
                self.assertSilent(self.run_hook(self.payload(), **env))
        self.assertEqual(len(self.calls()), len(cases))


class TestReport(KtdeltaHookCase):
    def test_syntax_error_is_sent_to_claude(self):
        error = "/proj/App.kt:4:1: expecting an expression\n"
        self.fake_ktdelta(exit_code=2, stderr=error)
        result = self.run_hook(self.payload())
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, "", error))

    def test_environment_errors_are_silent(self):
        for error in (
            "/proj/App.kt: git: fatal: not a git repository (or any of the parent directories): .git\n",
            "/proj/App.kt: cannot write: Permission denied (os error 13)\n",
            "malformed hook input: expected value at line 1 column 1\n",
            "",
        ):
            with self.subTest(error=error):
                self.fake_ktdelta(exit_code=2, stderr=error)
                self.assertSilent(self.run_hook(self.payload()))

    def test_crash_is_silent(self):
        self.fake_ktdelta(exit_code=101, stderr="thread 'main' panicked at src/main.rs:1:1:\n")
        self.assertSilent(self.run_hook(self.payload()))

    def test_ktdelta_stdout_is_not_read_as_a_hook_decision(self):
        self.fake_ktdelta(stdout='{"continue": false}\n')
        self.assertSilent(self.run_hook(self.payload()))


class TestMissingKtdelta(KtdeltaHookCase):
    def assertReminds(self, result):
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        output = json.loads(result.stdout)
        self.assertEqual(list(output), ["systemMessage"])
        self.assertIn(INSTALL_COMMAND, output["systemMessage"])
        self.assertIn("CLAUDE_WORKFLOW_KTDELTA=off", output["systemMessage"])

    def test_user_is_reminded_once_per_session(self):
        self.assertReminds(self.run_hook(self.payload()))
        self.assertSilent(self.run_hook(self.payload("/proj/Other.kt")))
        self.assertReminds(self.run_hook(self.payload(), session="s2"))

    def test_missing_session_id_still_reminds_once(self):
        self.assertReminds(self.run_hook(self.payload(), session=None))
        self.assertSilent(self.run_hook(self.payload(), session=None))

    def test_spaced_json_and_paths_are_recognised(self):
        self.assertReminds(self.run_hook('{ "tool_input" : { "file_path" : "/my proj/App.kt" } }'))
        self.assertReminds(self.run_hook('{"tool_input":{"file_path":"/p/App.kt"}}', session="s2"))

    def test_non_kotlin_edit_does_not_use_up_the_reminder(self):
        mention = '"file_path": "/proj/App.kt"'
        for payload in (
            self.payload("/proj/build.gradle.kts"),
            self.payload("/proj/notes.md", new_string=mention),
            {"tool_input": {}},
            "not json",
            "",
        ):
            with self.subTest(payload=payload):
                self.assertSilent(self.run_hook(payload))
        self.assertReminds(self.run_hook(self.payload()))

    def test_flag_off_does_not_remind(self):
        self.assertSilent(self.run_hook(self.payload(), CLAUDE_WORKFLOW_KTDELTA="off"))

    def test_unwritable_marker_folder_is_silent(self):
        self.assertSilent(self.run_hook(self.payload(), TMPDIR=str(self.tmp / "missing")))

    def test_non_executable_or_folder_in_install_folder_is_missing(self):
        installed = self.home / ".local" / "bin" / "ktdelta"
        self.fake_ktdelta(installed.parent).chmod(0o644)
        self.assertReminds(self.run_hook(self.payload()))
        installed.unlink()
        installed.mkdir()
        self.assertReminds(self.run_hook(self.payload(), session="s2"))


class TestRealKtdelta(unittest.TestCase):
    def setUp(self):
        if not shutil.which("ktdelta") or not shutil.which("git"):
            self.skipTest("ktdelta or git not available")
        self.proj = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.proj, ignore_errors=True)
        self.env = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": str(self.proj.parent),
        }
        self.env.pop("CLAUDE_WORKFLOW_KTDELTA", None)
        self.env.pop("CLAUDE_WORKFLOW_KTLINT", None)

    def git(self, *args):
        identity = ("-c", "user.name=Test", "-c", "user.email=test@example.com")
        subprocess.run(["git", *identity, *args], cwd=self.proj, env=self.env, check=True, capture_output=True)

    def edit(self, name, content):
        path = self.proj / name
        path.write_text(content, encoding="utf-8")
        result = subprocess.run(
            [SH, str(SCRIPT)], input=json.dumps({"cwd": str(self.proj), "tool_input": {"file_path": str(path)}}),
            env=self.env, capture_output=True, text=True, timeout=10,
        )
        return result, path.read_text(encoding="utf-8")

    def test_only_changed_lines_are_formatted(self):
        self.git("init", "-q")
        (self.proj / "App.kt").write_text("fun old( a:Int )  = a\n\nfun new() = 1\n", encoding="utf-8")
        self.git("add", "App.kt")
        self.git("commit", "-qm", "init")
        result, content = self.edit("App.kt", "fun old( a:Int )  = a\n\nfun new( b:Int )  = 1\n")
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual(content, "fun old( a:Int )  = a\n\nfun new(b: Int) = 1\n")

    def test_untracked_file_is_formatted_whole(self):
        self.git("init", "-q")
        result, content = self.edit("New.kt", "fun a( b:Int )  = 1\n\nfun c( d:Int )  = 1\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(content, "fun a(b: Int) = 1\n\nfun c(d: Int) = 1\n")

    def test_syntax_error_is_reported_and_keeps_the_file(self):
        self.git("init", "-q")
        broken = "fun a( b:Int )  =\n}}\n"
        result, content = self.edit("Bad.kt", broken)
        self.assertEqual(result.returncode, 2)
        self.assertRegex(result.stderr, r"Bad\.kt:2:1: ")
        self.assertEqual(content, broken)

    def test_files_ktdelta_does_not_handle_are_left_alone(self):
        for name in ("Outside.kt", "build.gradle.kts"):
            with self.subTest(name=name):
                result, content = self.edit(name, "val  x=1\n")
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
                self.assertEqual(content, "val  x=1\n")


class TestHooksConfig(unittest.TestCase):
    def test_post_tool_use_entry(self):
        entries = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].get("matcher"), "Edit|Write|MultiEdit")
        self.assertEqual(len(entries[0]["hooks"]), 1)
        hook = entries[0]["hooks"][0]
        self.assertEqual(hook["type"], "command")
        self.assertEqual(hook["command"], 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/ktdelta-format.sh"')
        self.assertTrue(0 < hook["timeout"] <= 30)
        self.assertNotIn("async", hook)

    def test_script_shebang_and_mode(self):
        self.assertEqual(SCRIPT.read_text(encoding="utf-8").splitlines()[0], "#!/bin/sh")
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
