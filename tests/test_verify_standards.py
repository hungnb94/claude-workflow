#!/usr/bin/env python3
"""
Unit tests for scripts/verify-standards.py.
The pure parser layer is tested with strings.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("verify_standards", ROOT_DIR / "scripts" / "verify-standards.py")
vs = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = vs
spec.loader.exec_module(vs)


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

    def test_version_without_library_marker_is_not_required(self):
        self.assertEqual(vs.source_problems(self.source("1. Docs. Accessed 2026-11-20")), [])


class TestHasContents(unittest.TestCase):

    def test_contents_as_first_section(self):
        self.assertTrue(vs.has_contents("# Title\n\nIntro.\n\n## Contents\n\n- A\n\n## A\n"))

    def test_contents_after_another_section_does_not_count(self):
        self.assertFalse(vs.has_contents("# Title\n\n## A\n\ntext\n\n## Contents\n"))

    def test_no_contents(self):
        self.assertFalse(vs.has_contents("# Title\n\n## A\n"))


if __name__ == "__main__":
    unittest.main()
