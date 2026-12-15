#!/usr/bin/env python3
"""
Unit tests for scripts/standards_diff.py.
The pure layer is tested with strings, the git layer with temporary repos.
"""

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import standards_diff as sd  # noqa: E402

BASE_RULES = (
    "# Rules\n\n"
    "- Keep A. [1]\n"
    "- Keep B,\n"
    "  across two lines. [2]\n"
    "- Plain advice with no source.\n"
)


class TestRuleChanges(unittest.TestCase):

    def changes(self, head, base=BASE_RULES):
        return sd.rule_changes("skills/x/SKILL.md", base, head)

    def test_no_change_gives_nothing(self):
        self.assertEqual(self.changes(BASE_RULES), [])

    def test_new_cited_item_is_added(self):
        head = BASE_RULES + "- Do C. [1, 3]\n"
        self.assertEqual(
            self.changes(head),
            [sd.RuleChange("skills/x/SKILL.md", "added", 7, (1, 3))],
        )

    def test_changed_continuation_line_edits_the_item_at_its_first_line(self):
        head = BASE_RULES.replace("across two lines. [2]", "across two lines now. [2,4]")
        self.assertEqual(
            self.changes(head),
            [sd.RuleChange("skills/x/SKILL.md", "edited", 4, (2, 4))],
        )

    def test_removed_cited_item_is_deleted_with_base_line(self):
        head = BASE_RULES.replace("- Keep A. [1]\n", "")
        self.assertEqual(
            self.changes(head),
            [sd.RuleChange("skills/x/SKILL.md", "deleted", 3, (1,))],
        )

    def test_item_without_citation_on_either_side_is_ignored(self):
        head = BASE_RULES.replace("no source.", "no source at all.") + "- Another plain item.\n"
        self.assertEqual(self.changes(head), [])

    def test_item_that_gains_a_citation_is_edited(self):
        head = BASE_RULES.replace("no source.", "a source. [3]")
        self.assertEqual(
            self.changes(head),
            [sd.RuleChange("skills/x/SKILL.md", "edited", 6, (3,))],
        )

    def test_numbered_items_are_rules(self):
        base = "1. **First.**\n   Body. (C1) [1]\n"
        head = "1. **First.**\n   Body changed. (C1) [1]\n2. Second. [2]\n"
        self.assertEqual(
            [(c.kind, c.line) for c in sd.rule_changes("p", base, head)],
            [("edited", 1), ("added", 3)],
        )

    def test_fenced_and_inline_code_are_not_rules(self):
        head = BASE_RULES + "```\n- Fake item. [9]\n```\n- Uses `a[1]` only.\n"
        self.assertEqual(self.changes(head), [])

    def test_item_citing_only_a_principle_id_is_a_rule(self):
        base = BASE_RULES + "- Principle rule. (C1)\n"
        head = BASE_RULES + "- Principle rule changed. (C1, P2)\n- New principle rule. (C3)\n"
        self.assertEqual(
            self.changes(head, base=base),
            [
                sd.RuleChange("skills/x/SKILL.md", "edited", 7, ()),
                sd.RuleChange("skills/x/SKILL.md", "added", 8, ()),
            ],
        )

    def test_deleted_principle_id_rule_is_counted(self):
        base = BASE_RULES + "- Principle rule. (C1)\n"
        self.assertEqual(
            self.changes(BASE_RULES, base=base),
            [sd.RuleChange("skills/x/SKILL.md", "deleted", 7, ())],
        )

    def test_paragraph_citing_a_principle_id_is_a_rule(self):
        base = BASE_RULES + "\nA prose paragraph\nthat states a rule. (P2)\n"
        head = BASE_RULES + "\nA prose paragraph\nthat states a changed rule. (P2)\n"
        self.assertEqual(
            self.changes(head, base=base),
            [sd.RuleChange("skills/x/SKILL.md", "edited", 8, ())],
        )

    def test_paragraph_citing_sources_is_a_rule(self):
        head = BASE_RULES + "\nA new paragraph rule. [1, 2, 3]\n"
        self.assertEqual(
            self.changes(head),
            [sd.RuleChange("skills/x/SKILL.md", "added", 8, (1, 2, 3))],
        )

    def test_paragraph_without_citation_headings_and_tables_are_not_rules(self):
        head = (
            BASE_RULES
            + "\nPlain prose, changed.\n\n## Heading (P2)\n\n| a | (P2) [1] |\n|---|---|\n"
        )
        self.assertEqual(self.changes(head), [])

    def test_paragraph_after_a_list_item_is_its_own_block(self):
        base = "- Item. [1]\nParagraph. (P2)\n"
        head = "- Item. [1]\nParagraph changed. (P2)\n"
        self.assertEqual(
            [(c.kind, c.line) for c in sd.rule_changes("p", base, head)],
            [("edited", 2)],
        )

    def test_fence_splits_a_paragraph(self):
        base = "Before. (P2)\n```\ncode\n```\nAfter. (P3)\n"
        head = "Before. (P2)\n```\ncode\n```\nAfter changed. (P3)\n"
        self.assertEqual(
            [(c.kind, c.line) for c in sd.rule_changes("p", base, head)],
            [("edited", 5)],
        )

    def test_new_file_counts_every_rule_as_added(self):
        self.assertEqual(
            [c.kind for c in self.changes(BASE_RULES, base="")],
            ["added", "added"],
        )


def refs(*entries):
    lines = ["# Sources", ""]
    for number, meta in entries:
        lines += [f"{number}. Title {number} - https://example.com/{number}", f"    {meta}"]
    return "\n".join(lines) + "\n"


ORGS = {1: "Google", 2: "JetBrains", 3: "Square", 4: "google ", 5: "Google"}
BASE_REFS = refs(*((n, f"Org: {org}. Accessed 2026-11-20") for n, org in ORGS.items()))


class TestPolicyProblems(unittest.TestCase):

    def problems(self, changes, head_refs=BASE_REFS, base_refs=BASE_REFS):
        return sd.policy_problems(
            changes,
            {"skills/x": sd.parse_sources(base_refs)},
            {"skills/x": sd.parse_sources(head_refs)},
        )

    def rule(self, *citations, kind="added", line=3):
        return sd.RuleChange("skills/x/SKILL.md", kind, line, citations)

    def test_constants(self):
        self.assertEqual((sd.MIN_SOURCES, sd.MIN_ORGS, sd.MAX_CHANGES), (3, 2, 10))

    def test_no_change_passes(self):
        self.assertEqual(self.problems([]), [])

    def test_three_sources_from_two_orgs_pass(self):
        self.assertEqual(self.problems([self.rule(1, 2, 5), self.rule(1, 2, 3, kind="edited")]), [])

    def test_too_few_sources_fails_with_path_and_line(self):
        problems = self.problems([self.rule(1, 2, line=7)])
        self.assertEqual(len(problems), 1)
        self.assertIn("skills/x/SKILL.md:7", problems[0])
        self.assertIn("2 source(s)", problems[0])

    def test_citation_of_missing_source_does_not_count(self):
        problems = self.problems([self.rule(1, 2, 9)])
        self.assertEqual(len(problems), 1)
        self.assertIn("2 source(s)", problems[0])

    def test_one_org_fails_even_with_case_and_space_differences(self):
        problems = self.problems([self.rule(1, 4, 5)])
        self.assertEqual(len(problems), 1)
        self.assertIn("1 organization(s)", problems[0])

    def test_cited_source_without_org_fails(self):
        head = BASE_REFS + "6. Title 6 - url\n    Accessed 2026-11-20\n"
        problems = self.problems([self.rule(1, 2, 6)], head_refs=head, base_refs=head)
        self.assertEqual(len(problems), 1)
        self.assertIn("source 6", problems[0])
        self.assertIn("Org:", problems[0])

    def test_one_official_deprecation_notice_is_enough(self):
        head = BASE_REFS + "6. Title 6 - url\n    Org: Google. Official deprecation notice. Accessed 2026-12-08\n"
        self.assertEqual(self.problems([self.rule(6)], head_refs=head), [])

    def test_added_rule_with_only_a_principle_id_fails_the_threshold(self):
        problems = self.problems([self.rule(line=8)])
        self.assertEqual(len(problems), 1)
        self.assertIn("skills/x/SKILL.md:8", problems[0])
        self.assertIn("0 source(s)", problems[0])
        self.assertIn("as [n]", problems[0])

    def test_org_in_the_title_does_not_count(self):
        head = BASE_REFS + "6. Org: Google. Notes - url\n    Accessed 2026-12-08\n"
        problems = self.problems([self.rule(1, 2, 6)], head_refs=head, base_refs=head)
        self.assertEqual(len(problems), 1)
        self.assertIn("source 6", problems[0])
        self.assertIn("Org:", problems[0])

    def test_org_name_with_a_period_is_read_whole(self):
        head = BASE_REFS + (
            "6. Title 6 - url\n    Org: J. Smith. Accessed 2026-12-08\n"
            "7. Title 7 - url\n    Org: J. Smith. Library: a:b, Version 1.0.0. Accessed 2026-12-08\n"
            "8. Title 8 - url\n    Org: J. Doe.\n"
        )
        sources = {s.number: s for s in sd.parse_sources(head)}
        self.assertEqual([sd._org(sources[n]) for n in (6, 7, 8)], ["j. smith", "j. smith", "j. doe"])
        self.assertEqual(self.problems([self.rule(6, 7, 8)], head_refs=head), [])

    def test_deprecation_phrase_in_the_title_does_not_count(self):
        head = BASE_REFS + "6. Official deprecation notice policy - url\n    Org: Google. Accessed 2026-12-08\n"
        problems = self.problems([self.rule(6)], head_refs=head)
        self.assertEqual(len(problems), 1)
        self.assertIn("1 source(s)", problems[0])

    def test_deleted_rule_needs_no_sources(self):
        self.assertEqual(self.problems([self.rule(kind="deleted")]), [])

    def test_new_source_without_org_fails(self):
        head = BASE_REFS + "6. Title 6 - url\n    Accessed 2026-12-08\n"
        problems = self.problems([], head_refs=head)
        self.assertEqual(len(problems), 1)
        self.assertIn("skills/x/references.md:13", problems[0])
        self.assertIn("source 6", problems[0])

    def test_edited_source_without_org_fails(self):
        base = BASE_REFS + "6. Title 6 - url\n    Accessed 2026-11-20\n"
        head = BASE_REFS + "6. Title 6 - new url\n    Accessed 2026-12-08\n"
        self.assertEqual(len(self.problems([], head_refs=head, base_refs=base)), 1)

    def test_untouched_old_source_without_org_passes(self):
        head = BASE_REFS + "6. Title 6 - url\n    Accessed 2026-11-20\n"
        self.assertEqual(self.problems([], head_refs=head, base_refs=head), [])

    def test_more_than_ten_changes_fails_and_deleted_rules_count(self):
        changes = [self.rule(1, 2, 3, line=n) for n in range(10)] + [self.rule(kind="deleted", line=40)]
        problems = self.problems(changes)
        self.assertEqual(len(problems), 1)
        self.assertIn("11 rule change(s)", problems[0])

    def test_ten_changes_pass(self):
        self.assertEqual(self.problems([self.rule(1, 2, 3, line=n) for n in range(10)]), [])


ORG_REFS = refs(
    (1, "Org: Google. Accessed 2026-11-20"),
    (2, "Org: JetBrains. Accessed 2026-11-20"),
    (3, "Org: Square. Accessed 2026-11-20"),
)


class TestCheckDiff(unittest.TestCase):

    def setUp(self):
        self.repo_root = Path(tempfile.mkdtemp())
        self.git("init", "-q")
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n")
        self.write("x-standards/references.md", ORG_REFS)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").strip()

    def tearDown(self):
        shutil.rmtree(self.repo_root)

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=self.repo_root, capture_output=True, text=True, check=True,
        ).stdout

    def write(self, rel, content):
        path = self.repo_root / "skills" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def run_check(self, base=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = sd.check_diff(self.repo_root, base or self.base)
        return result, out.getvalue()

    def run_main(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT_DIR / "scripts" / "verify-standards.py"), "--repo-root", str(self.repo_root), *args],
            capture_output=True,
            text=True,
        )

    def test_read_at_returns_base_text_or_empty_for_a_new_file(self):
        self.assertEqual(sd.read_at(self.repo_root, self.base, "skills/x-standards/references.md"), ORG_REFS)
        self.assertEqual(sd.read_at(self.repo_root, self.base, "skills/x-standards/new.md"), "")

    def test_no_change_passes(self):
        ok, out = self.run_check()
        self.assertTrue(ok, out)

    def test_good_new_rule_in_working_tree_passes(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n- Do B. [1,2,3]\n")
        ok, out = self.run_check()
        self.assertTrue(ok, out)

    def test_rule_with_one_source_in_a_new_file_fails(self):
        self.write("x-standards/extra.md", "# Extra\n\n- Do C. [1]\n")
        ok, out = self.run_check()
        self.assertFalse(ok)
        self.assertIn("[FAIL] skills/x-standards/extra.md:3", out)

    def test_changes_are_counted_across_files(self):
        self.write("x-standards/SKILL.md", "# X\n\n" + "".join(f"- Rule {n}. [1,2,3]\n" for n in range(6)))
        self.write("x-standards/extra.md", "".join(f"- Extra {n}. [1,2,3]\n" for n in range(5)))
        ok, out = self.run_check()
        self.assertFalse(ok)
        self.assertIn("rule change(s)", out)

    def commit_base(self, rel, rules):
        self.write(rel, rules)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "principle base")
        self.base = self.git("rev-parse", "HEAD").strip()

    def test_added_principle_id_rule_fails(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n- Check it. (C1)\n")
        ok, out = self.run_check()
        self.assertFalse(ok)
        self.assertIn("[FAIL] skills/x-standards/SKILL.md:4 added rule cites 0 source(s) as [n]", out)

    def test_principle_id_rules_count_toward_the_cap(self):
        self.commit_base("x-standards/extra.md", "# Extra\n\n- Check it. (C1)\n")
        (self.repo_root / "skills" / "x-standards" / "extra.md").unlink()
        self.write(
            "x-standards/SKILL.md",
            "# X\n\n- Keep A. [1,2,3]\n" + "".join(f"- Rule {n}. [1,2,3]\n" for n in range(10)),
        )
        ok, out = self.run_check()
        self.assertFalse(ok)
        self.assertIn("11 rule change(s)", out)

    def test_edited_principle_id_paragraph_fails_the_threshold(self):
        self.commit_base("x-standards/hooks.md", "# Hooks\n\nBlock it with a hook,\nnot with words. (P2)\n")
        self.write("x-standards/hooks.md", "# Hooks\n\nBlock it with a hook,\nnever with words. (P2)\n")
        ok, out = self.run_check()
        self.assertFalse(ok)
        self.assertIn("[FAIL] skills/x-standards/hooks.md:3 edited rule cites 0 source(s) as [n]", out)

    def test_paragraph_citing_three_sources_from_two_orgs_passes(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n\nA new paragraph rule. [1, 2, 3]\n")
        ok, out = self.run_check()
        self.assertTrue(ok, out)
        self.assertIn("1 rule change(s)", out)

    def test_unknown_base_fails(self):
        ok, out = self.run_check(base="no-such-ref")
        self.assertFalse(ok)
        self.assertIn("no-such-ref", out)

    def test_diff_base_flag_fails_on_policy_problem(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n- Do B. [1]\n")
        result = self.run_main("--diff-base", self.base)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("skills/x-standards/SKILL.md:4", result.stdout)

    def test_diff_base_flag_passes_when_policy_holds(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n- Do B. [1,2,3]\n")
        result = self.run_main("--diff-base", self.base)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Diff", result.stdout)

    def test_without_flag_the_diff_check_does_not_run(self):
        self.write("x-standards/SKILL.md", "# X\n\n- Keep A. [1,2,3]\n- Do B. [1]\n")
        result = self.run_main()
        self.assertEqual(result.returncode, 0, result.stdout)


class TestSkillNumbers(unittest.TestCase):

    SKILL_DIR = ROOT_DIR / "skills" / "update-standards"

    def numbers(self):
        rows = {}
        for line in (self.SKILL_DIR / "templates.md").read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and cells[1].isdigit():
                rows[cells[0]] = int(cells[1])
        return rows

    def test_templates_numbers_match_the_script(self):
        numbers = self.numbers()
        self.assertEqual(numbers.get("Min sources"), sd.MIN_SOURCES)
        self.assertEqual(numbers.get("Min organizations"), sd.MIN_ORGS)
        self.assertEqual(numbers.get("Max changes"), sd.MAX_CHANGES)

    def test_templates_hold_the_run_limits(self):
        numbers = self.numbers()
        for name in ("Max sources reviewed", "Suggested max turns", "Suggested max budget USD"):
            self.assertGreater(numbers.get(name, 0), 0, name)

    def test_skill_is_manual_and_short(self):
        text = (self.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertLess(len(text.splitlines()), 500)
        frontmatter = text.split("---")[1]
        self.assertIn("disable-model-invocation: true", frontmatter)
        self.assertIn("argument-hint:", frontmatter)

    def test_skill_leaves_the_bump_to_the_caller(self):
        text = (self.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("bump-version.py", text)
        self.assertIn("does not bump the version", text)
        self.assertIn("exactly once", text)

    def test_skill_topic_slug_matches_the_workflow_slug(self):
        text = (self.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`[a-z0-9-]`", text)

    def test_pr_description_step_follows_apply_and_templates_drop_the_bump_reasons(self):
        text = (self.SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("### Step 6. Write the PR description", text)
        self.assertNotIn("Step 7", text)
        templates = (self.SKILL_DIR / "templates.md").read_text(encoding="utf-8")
        self.assertNotIn("tag fetch failed", templates)


if __name__ == "__main__":
    unittest.main()
