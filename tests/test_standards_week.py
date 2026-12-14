#!/usr/bin/env python3
"""
Unit tests for scripts/standards_week.py.
The pure layer is tested with plain values, the CLI and the git layer with temporary repos.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import standards_week as sw  # noqa: E402


def make_skills(root, names):
    for name in names:
        skill = Path(root) / "skills" / name
        skill.mkdir(parents=True)
        (skill / "references.md").write_text("# refs\n")


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "standards_week.py"), *args],
        capture_output=True,
        text=True,
    )


class TempRoot(unittest.TestCase):

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)


class TestPickSkill(unittest.TestCase):

    SKILLS = ["alpha", "beta", "gamma"]

    def test_two_weeks_give_two_different_skills(self):
        self.assertNotEqual(
            sw.pick_skill(self.SKILLS, week=1, override=None),
            sw.pick_skill(self.SKILLS, week=2, override=None),
        )

    def test_week_wraps_around_the_list(self):
        self.assertEqual(
            sw.pick_skill(self.SKILLS, week=1, override=None),
            sw.pick_skill(self.SKILLS, week=4, override=None),
        )

    def test_order_of_input_does_not_matter(self):
        self.assertEqual(
            sw.pick_skill(["gamma", "alpha", "beta"], week=3, override=None),
            sw.pick_skill(self.SKILLS, week=3, override=None),
        )

    def test_override_wins_over_week(self):
        self.assertEqual(sw.pick_skill(self.SKILLS, week=1, override="gamma"), "gamma")

    def test_unknown_override_is_rejected(self):
        with self.assertRaises(sw.PickError):
            sw.pick_skill(self.SKILLS, week=1, override="delta")

    def test_empty_list_is_rejected(self):
        with self.assertRaises(sw.PickError):
            sw.pick_skill([], week=1, override=None)


class TestSlug(unittest.TestCase):

    def test_plain_slugs_pass(self):
        for value in ("compose", "a1", "state-hoisting-2"):
            self.assertTrue(sw.is_slug(value), value)

    def test_other_values_fail(self):
        for value in ("", "-x", "A", "a.b", "a b", "a/b", "a;b", "a_b", "$(x)"):
            self.assertFalse(sw.is_slug(value), value)


class TestPickCli(TempRoot):

    def test_new_skill_joins_the_rotation_without_code_change(self):
        make_skills(self.root, ["alpha", "beta"])
        before = sw.skill_names(self.root)
        make_skills(self.root, ["gamma"])
        self.assertEqual(before, ["alpha", "beta"])
        self.assertEqual(sw.skill_names(self.root), ["alpha", "beta", "gamma"])

    def test_excluded_skill_is_not_in_the_rotation(self):
        make_skills(self.root, ["alpha", "atomic-commit", "issue-writing", "pr-explainer"])
        self.assertEqual(sw.skill_names(self.root), ["alpha"])

    def test_list_equals_verify_standards_list_skills(self):
        make_skills(self.root, ["beta", "alpha", "atomic-commit"])
        listed = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "verify-standards.py"), "--list-skills", "--repo-root", str(self.root)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        self.assertEqual(sw.skill_names(self.root), sorted(listed))

    def test_cli_picks_by_week_from_the_fixture_root(self):
        make_skills(self.root, ["alpha", "beta"])
        first = run_cli("pick", "--repo-root", str(self.root), "--week", "1")
        second = run_cli("pick", "--repo-root", str(self.root), "--week", "2")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, "skill=beta\ntopic=\n")
        self.assertEqual(second.stdout, "skill=alpha\ntopic=\n")

    def test_cli_override_and_topic(self):
        make_skills(self.root, ["alpha", "beta"])
        result = run_cli("pick", "--repo-root", str(self.root), "--week", "1", "--skill", "alpha", "--topic", "state-2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "skill=alpha\ntopic=state-2\n")

    def test_cli_unknown_skill_exits_2(self):
        make_skills(self.root, ["alpha"])
        result = run_cli("pick", "--repo-root", str(self.root), "--skill", "nope")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("nope", result.stderr)

    def test_cli_bad_topic_exits_2(self):
        make_skills(self.root, ["alpha"])
        result = run_cli("pick", "--repo-root", str(self.root), "--topic", "a.b")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
