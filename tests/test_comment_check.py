#!/usr/bin/env python3
"""Tests for the comment-check scripts in skills/solution-brainstorm."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_DIR = ROOT_DIR / "skills" / "solution-brainstorm"
ADDED_LINES = SCRIPT_DIR / "comment-added-lines.sh"
CLASSIFY = SCRIPT_DIR / "comment-classify.sh"
CHECK = SCRIPT_DIR / "comment-check.sh"
SH = shutil.which("sh")


def lines(*items):
    return "".join(f"{item}\n" for item in items)


def run_sh(script, stdin="", *args, cwd=None, env=None):
    return subprocess.run(
        [SH, str(script), *args], input=stdin.encode("utf-8"),
        capture_output=True, timeout=20, cwd=cwd, env=env,
    )


HINT_GENERAL = (
    "  hint: Try in order: rename or extract so the code says it; a test that fails when the constraint "
    'breaks; the commit message. Keep only if comment-policy.md "Được giữ" allows it.'
)
HINT_CODE = "  hint: Commented-out code: delete it; git keeps the history."
HINT_TODO = "  hint: TODO without an issue: open an issue and write TODO(#<n>), or delete it."
NO_HITS = "comment-check: no added comment lines"


def stream(path, *items, start=1):
    """Build classifier input for one file and one hunk; items are "+text" or " text"."""
    out = [f"F\t{path}", f"H\t{path}"]
    for number, item in enumerate(items, start):
        out.append(f"{item[0]}\t{path}\t{number}\t{item[1:]}")
    return lines(*out)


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


class TestClassify(unittest.TestCase):
    def classify(self, records):
        result = run_sh(CLASSIFY, records)
        self.assertIn(result.returncode, (0, 1), result.stderr.decode())
        return result.returncode, result.stdout.decode("utf-8").splitlines()

    def hits(self, records):
        """Return the "<path>:<line>: <comment>" lines, without hints and summary."""
        return [line for line in self.classify(records)[1] if not line.startswith("  hint: ") and not line.startswith("comment-check: ")]

    def assert_no_hits(self, records):
        self.assertEqual(self.classify(records), (0, [NO_HITS]))

    def test_script_is_executable_with_sh_shebang(self):
        self.assertTrue(CLASSIFY.read_text(encoding="utf-8").startswith("#!/bin/sh\n"))
        self.assertTrue(CLASSIFY.stat().st_mode & 0o111)

    def test_line_comment_is_a_hit_with_hint_summary_and_exit_1(self):
        code, out = self.classify(stream("src/A.kt", " val a = 1", "+    // load the user first", "+val b = 2"))
        self.assertEqual(code, 1)
        self.assertEqual(out, [
            "src/A.kt:2: // load the user first",
            HINT_GENERAL,
            "comment-check: 1 added comment line(s)",
        ])

    def test_trailing_comment_is_a_hit(self):
        self.assertEqual(self.hits(stream("A.java", "+int x = 1; // why")), ["A.java:1: // why"])

    def test_block_and_kdoc_lines(self):
        records = stream(
            "A.kt",
            "+/**",
            "+ * Loads the user.",
            "+ */",
            "+/* short */ val x = 1",
            "+val y = 2",
        )
        self.assertEqual(self.hits(records), ["A.kt:2: * Loads the user.", "A.kt:4: /* short */"])

    def test_block_opened_in_context_covers_added_lines(self):
        records = stream("a.c", " /*", "+  plain text inside", " */", "+int x;")
        self.assertEqual(self.hits(records), ["a.c:2: plain text inside"])

    def test_star_line_after_a_doc_line_without_open_block_is_a_comment_line_only(self):
        records = stream("A.kt", " * earlier doc", "+ * continued doc", "+val x = a *", "+    b", "+val z = 3")
        self.assertEqual(self.hits(records), ["A.kt:2: * continued doc"])

    def test_star_lines_chain_from_the_first_line_of_a_hunk(self):
        records = stream("A.kt", " * first", " * second", "+ * new doc", " */", start=20)
        self.assertEqual(self.hits(records), ["A.kt:22: * new doc"])

    def test_star_line_after_code_is_multiplication(self):
        self.assert_no_hits(stream("A.kt", " val y = a", "+    * factor;", "+val z = 3"))
        self.assert_no_hits(stream("A.kt", " // note", "+    * factor;"))
        self.assert_no_hits(stream("A.kt", "+ * continued doc"))

    def test_hunk_resets_block_state(self):
        records = lines(
            "F\ta.ts", "H\ta.ts", "+\ta.ts\t1\t/* open", "H\ta.ts", "+\ta.ts\t40\tconst x = 1",
        )
        self.assertEqual(self.hits(records), ["a.ts:1: /* open"])

    def test_context_comments_are_not_hits(self):
        self.assert_no_hits(stream("A.kt", " // old note", "+val x = 1", " # not c"))

    def test_hash_comments(self):
        records = lines(
            "F\tscripts/run.sh", "H\tscripts/run.sh",
            "+\tscripts/run.sh\t1\t#!/bin/sh",
            "+\tscripts/run.sh\t2\t# retry because the server drops the first call",
            "+\tscripts/run.sh\t3\techo $# ${#x} \"a # b\" 'c # d'",
            "+\tscripts/run.sh\t4\tx=1  # note",
            "+\tscripts/run.sh\t5\turl=a#b",
        )
        self.assertEqual(self.hits(records), [
            "scripts/run.sh:2: # retry because the server drops the first call",
            "scripts/run.sh:4: # note",
        ])

    def test_shebang_only_skipped_on_line_one(self):
        self.assertEqual(self.hits(stream("a.py", " x", "+#!not a shebang")), ["a.py:2: #!not a shebang"])

    def test_markers_inside_strings_are_not_comments(self):
        self.assert_no_hits(stream(
            "A.kt",
            '+val u = "http://x"',
            "+val c = '/'",
            '+val s = "a \\" // b"',
            "+val t = `/* x */`",
        ))
        self.assert_no_hits(stream("a.py", '+s = "a # b"', "+t = 'it\\'s # x'"))

    def test_unclosed_single_quote_does_not_hide_a_comment(self):
        self.assertEqual(self.hits(stream("a.rs", "+fn f<'a>(x: &str) // note")), ["a.rs:1: // note"])
        self.assertEqual(self.hits(stream("a.rs", "+fn g<'a, 'b>(x: &'a str) -> char { 'x' } // why")),
                         ["a.rs:1: // why"])
        self.assertEqual(self.hits(stream("ci.yml", "+name: it's fine # note")), ["ci.yml:1: # note"])
        self.assertEqual(self.hits(stream("run.sh", "+echo don't # why")), ["run.sh:1: # why"])

    def test_char_literals_hide_comment_markers(self):
        self.assert_no_hits(stream("A.kt", "+val q = '\\''", "+val s = '/' + '/'", "+val u = '\\u002F'"))
        self.assertEqual(self.hits(stream("A.java", "+char q = '\\''; // quote")), ["A.java:1: // quote"])

    def test_single_quoted_strings_hide_comment_markers(self):
        self.assert_no_hits(stream("a.ts", "+const u = 'http://x'", "+const s = 'it\\'s // x'"))
        self.assert_no_hits(stream("a.dart", "+final u = 'a // b';"))
        self.assert_no_hits(stream("ci.yml", "+key: 'a # b'", "+- 'c # d'", "+list: ['e # f', 'g # h']"))
        self.assert_no_hits(stream("a.toml", "+k = 'a # b'"))
        self.assertEqual(self.hits(stream("ci.yml", "+name: don't 'x # y'")), ["ci.yml:1: # y'"])

    def test_multi_line_strings_hide_comment_markers(self):
        for path in ("A.kt", "B.swift"):
            with self.subTest(path=path):
                records = stream(path, '+val t = """', "+  http://example.com", "+  /* not a block", '+""" // after', "+// real")
                self.assertEqual(self.hits(records), [f"{path}:4: // after", f"{path}:5: // real"])
        records = stream("a.py", "+def f():", '+    """Doc.', "+    see a # b", '+    """', "+    x = 1  # real")
        self.assertEqual(self.hits(records), ["a.py:5: # real"])
        records = stream("a.py", "+t = '''", "+a # b", "+''' # after", '+u = """x # y"""  # one line')
        self.assertEqual(self.hits(records), ["a.py:3: # after", "a.py:4: # one line"])
        records = stream("a.ts", "+const t = `a", "+  // inside", "+b` // real")
        self.assertEqual(self.hits(records), ["a.ts:3: // real"])
        self.assertEqual(self.hits(stream("a.dart", "+final t = '''", "+  http://x", "+''';  // real")),
                         ["a.dart:3: // real"])

    def test_multi_line_string_state_follows_context_and_resets_at_hunk(self):
        self.assert_no_hits(stream("A.kt", ' val t = """', "+  http://example.com", ' """'))
        records = lines("F\ta.py", "H\ta.py", '+\ta.py\t1\ts = """', "H\ta.py", "+\ta.py\t40\tx = 1  # real")
        self.assertEqual(self.hits(records), ["a.py:40: # real"])

    def test_hash_is_not_a_comment_in_c_like_files(self):
        self.assert_no_hits(stream("a.c", "+#include <stdio.h>", "+#define X 1"))
        self.assert_no_hits(stream("A.swift", "+#if DEBUG", "+#endif"))

    def test_unknown_files_are_not_scanned(self):
        for path in ("README.md", "a.json", "layout.xml", "notes.txt", "noext"):
            with self.subTest(path=path):
                self.assert_no_hits(stream(path, "+// x", "+# y", "+/* z */"))

    def test_file_families(self):
        cases = {
            "A.KT": "+// x", "build.gradle.kts": "+// x", "app.tsx": "+// x", "main.go": "+// x",
            "Dockerfile": "+# x", "Makefile": "+# x", "rules.mk": "+# x", "ci.yml": "+# x",
            "Gemfile.rb": "+# x", "a.toml": "+# x", "gradle.properties": "+# x",
        }
        for path, item in cases.items():
            with self.subTest(path=path):
                self.assertEqual(len(self.hits(stream(path, item))), 1)

    def test_skipped_comments(self):
        skipped = [
            "+//", "+/**", "+ *", "+ */", "+// SPDX-License-Identifier: MIT", "+// Copyright 2026 Acme",
            "+/* Licensed under the Apache License */", "+// pseudo: real API unknown",
            "+// TODO(#123): drop after v2", "+// TODO ABC-42 remove", "+// FIXME https://example.com/i/1",
            "+// eslint-disable-next-line no-console", "+// eslint-enable", "+// prettier-ignore",
            "+// @ts-ignore", "+// @ts-expect-error", "+// @ts-nocheck", "+// swiftlint:disable all",
            "+// ktlint-disable", "+// ktlint-enable", "+//nolint:errcheck", "+// NOSONAR",
            "+/* istanbul ignore next */", "+//go:build linux", "+// +build linux",
        ]
        self.assert_no_hits(stream("a.ts", *skipped))
        hash_skipped = [
            "+#", "+x = 1  # noqa: E501", "+y = f()  # type: ignore", "+# pylint: disable=C0114",
            "+# shellcheck disable=SC2034", "+# rubocop:disable Metrics", "+# fmt: off", "+# fmt: on",
            "+# -*- coding: utf-8 -*-", "+# frozen_string_literal: true",
        ]
        self.assert_no_hits(stream("a.py", " pass", *hash_skipped))

    def test_license_and_pseudo_words_later_in_prose_are_hits(self):
        records = stream(
            "a.kt",
            "+// handles copyright footer layout", "+// pseudocode below mirrors the spec",
            "+// (C) 2026 Acme", "+// pseudo",
        )
        self.assertEqual(self.hits(records), [
            "a.kt:1: // handles copyright footer layout", "a.kt:2: // pseudocode below mirrors the spec",
        ])

    def test_todo_without_issue_gets_todo_hint(self):
        code, out = self.classify(stream("a.kt", "+// TODO: handle errors"))
        self.assertEqual(code, 1)
        self.assertEqual(out[:2], ["a.kt:1: // TODO: handle errors", HINT_TODO])

    def test_todo_with_issue_right_after_it_is_skipped(self):
        self.assert_no_hits(stream(
            "a.kt",
            "+// TODO(#123) drop", "+// TODO(ABC-123): drop", "+// TODO(https://example.com/i/1)",
            "+// TODO #123 drop", "+// TODO: #123 drop", "+// TODO ABC-123: drop",
            "+// TODO: https://example.com/i/1 drop", "+// FIXME(#5)",
        ))

    def test_todo_with_issue_like_text_later_gets_todo_hint(self):
        for item in (
            "+// TODO: support UTF-8 names", "+// FIXME: switch to SHA-256",
            "+// TODO: handle errors, see #12", "+// TODO: read https://example.com/i/1 first",
        ):
            with self.subTest(item=item):
                self.assertEqual(self.classify(stream("a.kt", item))[1][1], HINT_TODO)

    def test_commented_out_code_gets_code_hint(self):
        for item in ("+// val x = load()", "+// foo(bar);", "+// if (ready) {", "+# return x", "+// import a.b"):
            with self.subTest(item=item):
                path = "a.py" if item.startswith("+#") else "a.kt"
                self.assertEqual(self.classify(stream(path, item))[1][1], HINT_CODE)

    def test_prose_ending_in_parenthesis_gets_general_hint(self):
        for item in (
            "+// Firmware v2 drops packets under 20 ms apart (issue #312)",
            "+// workaround, remove when fixed (see #12)",
            "+# retry once (the server drops the first call)",
        ):
            with self.subTest(item=item):
                path = "a.py" if item.startswith("+#") else "a.kt"
                self.assertEqual(self.classify(stream(path, item))[1][1], HINT_GENERAL)

    def test_call_without_semicolon_gets_code_hint(self):
        for item in ("+// foo()", "+// user.load(id)", "+// foo();", "+// val x = 1", "+# print(x)"):
            with self.subTest(item=item):
                path = "a.py" if item.startswith("+#") else "a.kt"
                self.assertEqual(self.classify(stream(path, item))[1][1], HINT_CODE)

    def test_summary_counts_every_hit(self):
        code, out = self.classify(stream("a.kt", "+// one", "+// two") + stream("b.py", "+# three"))
        self.assertEqual(code, 1)
        self.assertEqual(out[-1], "comment-check: 3 added comment line(s)")
        self.assertEqual(self.hits(stream("a.kt", "+// one", "+// two") + stream("b.py", "+# three")),
                         ["a.kt:1: // one", "a.kt:2: // two", "b.py:1: # three"])

    def test_empty_input_has_no_hits(self):
        self.assert_no_hits("")
        self.assert_no_hits(stream("a.kt", "+val x = 1", "+fun f() = 2"))


class TestCheck(unittest.TestCase):
    def setUp(self):
        if shutil.which("git") is None:
            self.skipTest("git not available")
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = {
            **os.environ,
            "HOME": str(self.tmp),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CEILING_DIRECTORIES": str(self.tmp),
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.git("init", "-q")
        self.base = self.commit({"src/A.kt": lines("class A {", "    // old note", "    val a = 1", "}")})

    def git(self, *args):
        result = subprocess.run(["git", *args], cwd=self.repo, env=self.env, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout.decode().strip()

    def commit(self, files):
        for name, content in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.git("add", "--", name)
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def check(self, *args, cwd=None):
        result = run_sh(CHECK, "", *args, cwd=cwd or self.repo, env=self.env)
        return result.returncode, result.stdout.decode("utf-8").splitlines(), result.stderr.decode("utf-8")

    def assert_usage_error(self, *args, cwd=None):
        code, out, err = self.check(*args, cwd=cwd)
        self.assertEqual(code, 2)
        self.assertEqual(out, [])
        self.assertTrue(err.strip())

    def test_script_is_executable_with_sh_shebang(self):
        self.assertTrue(CHECK.read_text(encoding="utf-8").startswith("#!/bin/sh\n"))
        self.assertTrue(CHECK.stat().st_mode & 0o111)

    def test_missing_base_exits_2(self):
        self.assert_usage_error()
        self.assert_usage_error("")

    def test_base_that_is_not_a_commit_exits_2(self):
        self.assert_usage_error("no-such-ref")
        self.assert_usage_error(self.git("rev-parse", "HEAD^{tree}"))
        self.assert_usage_error("--output=x")

    def test_outside_a_git_repo_exits_2(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        self.assert_usage_error(self.base, cwd=outside)

    def test_added_comments_are_listed_and_exit_1(self):
        self.commit({
            "src/A.kt": lines(
                "class A {", "    // old note", "    val a = 1",
                "    /**", "     * Loads A.", "     */", "    val b = \"http://x\" // keep b small", "}",
            ),
            "tools/run.py": lines("#!/usr/bin/env python3", "# TODO(#7): drop after v2", "x = 1  # why x", 'y = "# no"'),
            "docs/notes.md": lines("# Title", "// not code"),
        })
        code, out, err = self.check(self.base)
        self.assertEqual(code, 1, err)
        hits = [line for line in out if not line.startswith("  hint: ")]
        self.assertEqual(hits, [
            "src/A.kt:5: * Loads A.",
            "src/A.kt:7: // keep b small",
            "tools/run.py:3: # why x",
            "comment-check: 3 added comment line(s)",
        ])
        self.assertEqual(len(out), 7)

    def test_block_opened_far_above_the_change_covers_added_lines(self):
        prose = [f"   plain text {n}" for n in range(12)]
        self.commit({"src/c.c": lines("int a;", "/*", *prose, "*/", "int b;")})
        base = self.git("rev-parse", "HEAD")
        self.commit({"src/c.c": lines("int a;", "/*", *prose, "   added text", "*/", "int b;")})
        code, out, _ = self.check(base)
        self.assertEqual(code, 1)
        self.assertEqual(out[0], "src/c.c:15: added text")

    def test_no_added_comments_exit_0(self):
        self.commit({"src/A.kt": lines("class A {", "    val a = 1", "    val c = 3", "}")})
        self.commit({"src/B.kt": lines("// SPDX-License-Identifier: MIT", "// TODO(#9): split", "class B")})
        self.assertEqual(self.check(self.base), (0, ["comment-check: no added comment lines"], ""))

    def test_same_commit_has_no_diff(self):
        self.assertEqual(self.check("HEAD"), (0, ["comment-check: no added comment lines"], ""))

    def test_runs_from_a_subdirectory(self):
        self.commit({"src/A.kt": lines("class A {", "    // old note", "    // new note", "    val a = 1", "}")})
        code, out, _ = self.check(self.base, cwd=self.repo / "src")
        self.assertEqual(code, 1)
        self.assertEqual(out[0], "src/A.kt:3: // new note")


if __name__ == "__main__":
    unittest.main()
