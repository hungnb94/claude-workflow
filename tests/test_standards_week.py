#!/usr/bin/env python3
"""
Unit tests for scripts/standards_week.py.
The pure layer is tested with plain values, the CLI and the git layer with temporary repos.
"""

import re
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


class GitRepo(TempRoot):

    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "T")
        self.git("config", "commit.gpgsign", "false")
        self.commit("init", {"README.md": "x\n", ".claude-plugin/plugin.json": '{"version": "1.0.0"}\n'})
        self.base = self.git("rev-parse", "HEAD").stdout.strip()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True)

    def commit(self, subject, files):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "--", *files)
        self.git("commit", "-q", "-m", subject)

    def check(self, *extra):
        return run_cli("check", "--repo-root", str(self.root), "--base", self.base, *extra)


class TestCheck(GitRepo):

    def test_no_commit_means_nothing_to_publish(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "publish=false\n")

    def test_only_skill_files_pass(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n", "skills/x/references.md": "b\n"})
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "publish=true\n")

    def test_file_outside_the_zone_fails(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n", "docs/notes.md": "b\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("docs/notes.md", result.stderr)

    def test_script_file_fails(self):
        self.commit("feat(x): refresh", {"scripts/standards_week.py": "print(1)\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/standards_week.py", result.stderr)

    def test_model_edit_of_a_manifest_fails(self):
        self.commit("feat(x): refresh", {".claude-plugin/plugin.json": '{"version": "1.1.0"}\n'})
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(".claude-plugin/plugin.json", result.stderr)

    def test_model_release_commit_fails(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.commit("chore(release): bump version to 1.1.0", {"skills/x/SKILL.md": "b\n"})
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("chore(release)", result.stderr)

    def test_head_can_be_another_ref(self):
        self.git("switch", "-q", "-c", "update-standards/x-y")
        self.commit("feat(x): refresh", {"scripts/evil.py": "1\n"})
        self.git("switch", "-q", "main")
        self.assertEqual(self.check().stdout, "publish=false\n")
        result = self.check("--head", "update-standards/x-y")
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/evil.py", result.stderr)


CONVENTIONAL_TITLE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9-]+\))?!?: \S.*$"
)


class TestPrTitle(unittest.TestCase):

    def test_title_has_skill_scope_and_topic(self):
        self.assertEqual(
            sw.pr_title("android-standards", "compose-state"),
            "feat(android-standards): refresh compose-state standards",
        )

    def test_title_is_a_conventional_commit_header(self):
        self.assertRegex(sw.pr_title("kmp-standards", "source-sets"), CONVENTIONAL_TITLE)

    def test_long_topic_is_cut_to_72_characters(self):
        title = sw.pr_title("android-standards", "a" * 80)
        self.assertLessEqual(len(title), 72)
        self.assertRegex(title, CONVENTIONAL_TITLE)
        self.assertTrue(title.startswith("feat(android-standards): refresh a"))
        self.assertTrue(title.endswith(" standards"))

    def test_cut_topic_does_not_end_with_a_dash(self):
        skill = "android-standards"
        room = 72 - len(sw.pr_title(skill, ""))
        topic = "a" * (room - 1) + "-" + "b" * 10
        title = sw.pr_title(skill, topic)
        self.assertNotIn("- standards", title)
        self.assertLessEqual(len(title), 72)


class TestBranchTopic(unittest.TestCase):

    def test_topic_is_what_follows_the_skill(self):
        self.assertEqual(sw.branch_topic("update-standards/kmp-standards-source-sets", "kmp-standards"), "source-sets")

    def test_wrong_prefix_is_rejected(self):
        for branch in ("main", "feature/x", "update-standards/other-topic", "update-standards/kmp-standards"):
            self.assertIsNone(sw.branch_topic(branch, "kmp-standards"), branch)

    def test_topic_that_is_not_a_slug_is_rejected(self):
        for branch in ("update-standards/kmp-standards-v1.2", "update-standards/kmp-standards-", "update-standards/kmp-standards-A"):
            self.assertIsNone(sw.branch_topic(branch, "kmp-standards"), branch)


class TestPrMetaCli(GitRepo):

    def meta(self, skill="x-standards"):
        return run_cli("pr-meta", "--repo-root", str(self.root), "--skill", skill)

    def test_reads_the_current_branch(self):
        self.git("switch", "-q", "-c", "update-standards/x-standards-state-hoisting")
        result = self.meta()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            "branch=update-standards/x-standards-state-hoisting\n"
            "topic=state-hoisting\n"
            "title=feat(x-standards): refresh state-hoisting standards\n",
        )

    def test_wrong_branch_exits_1(self):
        result = self.meta()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_topic_with_a_dot_exits_1(self):
        self.git("switch", "-q", "-c", "update-standards/x-standards-v1.2")
        result = self.meta()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")


class TestReleaseProblem(unittest.TestCase):

    def test_one_last_matching_release_commit_is_fine(self):
        self.assertEqual(sw.release_problem(["feat(x): a", "chore(release): bump version to 1.2.0"], "1.2.0"), None)

    def test_no_release_commit(self):
        self.assertIn("exactly one", sw.release_problem(["feat(x): a"], "1.2.0"))

    def test_two_release_commits(self):
        subjects = ["chore(release): bump version to 1.2.0"] * 2
        self.assertIn("exactly one", sw.release_problem(subjects, "1.2.0"))

    def test_release_commit_must_be_last(self):
        subjects = ["chore(release): bump version to 1.2.0", "feat(x): a"]
        self.assertIn("last", sw.release_problem(subjects, "1.2.0"))

    def test_subject_without_version(self):
        self.assertIn("subject", sw.release_problem(["chore(release): bump version to "], "1.2.0"))

    def test_subject_version_must_match_manifest(self):
        self.assertIn("subject", sw.release_problem(["chore(release): bump version to 1.1.0"], "1.2.0"))


class TestVersionAndVerifyRelease(GitRepo):

    def bump(self, subject="chore(release): bump version to 1.1.0", version="1.1.0"):
        self.commit(subject, {".claude-plugin/plugin.json": '{"version": "%s"}\n' % version})

    def verify(self):
        return run_cli("verify-release", "--repo-root", str(self.root), "--base", self.base)

    def test_version_reads_plugin_json(self):
        result = run_cli("version", "--repo-root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "version=1.0.0\n")

    def test_version_without_the_file_exits_1(self):
        (self.root / ".claude-plugin" / "plugin.json").unlink()
        result = run_cli("version", "--repo-root", str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_version_without_the_key_exits_1(self):
        (self.root / ".claude-plugin" / "plugin.json").write_text("{}\n")
        self.assertEqual(run_cli("version", "--repo-root", str(self.root)).returncode, 1)

    def test_good_release_prints_the_version(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.bump()
        result = self.verify()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "version=1.1.0\n")

    def test_no_bump_exits_1(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.assertEqual(self.verify().returncode, 1)

    def test_two_bumps_exit_1(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.bump()
        self.bump("chore(release): bump version to 1.2.0", "1.2.0")
        self.assertEqual(self.verify().returncode, 1)

    def test_bump_not_last_exits_1(self):
        self.bump()
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.assertEqual(self.verify().returncode, 1)

    def test_subject_missing_the_version_exits_1(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.bump("chore(release): bump version to ")
        self.assertEqual(self.verify().returncode, 1)

    def test_subject_version_differs_from_manifest_exits_1(self):
        self.commit("feat(x): refresh", {"skills/x/SKILL.md": "a\n"})
        self.bump("chore(release): bump version to 1.1.0", "1.5.0")
        self.assertEqual(self.verify().returncode, 1)

    def test_file_outside_the_zone_exits_1(self):
        self.commit("feat(x): refresh", {"scripts/evil.py": "1\n"})
        self.bump()
        result = self.verify()
        self.assertEqual(result.returncode, 1)
        self.assertIn("scripts/evil.py", result.stderr)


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
