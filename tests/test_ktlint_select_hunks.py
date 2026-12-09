#!/usr/bin/env python3
"""Tests for hooks/ktlint-select-hunks.sh using sample files on an isolated PATH."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = ROOT_DIR / "hooks" / "ktlint-select-hunks.sh"
SH = shutil.which("sh")
TOOLS = ("diff", "awk", "tail")


class SelectHunksCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for tool in TOOLS:
            real = shutil.which(tool)
            if real is None:
                self.skipTest(f"{tool} not available")
            (self.bin / tool).symlink_to(real)

    def write(self, name, content):
        path = self.tmp / name
        path.write_bytes(content.encode("utf-8"))
        return path

    def run_script(self, *args):
        return subprocess.run(
            [SH, str(SCRIPT), *map(str, args)], env={"PATH": str(self.bin)},
            capture_output=True, timeout=10,
        )

    def select(self, original, formatted, ranges):
        result = self.run_script(self.write("orig.kt", original), self.write("fmt.kt", formatted), ranges)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout.decode("utf-8")


def lines(*items):
    return "".join(f"{item}\n" for item in items)


ORIGINAL = lines("a", "old  bad", "c", "new  bad", "e", "f", "old  bad2", "h")
FORMATTED = lines("a", "old bad", "c", "new bad", "e", "f", "old bad2", "h")


class TestSelection(SelectHunksCase):
    def test_identical_files_print_original(self):
        self.assertEqual(self.select(ORIGINAL, ORIGINAL, "1,8"), ORIGINAL)

    def test_only_hunks_touching_ranges_are_applied(self):
        expected = lines("a", "old  bad", "c", "new bad", "e", "f", "old  bad2", "h")
        self.assertEqual(self.select(ORIGINAL, FORMATTED, "4,4"), expected)

    def test_hunk_outside_ranges_is_skipped(self):
        self.assertEqual(self.select(ORIGINAL, FORMATTED, "5,6"), ORIGINAL)

    def test_multiple_ranges_select_multiple_hunks(self):
        expected = lines("a", "old bad", "c", "new  bad", "e", "f", "old bad2", "h")
        self.assertEqual(self.select(ORIGINAL, FORMATTED, "1,2\n7,7"), expected)

    def test_range_spanning_several_hunks_applies_all(self):
        self.assertEqual(self.select(ORIGINAL, FORMATTED, "1,8"), FORMATTED)

    def test_trailing_newline_in_ranges_is_accepted(self):
        expected = lines("a", "old  bad", "c", "new bad", "e", "f", "old  bad2", "h")
        self.assertEqual(self.select(ORIGINAL, FORMATTED, "4,4\n"), expected)

    def test_empty_ranges_print_original(self):
        self.assertEqual(self.select(ORIGINAL, FORMATTED, ""), ORIGINAL)

    def test_hunk_mixing_changed_and_old_lines_is_applied_whole(self):
        original = lines("a", "val x = foo(1,", "  2)  ", "d")
        formatted = lines("a", "val x = foo(1, 2)", "d")
        self.assertEqual(self.select(original, formatted, "2,2"), formatted)

    def test_hunk_changing_line_count_keeps_later_lines_aligned(self):
        original = lines("x  1", "b", "c", "old  2", "m", "y  3")
        formatted = lines("x", "1", "b", "c", "old 2", "m", "y", "3")
        expected = lines("x", "1", "b", "c", "old  2", "m", "y", "3")
        self.assertEqual(self.select(original, formatted, "1,1\n6,6"), expected)

    def test_hunk_at_first_line(self):
        original = lines("first  bad", "b", "old  bad")
        formatted = lines("first bad", "b", "old bad")
        self.assertEqual(self.select(original, formatted, "1,1"), lines("first bad", "b", "old  bad"))

    def test_hunk_at_last_line(self):
        original = lines("old  bad", "b", "last  bad")
        formatted = lines("old bad", "b", "last bad")
        self.assertEqual(self.select(original, formatted, "3,3"), lines("old  bad", "b", "last bad"))

    def test_insertion_next_to_range_is_applied(self):
        original = lines("a", "b", "c", "d")
        formatted = lines("a", "b", "", "c", "d")
        self.assertEqual(self.select(original, formatted, "2,2"), formatted)
        self.assertEqual(self.select(original, formatted, "3,3"), formatted)

    def test_insertion_away_from_range_is_skipped(self):
        original = lines("a", "b", "c", "d")
        formatted = lines("a", "b", "", "c", "d")
        self.assertEqual(self.select(original, formatted, "4,4"), original)

    def test_insertion_at_start_of_file(self):
        original = lines("a", "b")
        formatted = lines("header", "a", "b")
        self.assertEqual(self.select(original, formatted, "1,1"), formatted)

    def test_deletion_touching_range_is_applied(self):
        original = lines("a", "", "", "b", "x  y", "", "", "c")
        formatted = lines("a", "", "b", "x y", "", "c")
        expected = lines("a", "", "b", "x  y", "", "", "c")
        self.assertEqual(self.select(original, formatted, "2,4"), expected)

    def test_special_characters_are_kept_verbatim(self):
        original = lines('val s = "%d \\n %s"  ', "\\t", "old  bad")
        formatted = lines('val s = "%d \\n %s"', "\\t", "old bad")
        self.assertEqual(self.select(original, formatted, "1,2"), lines('val s = "%d \\n %s"', "\\t", "old  bad"))

    def test_empty_files(self):
        self.assertEqual(self.select("", "", "1,1"), "")


class TestMissingFinalNewline(SelectHunksCase):
    def test_untouched_last_line_keeps_missing_newline(self):
        original = "a  b\nc\nlast"
        formatted = "a b\nc\nlast\n"
        self.assertEqual(self.select(original, formatted, "1,1"), "a b\nc\nlast")

    def test_touched_last_line_takes_formatted_newline(self):
        original = "a  b\nc\nlast  x"
        formatted = "a b\nc\nlast x\n"
        self.assertEqual(self.select(original, formatted, "3,3"), "a  b\nc\nlast x\n")

    def test_formatted_without_newline_is_kept(self):
        original = "a\nlast  x\n"
        formatted = "a\nlast x"
        self.assertEqual(self.select(original, formatted, "2,2"), "a\nlast x")

    def test_newline_only_difference_outside_range_is_skipped(self):
        self.assertEqual(self.select("a\nb", "a\nb\n", "1,1"), "a\nb")

    def test_empty_ranges_keep_missing_newline(self):
        self.assertEqual(self.select("a\nb", "a\nb\n", ""), "a\nb")


class TestMovedLines(SelectHunksCase):
    def test_line_moved_up_takes_its_removal_along(self):
        original = lines("import a.A", "import a.B", "import a.C", "import a.Aa", "f", "old  x")
        formatted = lines("import a.A", "import a.Aa", "import a.B", "import a.C", "f", "old x")
        expected = lines("import a.A", "import a.Aa", "import a.B", "import a.C", "f", "old  x")
        self.assertEqual(self.select(original, formatted, "4,4"), expected)

    def test_line_moved_down_takes_its_insertion_along(self):
        original = lines("import a.A", "import a.B", "import a.Y", "import a.C", "f", "old  x")
        formatted = lines("import a.A", "import a.B", "import a.C", "import a.Y", "f", "old x")
        expected = lines("import a.A", "import a.B", "import a.C", "import a.Y", "f", "old  x")
        self.assertEqual(self.select(original, formatted, "4,4"), expected)

    def test_moved_line_away_from_ranges_stays(self):
        original = lines("import a.B", "import a.A", "f", "new  x")
        formatted = lines("import a.A", "import a.B", "f", "new x")
        self.assertEqual(self.select(original, formatted, "4,4"), lines("import a.B", "import a.A", "f", "new x"))

    def test_merge_that_loses_or_repeats_a_line_is_refused(self):
        original = lines("x", "p", "q", "x", "r", "new  line")
        formatted = lines("p", "q", "x", "x", "r", "new line")
        for ranges in ("1,1", "4,4"):
            with self.subTest(ranges=ranges):
                result = self.run_script(self.write("orig.kt", original), self.write("fmt.kt", formatted), ranges)
                self.assertEqual((result.returncode, result.stdout), (1, b""))

    def test_line_without_a_name_is_not_paired_across_hunks(self):
        original = lines("x", "old(", ")", "y", "new(a, b)")
        formatted = lines("x", "old()", "y", "new(", "a, b", ")")
        result = self.run_script(self.write("orig.kt", original), self.write("fmt.kt", formatted), "5,5")
        self.assertEqual((result.returncode, result.stdout), (1, b""))


class TestErrors(SelectHunksCase):
    def assertFails(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")

    def test_missing_original_fails(self):
        fmt = self.write("fmt.kt", "a\n")
        self.assertFails(self.run_script(self.tmp / "missing.kt", fmt, "1,1"))

    def test_missing_formatted_fails(self):
        orig = self.write("orig.kt", "a\n")
        self.assertFails(self.run_script(orig, self.tmp / "missing.kt", "1,1"))

    def test_wrong_argument_count_fails(self):
        orig = self.write("orig.kt", "a\n")
        self.assertFails(self.run_script(orig, orig))
        self.assertFails(self.run_script())

    def test_invalid_range_fails(self):
        orig = self.write("orig.kt", "a  b\n")
        fmt = self.write("fmt.kt", "a b\n")
        for ranges in ("abc", "1", "1-2", "2,1,3", ",1"):
            with self.subTest(ranges=ranges):
                self.assertFails(self.run_script(orig, fmt, ranges))

    def test_missing_diff_fails(self):
        orig = self.write("orig.kt", "a  b\n")
        fmt = self.write("fmt.kt", "a b\n")
        (self.bin / "diff").unlink()
        self.assertFails(self.run_script(orig, fmt, "1,1"))


if __name__ == "__main__":
    unittest.main()
