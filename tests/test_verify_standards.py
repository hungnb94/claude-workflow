#!/usr/bin/env python3
"""
Unit tests for scripts/verify-standards.py.
The pure parser layer is tested with strings, the checks with temporary repos.
"""

import contextlib
import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("verify_standards", ROOT_DIR / "scripts" / "verify-standards.py")
vs = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = vs
spec.loader.exec_module(vs)
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import standards_lib  # noqa: E402


class TestParseSources(unittest.TestCase):

    def test_single_line_sources_keep_number_and_line(self):
        text = "# Title\n\n1. First - url. Accessed 2026-11-20\n2. Second\n"
        sources = vs.parse_sources(text)
        self.assertEqual([(s.number, s.line) for s in sources], [(1, 3), (2, 4)])
        self.assertIn("Accessed 2026-11-20", sources[0].text)

    def test_indented_continuation_lines_belong_to_the_source(self):
        text = "1. First -\n    more text\n    Accessed 2026-11-20\n2. Second\n"
        sources = vs.parse_sources(text)
        self.assertEqual(len(sources), 2)
        self.assertIn("Accessed 2026-11-20", sources[0].text)
        self.assertNotIn("Accessed", sources[1].text)

    def test_blank_or_unindented_line_ends_the_source(self):
        text = "1. First\n\nAccessed 2026-11-20\n"
        sources = vs.parse_sources(text)
        self.assertNotIn("Accessed", sources[0].text)

    def test_table_rows_are_not_sources(self):
        text = "| ID | Principle |\n|---|---|\n| C1 | Check |\n"
        self.assertEqual(vs.parse_sources(text), [])

    def test_only_sources_section_is_parsed_when_present(self):
        text = (
            "# References\n\nSteps:\n\n1. Read the rules\n\n## Sources\n\n"
            "1. First. Accessed 2026-11-20\n2. Second\n\n## Notes\n\n3. Not a source\n"
        )
        sources = vs.parse_sources(text)
        self.assertEqual([(s.number, s.line) for s in sources], [(1, 9), (2, 10)])
        self.assertIn("First", sources[0].text)


class TestExtractCitations(unittest.TestCase):

    def test_single_and_list_citations_with_line_numbers(self):
        text = "Rule one. [1]\nRule two. [13,12]\nRule three. [2, 4]\n"
        self.assertEqual(
            vs.extract_citations(text),
            [(1, 1), (2, 13), (2, 12), (3, 2), (3, 4)],
        )

    def test_inline_code_is_ignored(self):
        text = "Source of a rule (number `[n]` or `[7]` at the end)\nRule. [3]\n"
        self.assertEqual(vs.extract_citations(text), [(2, 3)])

    def test_fenced_code_block_is_ignored(self):
        text = "Rule. [1]\n```kotlin\nval a = list[0]\nval b = [5]\n```\nRule. [2]\n"
        self.assertEqual(vs.extract_citations(text), [(1, 1), (6, 2)])

    def test_links_and_checkboxes_are_not_citations(self):
        text = "- [x] done\nSee [docs](https://example.com).\n"
        self.assertEqual(vs.extract_citations(text), [])


class TestPrinciples(unittest.TestCase):

    def test_extract_principle_ids_with_line_numbers(self):
        text = "Rule. (C1)\nOther (P2) and (L1).\nNot code `(X9)`.\n"
        self.assertEqual(vs.extract_principle_ids(text), [(1, "C1"), (2, "P2"), (2, "L1")])

    def test_extract_principle_ids_from_id_list(self):
        text = "Rule. (C4, P3)\nOther (C2,L1).\n"
        self.assertEqual(
            vs.extract_principle_ids(text),
            [(1, "C4"), (1, "P3"), (2, "C2"), (2, "L1")],
        )

    def test_parse_principles_reads_ids_from_table(self):
        text = (
            "# References\n\n## Principles\n\n| ID | Principle | Support |\n|---|---|---|\n"
            "| C1 | Check | 6/6 |\n| P2 | Machine | 3/6 |\n\n## Sources\n\n1. A. Accessed 2026-11-20\n"
        )
        self.assertEqual(vs.parse_principles(text), {"C1", "P2"})

    def test_parse_principles_without_section_is_empty(self):
        self.assertEqual(vs.parse_principles("1. A source\n"), set())


class TestSourceProblems(unittest.TestCase):

    def source(self, text):
        return vs.Source(number=1, line=1, text=text)

    def test_complete_source_has_no_problem(self):
        self.assertEqual(vs.source_problems(self.source("1. A - url. Accessed 2026-11-20")), [])

    def test_missing_accessed_is_a_problem(self):
        problems = vs.source_problems(self.source("1. A - url"))
        self.assertEqual(len(problems), 1)
        self.assertIn("Accessed", problems[0])

    def test_invalid_access_date_is_a_problem(self):
        problems = vs.source_problems(self.source("1. A - url. Accessed 2026-13-45"))
        self.assertEqual(len(problems), 1)
        self.assertIn("2026-13-45", problems[0])

    def test_publication_date_is_not_an_access_date(self):
        problems = vs.source_problems(self.source("1. Anthropic - Best practices (2026-11). <url>"))
        self.assertEqual(len(problems), 1)
        self.assertIn("Accessed", problems[0])

    def test_library_without_version_is_a_problem(self):
        problems = vs.source_problems(
            self.source("1. Orbit\n    Library: org.orbit-mvi:orbit-core. Accessed 2026-11-20")
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("Version", problems[0])

    def test_library_with_version_passes(self):
        text = "1. Orbit\n    Library: org.orbit-mvi:orbit-core, Version 10.0.0. Accessed 2026-11-20"
        self.assertEqual(vs.source_problems(self.source(text)), [])

    def test_library_with_two_part_version_is_a_problem(self):
        text = "1. Orbit\n    Library: org.orbit-mvi:orbit-core, Version 1.2. Accessed 2026-11-20"
        problems = vs.source_problems(self.source(text))
        self.assertEqual(len(problems), 1)
        self.assertIn("Version", problems[0])

    def test_version_without_library_marker_is_not_required(self):
        self.assertEqual(vs.source_problems(self.source("1. Docs. Accessed 2026-11-20")), [])


class TestHasContents(unittest.TestCase):

    def test_contents_as_first_section(self):
        self.assertTrue(vs.has_contents("# Title\n\nIntro.\n\n## Contents\n\n- A\n\n## A\n"))

    def test_contents_after_another_section_does_not_count(self):
        self.assertFalse(vs.has_contents("# Title\n\n## A\n\ntext\n\n## Contents\n"))

    def test_no_contents(self):
        self.assertFalse(vs.has_contents("# Title\n\n## A\n"))


GOOD_REFERENCES = (
    "# Sources\n\n"
    "1. Docs - url.\n    Accessed 2026-11-20\n"
    "2. Lib - url.\n    Library: com.example:lib, Version 1.2.3. Accessed 2026-11-20\n"
)


class TestChecks(unittest.TestCase):

    def setUp(self):
        self.repo_root = Path(tempfile.mkdtemp())
        self.write("good-standards/SKILL.md", "# Good\n\nRule. [1]\nRule. [1,2]\n")
        self.write("good-standards/references.md", GOOD_REFERENCES)

    def tearDown(self):
        shutil.rmtree(self.repo_root)

    def write(self, rel, content):
        path = self.repo_root / "skills" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def run_check(self, check):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = check(self.repo_root)
        return result, out.getvalue()

    def run_main(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT_DIR / "scripts" / "verify-standards.py"), "--repo-root", str(self.repo_root), *args],
            capture_output=True,
            text=True,
        )

    def test_valid_repo_passes_every_check(self):
        result = self.run_main()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("[SUMMARY]", result.stdout)

    def test_citation_without_source_fails_with_file_and_line(self):
        self.write("good-standards/migration.md", "# Migration\n\nRule. [1,4]\n")
        ok, out = self.run_check(vs.check_citations)
        self.assertFalse(ok)
        self.assertIn("skills/good-standards/migration.md:3", out)
        self.assertEqual(self.run_main().returncode, 1)

    def test_citation_in_inline_code_is_ignored(self):
        self.write("good-standards/SKILL.md", "# Good\n\nSource number `[n]` or `[9]`. [1]\n")
        ok, _ = self.run_check(vs.check_citations)
        self.assertTrue(ok)

    def test_unknown_principle_id_fails_with_file_and_line(self):
        self.write("authoring/SKILL.md", "# Authoring\n\nRule. (C1)\nRule. (X9)\n")
        self.write(
            "authoring/references.md",
            "# References\n\n## Principles\n\n| ID | Principle |\n|---|---|\n| C1 | Check |\n\n"
            "## Sources\n\n1. A (2026-11). <url>\n    Accessed 2026-11-23\n",
        )
        ok, out = self.run_check(vs.check_principles)
        self.assertFalse(ok)
        self.assertIn("skills/authoring/SKILL.md:4", out)
        self.assertNotIn("SKILL.md:3", out)

    def test_unknown_id_in_principle_id_list_fails_with_file_and_line(self):
        self.write("authoring/SKILL.md", "# Authoring\n\nRule. (C1, C2)\nRule. (C2, X9)\n")
        self.write(
            "authoring/references.md",
            "# References\n\n## Principles\n\n| ID | Principle |\n|---|---|\n| C1 | Check |\n| C2 | Lean |\n\n"
            "## Sources\n\n1. A (2026-11). <url>\n    Accessed 2026-11-23\n",
        )
        ok, out = self.run_check(vs.check_principles)
        self.assertFalse(ok)
        self.assertIn("skills/authoring/SKILL.md:4 cites (X9)", out)
        self.assertNotIn("SKILL.md:3", out)

    def test_principle_id_with_empty_principles_table_fails_with_file_and_line(self):
        self.write("authoring/SKILL.md", "# Authoring\n\nRule. (C1)\n")
        self.write(
            "authoring/references.md",
            "# References\n\n## Principles\n\nTable moved.\n\n"
            "## Sources\n\n1. A (2026-11). <url>\n    Accessed 2026-11-23\n",
        )
        ok, out = self.run_check(vs.check_principles)
        self.assertFalse(ok)
        self.assertIn("skills/authoring/SKILL.md:3 cites (C1)", out)

    def test_principle_ids_are_not_checked_without_principles_table(self):
        self.write("good-standards/SKILL.md", "# Good\n\nRule (A1). [1]\n")
        ok, _ = self.run_check(vs.check_principles)
        self.assertTrue(ok)

    def test_numbered_list_outside_sources_section_is_ignored(self):
        self.write(
            "good-standards/references.md",
            "# References\n\n1. A step, not a source\n\n## Sources\n\n" + GOOD_REFERENCES.split("\n\n", 1)[1],
        )
        ok, out = self.run_check(vs.check_sources)
        self.assertTrue(ok, out)
        self.assertIn("2 source(s)", out)

    def test_source_without_accessed_fails(self):
        self.write("good-standards/references.md", GOOD_REFERENCES + "3. New - url (2026-11).\n")
        ok, out = self.run_check(vs.check_sources)
        self.assertFalse(ok)
        self.assertIn("skills/good-standards/references.md:7", out)

    def test_accessed_on_continuation_line_passes(self):
        ok, _ = self.run_check(vs.check_sources)
        self.assertTrue(ok)

    def test_library_without_version_fails(self):
        self.write(
            "good-standards/references.md",
            "1. Lib - url.\n    Library: com.example:lib. Accessed 2026-11-20\n",
        )
        ok, out = self.run_check(vs.check_sources)
        self.assertFalse(ok)
        self.assertIn("Version", out)

    def test_skill_md_of_500_lines_fails(self):
        self.write("good-standards/SKILL.md", "line\n" * 500)
        ok, out = self.run_check(vs.check_skill_size)
        self.assertFalse(ok)
        self.assertIn("skills/good-standards/SKILL.md", out)

    def test_skill_md_of_499_lines_passes(self):
        self.write("good-standards/SKILL.md", "line\n" * 499)
        ok, _ = self.run_check(vs.check_skill_size)
        self.assertTrue(ok)

    def test_long_reference_file_without_contents_fails(self):
        self.write("good-standards/guide.md", "# Guide\n\n## A\n" + "line\n" * 100)
        ok, out = self.run_check(vs.check_contents)
        self.assertFalse(ok)
        self.assertIn("skills/good-standards/guide.md", out)

    def test_long_reference_file_with_contents_passes(self):
        self.write("good-standards/guide.md", "# Guide\n\n## Contents\n\n- A\n\n## A\n" + "line\n" * 100)
        ok, _ = self.run_check(vs.check_contents)
        self.assertTrue(ok)

    def test_long_skill_md_does_not_need_contents(self):
        self.write("good-standards/SKILL.md", "# Good\n\n## A\n" + "line\n" * 150)
        ok, _ = self.run_check(vs.check_contents)
        self.assertTrue(ok)

    def test_excluded_skills_are_skipped(self):
        self.assertEqual(set(standards_lib.EXCLUDED_SKILLS), {"atomic-commit", "issue-writing", "pr-explainer"})
        for name in standards_lib.EXCLUDED_SKILLS:
            self.write(f"{name}/SKILL.md", "Rule. [7]\n")
            self.write(f"{name}/references.md", "| # | Source |\n|---|---|\n")
        self.assertEqual(self.run_main().returncode, 0)

    def test_new_skill_with_references_is_covered(self):
        self.write("new-standards/SKILL.md", "Rule. [3]\n")
        self.write("new-standards/references.md", "1. A. Accessed 2026-11-20\n")
        self.write("no-references/SKILL.md", "Rule. [3]\n")
        self.assertEqual(
            [skill.name for skill in vs.covered_skills(self.repo_root)],
            ["good-standards", "new-standards"],
        )
        result = self.run_main()
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/new-standards/SKILL.md:1", result.stdout)

    def test_list_skills_prints_covered_skill_names(self):
        self.write("atomic-commit/references.md", "| # | Source |\n")
        self.write("unsourced-standards/references.md", "- A book by an author.\n")
        result = self.run_main("--list-skills")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.split(), ["good-standards"])


class TestRealCodebase(unittest.TestCase):

    def test_real_codebase(self):
        result = subprocess.run(
            [sys.executable, str(ROOT_DIR / "scripts" / "verify-standards.py"), "--repo-root", str(ROOT_DIR)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
