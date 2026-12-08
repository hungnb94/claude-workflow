#!/usr/bin/env python3
"""
Unit tests for scripts/standards_diff.py.
The pure layer is tested with strings, the git layer with temporary repos.
"""

import sys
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

    def test_new_file_counts_every_rule_as_added(self):
        self.assertEqual(
            [c.kind for c in self.changes(BASE_RULES, base="")],
            ["added", "added"],
        )


if __name__ == "__main__":
    unittest.main()
