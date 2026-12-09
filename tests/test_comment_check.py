#!/usr/bin/env python3
"""Tests for the comment-check scripts in skills/solution-brainstorm."""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT_DIR / "skills" / "solution-brainstorm"
ADDED_LINES = SCRIPT_DIR / "comment-added-lines.sh"
SH = shutil.which("sh")


def lines(*items):
    return "".join(f"{item}\n" for item in items)


def run_sh(script, stdin="", *args, cwd=None):
    return subprocess.run(
        [SH, str(script), *args], input=stdin.encode("utf-8"),
        capture_output=True, timeout=20, cwd=cwd,
    )


class TestAddedLines(unittest.TestCase):
    def records(self, diff):
        result = run_sh(ADDED_LINES, diff)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout.decode("utf-8").splitlines()

    def test_script_is_executable_with_sh_shebang(self):
        self.assertTrue(ADDED_LINES.read_text(encoding="utf-8").startswith("#!/bin/sh\n"))
        self.assertTrue(ADDED_LINES.stat().st_mode & 0o111)

    def test_added_and_context_lines_get_new_line_numbers(self):
        diff = lines(
            "diff --git a/src/A.kt b/src/A.kt",
            "index 1111111..2222222 100644",
            "--- a/src/A.kt",
            "+++ b/src/A.kt",
            "@@ -10,3 +10,4 @@ class A {",
            " val a = 1",
            "+// note",
            " val b = 2",
            " val c = 3",
        )
        self.assertEqual(self.records(diff), [
            "F\tsrc/A.kt",
            "H\tsrc/A.kt",
            " \tsrc/A.kt\t10\tval a = 1",
            "+\tsrc/A.kt\t11\t// note",
            " \tsrc/A.kt\t12\tval b = 2",
            " \tsrc/A.kt\t13\tval c = 3",
        ])

    def test_removed_lines_do_not_advance_new_line_numbers(self):
        diff = lines(
            "diff --git a/a.py b/a.py",
            "--- a/a.py",
            "+++ b/a.py",
            "@@ -1,4 +1,3 @@",
            " x = 1",
            "-# old",
            "-y = 2",
            "+y = 3",
            " z = 4",
        )
        self.assertEqual(self.records(diff), [
            "F\ta.py",
            "H\ta.py",
            " \ta.py\t1\tx = 1",
            "+\ta.py\t2\ty = 3",
            " \ta.py\t3\tz = 4",
        ])

    def test_lines_that_look_like_headers_inside_a_hunk_are_content(self):
        diff = lines(
            "diff --git a/a.sh b/a.sh",
            "--- a/a.sh",
            "+++ b/a.sh",
            "@@ -1,2 +1,2 @@",
            "--- old",
            "+++ new",
            " @@ keep",
        )
        self.assertEqual(self.records(diff), [
            "F\ta.sh",
            "H\ta.sh",
            "+\ta.sh\t1\t++ new",
            " \ta.sh\t2\t@@ keep",
        ])

    def test_several_hunks_and_files(self):
        diff = lines(
            "diff --git a/a.kt b/a.kt",
            "--- a/a.kt",
            "+++ b/a.kt",
            "@@ -1 +1,2 @@",
            " one",
            "+two",
            "@@ -20,2 +21,2 @@ fun f() {",
            "-old",
            "+new",
            " tail",
            "\\ No newline at end of file",
            "diff --git a/b.kt b/b.kt",
            "new file mode 100644",
            "--- /dev/null",
            "+++ b/b.kt",
            "@@ -0,0 +1 @@",
            "+first",
        )
        self.assertEqual(self.records(diff), [
            "F\ta.kt",
            "H\ta.kt",
            " \ta.kt\t1\tone",
            "+\ta.kt\t2\ttwo",
            "H\ta.kt",
            "+\ta.kt\t21\tnew",
            " \ta.kt\t22\ttail",
            "F\tb.kt",
            "H\tb.kt",
            "+\tb.kt\t1\tfirst",
        ])

    def test_deleted_file_gives_no_records(self):
        diff = lines(
            "diff --git a/gone.kt b/gone.kt",
            "deleted file mode 100644",
            "--- a/gone.kt",
            "+++ /dev/null",
            "@@ -1,2 +0,0 @@",
            "-// gone",
            "-val x = 1",
            "diff --git a/kept.kt b/kept.kt",
            "--- a/kept.kt",
            "+++ b/kept.kt",
            "@@ -1 +1 @@",
            "-a",
            "+b",
        )
        self.assertEqual(self.records(diff), ["F\tkept.kt", "H\tkept.kt", "+\tkept.kt\t1\tb"])

    def test_rename_uses_the_new_path(self):
        diff = lines(
            "diff --git a/old/Name.kt b/new/Name.kt",
            "similarity index 90%",
            "rename from old/Name.kt",
            "rename to new/Name.kt",
            "--- a/old/Name.kt",
            "+++ b/new/Name.kt",
            "@@ -3 +3 @@",
            "-a",
            "+// b",
            "diff --git a/x.kt b/y.kt",
            "similarity index 100%",
            "rename from x.kt",
            "rename to y.kt",
        )
        self.assertEqual(self.records(diff), ["F\tnew/Name.kt", "H\tnew/Name.kt", "+\tnew/Name.kt\t3\t// b"])

    def test_path_with_space_and_quoted_path(self):
        diff = lines(
            "diff --git a/my dir/a.kt b/my dir/a.kt",
            "--- a/my dir/a.kt\t",
            "+++ b/my dir/a.kt\t",
            "@@ -1 +1 @@",
            "-a",
            "+b",
            'diff --git "a/q\\"x.kt" "b/q\\"x.kt"',
            '--- "a/q\\"x.kt"',
            '+++ "b/q\\"x.kt"',
            "@@ -1 +1 @@",
            "-a",
            "+c",
        )
        self.assertEqual(self.records(diff), [
            "F\tmy dir/a.kt", "H\tmy dir/a.kt", "+\tmy dir/a.kt\t1\tb",
            'F\tq"x.kt', 'H\tq"x.kt', '+\tq"x.kt\t1\tc',
        ])

    def test_empty_input_gives_no_records(self):
        self.assertEqual(self.records(""), [])


if __name__ == "__main__":
    unittest.main()
