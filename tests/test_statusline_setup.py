#!/usr/bin/env python3
"""Tests for skills/statusline-setup/statusline.sh and install.sh."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT_DIR / "skills" / "statusline-setup"
STATUSLINE = SKILL_DIR / "statusline.sh"
INSTALL = SKILL_DIR / "install.sh"
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def require(*tools):
    for tool in tools:
        if shutil.which(tool) is None:
            raise unittest.SkipTest(f"{tool} not available")


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


class StatuslineTest(TempDirTestCase):
    def setUp(self):
        require("bash", "jq", "git")
        super().setUp()
        self.project = self.tmp / "my-project"
        self.subdir = self.project / ".workflows" / "PWM-1"
        self.subdir.mkdir(parents=True)
        git = ["git", "-C", str(self.project)]
        subprocess.run(git + ["init", "-q", "-b", "feature/x"], check=True)

    def run_statusline(self, payload, **env_overrides):
        env = {**os.environ, "TMPDIR": str(self.tmp), **env_overrides}
        result = subprocess.run(
            ["bash", str(STATUSLINE)], input=json.dumps(payload).encode(), capture_output=True, env=env, check=True
        )
        return ANSI.sub("", result.stdout.decode("utf-8")).splitlines()

    def first_line(self, workspace, **extra):
        payload = {"model": {"display_name": "Opus"}, "session_id": "test", "workspace": workspace, **extra}
        return self.run_statusline(payload)[0]

    def test_context_bar_is_valid_utf8_in_c_locale(self):
        payload = {"context_window": {"used_percentage": 40}}
        bar_line = self.run_statusline(payload, LC_ALL="C", LANG="C")[1]
        self.assertIn("██████░░░░░░░░░ 40%", bar_line)

    def test_shows_project_when_bash_cwd_is_a_subfolder(self):
        line = self.first_line({"project_dir": str(self.project), "current_dir": str(self.subdir)})
        self.assertIn("📁 my-project", line)
        self.assertNotIn("PWM-1", line)

    def test_git_branch_follows_project_not_current_dir(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        line = self.first_line({"project_dir": str(self.project), "current_dir": str(outside)})
        self.assertIn("🌿 feature/x", line)

    def test_falls_back_to_current_dir_without_project_dir(self):
        line = self.first_line({"current_dir": str(self.subdir)})
        self.assertIn("📁 PWM-1", line)

    def test_falls_back_to_cwd_without_workspace(self):
        line = self.first_line({}, cwd=str(self.project))
        self.assertIn("📁 my-project", line)

    def test_ignores_trailing_slash(self):
        line = self.first_line({"project_dir": f"{self.project}/"})
        self.assertIn("📁 my-project", line)

    def test_shows_placeholder_without_any_dir(self):
        line = self.first_line({})
        self.assertIn("📁 ?", line)
        self.assertNotIn("🌿", line)


class InstallTest(TempDirTestCase):
    def setUp(self):
        require("sh", "jq")
        super().setUp()
        self.config = self.tmp / "claude"

    def install(self):
        return subprocess.run(["sh", str(INSTALL), str(self.config)], capture_output=True, text=True)

    def settings(self):
        return json.loads((self.config / "settings.json").read_text(encoding="utf-8"))

    def test_creates_script_and_settings_in_empty_dir(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        target = self.config / "statusline.sh"
        self.assertEqual(target.read_bytes(), STATUSLINE.read_bytes())
        self.assertTrue(os.access(target, os.X_OK))
        self.assertEqual(self.settings()["statusLine"]["command"], str(target))

    def test_keeps_other_settings_and_backs_up(self):
        self.config.mkdir()
        original = {"env": {"A": "1"}, "statusLine": {"type": "command", "command": "old.sh"}}
        (self.config / "settings.json").write_text(json.dumps(original), encoding="utf-8")
        (self.config / "statusline.sh").write_text("#!/bin/sh\necho old\n", encoding="utf-8")

        result = self.install()

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.settings()
        self.assertEqual(settings["env"], {"A": "1"})
        self.assertEqual(settings["statusLine"]["command"], str(self.config / "statusline.sh"))
        backups = sorted(p.name for p in self.config.glob("*.bak.*"))
        self.assertEqual(len(backups), 2, backups)
        script_backup = next(self.config.glob("statusline.sh.bak.*"))
        self.assertIn("echo old", script_backup.read_text(encoding="utf-8"))

    def test_refuses_invalid_settings_json(self):
        self.config.mkdir()
        (self.config / "settings.json").write_text("{not json", encoding="utf-8")

        result = self.install()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not valid JSON", result.stderr)
        self.assertEqual((self.config / "settings.json").read_text(encoding="utf-8"), "{not json")


if __name__ == "__main__":
    unittest.main()
