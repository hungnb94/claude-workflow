#!/usr/bin/env python3
"""Tests for hooks/ktlint-format.sh and its hooks.json entry using a fake ktlint on an isolated PATH."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = ROOT_DIR / "hooks" / "ktlint-format.sh"
HOOKS_JSON = ROOT_DIR / "hooks" / "hooks.json"
SH = shutil.which("sh")
TOOLS = ("jq", "cat", "awk", "sh", "git", "diff", "tail", "mktemp", "cmp", "rm", "cp", "mv", "find", "readlink")
HEADER = "ktlint could not autocorrect {}:\n"
GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}
STDIN_KTLINT = """#!{python}
import re
import sys

args = sys.argv[1:]
with open({log!r}, "a", encoding="utf-8") as log:
    log.write(" ".join(sys.argv) + "\\n")
fmt = "--format" in args
if "--stdin" in args:
    name, text = "<stdin>", sys.stdin.read()
else:
    name = args[-1]
    with open(name, encoding="utf-8") as src:
        text = src.read()

for number, line in enumerate(text.splitlines(), 1):
    if "PARSE_ERROR" in line:
        column = line.index("PARSE_ERROR") + 1
        print(f"{{name}}:{{number}}:{{column}}: Not a valid Kotlin file ({{number}}:{{column}} expecting an expression) ()", file=sys.stderr)
        sys.exit(0)

if fmt:
    lines, out, i = text.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        while line.endswith(" \\\\") and i + 1 < len(lines):
            i += 1
            line = line[:-2] + " " + lines[i]
        out.append(re.sub("  +", " ", line))
        i += 1
    start = 0
    while start < len(out):
        end = start
        while end < len(out) and out[end].startswith("import "):
            end += 1
        out[start:end] = sorted(out[start:end])
        start = end + 1
    text = "".join(line + "\\n" for line in out)
    if name == "<stdin>":
        sys.stdout.write(text)
    else:
        with open(name, "w", encoding="utf-8") as dst:
            dst.write(text)

errors = []
for number, line in enumerate(text.splitlines(), 1):
    if "UNFIXABLE" in line:
        errors.append(f"{{name}}:{{number}}:1: Cannot fix this (custom:unfixable)")
    elif "  " in line:
        errors.append(f"{{name}}:{{number}}:1: Extra spaces (custom:spaces)")
for error in errors:
    print(error, file=sys.stderr)
sys.exit(1 if errors else 0)
"""


class KtlintHookCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.bin = self.tmp / "bin"
        self.proj = self.tmp / "project"
        self.log = self.tmp / "calls.log"
        self.bin.mkdir()
        self.proj.mkdir()
        for tool in TOOLS:
            real = shutil.which(tool)
            if real is None:
                self.skipTest(f"{tool} not available")
            (self.bin / tool).symlink_to(real)

    def fake_ktlint(self, where, exit_code=0, lines=0):
        body = (
            "#!/bin/sh\n"
            f'printf \'%s\\n\' "$0 $*" >> "{self.log}"\n'
            f"i=1\nwhile [ \"$i\" -le {lines} ]; do echo \"violation $i\"; i=$((i + 1)); done\n"
            f"exit {exit_code}\n"
        )
        where.write_text(body, encoding="utf-8")
        where.chmod(0o755)
        return where

    def make_file(self, name, content="fun main() {}\n"):
        path = self.proj / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def run_hook(self, payload, project_dir=True, drop_tools=(), mode=None):
        env = {"PATH": str(self.bin), "HOME": str(self.tmp), "GIT_CEILING_DIRECTORIES": str(self.tmp)}
        if mode is not None:
            env["CLAUDE_WORKFLOW_KTLINT"] = mode
        if project_dir:
            env["CLAUDE_PROJECT_DIR"] = str(self.proj)
        for tool in drop_tools:
            (self.bin / tool).unlink()
        stdin = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run(
            [SH, str(SCRIPT)], input=stdin, env=env,
            capture_output=True, text=True, timeout=10,
        )

    def payload(self, file_path, **extra):
        return {"tool_input": {"file_path": str(file_path)}, **extra}

    def assertSilent(self, result):
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class TestFiltering(KtlintHookCase):
    def test_non_kotlin_file_is_ignored(self):
        self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("Main.java")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])

    def test_kt_file_is_formatted_once_without_extra_flags(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_relative_kts_resolves_against_project_dir(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("build.gradle.kts")
        self.assertSilent(self.run_hook(self.payload("build.gradle.kts")))
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_leading_dash_name_is_passed_as_absolute_path(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("-Weird.kt")
        self.assertSilent(self.run_hook(self.payload("-Weird.kt")))
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_glob_characters_in_path_are_ignored(self):
        self.fake_ktlint(self.bin / "ktlint")
        for name in ("Foo[1].kt", "Foo*.kt", "Foo?.kt", "Foo{a}.kt"):
            with self.subTest(name=name):
                path = self.make_file(name)
                self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])


class TestBinaryLookup(KtlintHookCase):
    def test_path_wins_over_project_binary(self):
        on_path = self.fake_ktlint(self.bin / "ktlint")
        self.fake_ktlint(self.proj / "ktlint")
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [f"{on_path} --format {path}"])

    def test_project_binary_is_used_when_not_on_path(self):
        local = self.fake_ktlint(self.proj / "ktlint")
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [f"{local} --format {path}"])

    def test_project_dir_falls_back_to_cwd_in_input(self):
        local = self.fake_ktlint(self.proj / "ktlint")
        path = self.make_file("App.kt")
        result = self.run_hook(self.payload("App.kt", cwd=str(self.proj)), project_dir=False)
        self.assertSilent(result)
        self.assertEqual(self.calls(), [f"{local} --format {path}"])

    def test_relative_path_resolves_against_input_cwd(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("sub/App.kt")
        result = self.run_hook(self.payload("App.kt", cwd=str(self.proj / "sub")))
        self.assertSilent(result)
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_missing_project_dir_falls_back_to_file_dir(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("App.kt")
        env_proj, self.proj = self.proj, self.tmp / "gone"
        try:
            result = self.run_hook(self.payload(path))
        finally:
            self.proj = env_proj
        self.assertSilent(result)
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_directory_named_ktlint_is_skipped(self):
        (self.proj / "ktlint").mkdir()
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))

    def test_non_executable_project_binary_is_skipped(self):
        self.fake_ktlint(self.proj / "ktlint").chmod(0o644)
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])

    def test_no_binary_is_silent(self):
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))


class TestFailOpen(KtlintHookCase):
    def test_missing_jq_is_silent(self):
        self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path), drop_tools=("jq",)))
        self.assertEqual(self.calls(), [])

    def test_invalid_json_is_silent(self):
        self.fake_ktlint(self.bin / "ktlint")
        self.assertSilent(self.run_hook("{not json"))
        self.assertEqual(self.calls(), [])

    def test_missing_file_path_is_silent(self):
        self.fake_ktlint(self.bin / "ktlint")
        self.assertSilent(self.run_hook({"tool_input": {}}))
        self.assertEqual(self.calls(), [])

    def test_nonexistent_file_is_silent(self):
        self.fake_ktlint(self.bin / "ktlint")
        self.assertSilent(self.run_hook(self.payload(self.proj / "Missing.kt")))
        self.assertEqual(self.calls(), [])

    def test_nonzero_status_with_empty_output_is_silent(self):
        self.fake_ktlint(self.bin / "ktlint", exit_code=1, lines=0)
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(len(self.calls()), 1)


class TestReport(KtlintHookCase):
    def run_failing(self, exit_code, lines):
        self.fake_ktlint(self.bin / "ktlint", exit_code=exit_code, lines=lines)
        path = self.make_file("App.kt")
        return path, self.run_hook(self.payload(path))

    def test_long_report_is_truncated_to_20_lines(self):
        path, result = self.run_failing(1, 25)
        expected = HEADER.format(path) + "".join(f"violation {i}\n" for i in range(1, 21))
        expected += "... (5 more lines truncated)\n"
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(result.stderr, expected)
        self.assertNotIn("violation 21", result.stderr)

    def test_report_of_exactly_20_lines_is_not_truncated(self):
        _, result = self.run_failing(1, 20)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("truncated", result.stderr)
        self.assertIn("violation 20", result.stderr)

    def test_any_nonzero_status_with_output_is_reported(self):
        _, result = self.run_failing(3, 1)
        self.assertEqual(result.returncode, 2)
        self.assertIn("violation 1", result.stderr)


class TestModeFlag(KtlintHookCase):
    def test_off_skips_ktlint_silently(self):
        self.fake_ktlint(self.bin / "ktlint", exit_code=1, lines=3)
        path = self.make_file("App.kt", "fun  main() {}\n")
        self.assertSilent(self.run_hook(self.payload(path), mode="off"))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), "fun  main() {}\n")

    def test_file_formats_whole_file(self):
        ktlint = self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("App.kt")
        self.assertSilent(self.run_hook(self.payload(path), mode="file"))
        self.assertEqual(self.calls(), [f"{ktlint} --format {path}"])

    def test_file_reports_violations(self):
        self.fake_ktlint(self.bin / "ktlint", exit_code=1, lines=1)
        path = self.make_file("App.kt")
        result = self.run_hook(self.payload(path), mode="file")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, HEADER.format(path) + "violation 1\n")

    def test_other_values_still_run_ktlint(self):
        self.fake_ktlint(self.bin / "ktlint")
        path = self.make_file("App.kt")
        for mode in (None, "changed", "", "OFF", "bogus"):
            with self.subTest(mode=mode):
                self.log.unlink(missing_ok=True)
                self.assertSilent(self.run_hook(self.payload(path), mode=mode))
                self.assertEqual(len(self.calls()), 1)


def text(*items):
    return "".join(f"{item}\n" for item in items)


OLD = ("old  far", "b", "c", "d", "e", "f", "g", "target", "h", "i", "j", "old  tail", "end")


class GitRepoCase(KtlintHookCase):
    def setUp(self):
        super().setUp()
        self.ktlint = self.bin / "ktlint"
        self.ktlint.write_text(STDIN_KTLINT.format(python=sys.executable, log=str(self.log)), encoding="utf-8")
        self.ktlint.chmod(0o755)

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.proj), *args], env=GIT_ENV,
            check=True, capture_output=True, text=True, timeout=10,
        ).stdout

    def init_repo(self, files=None, commit=True):
        self.git("init", "-q")
        paths = {name: self.make_file(name, content) for name, content in (files or {}).items()}
        if commit:
            self.git("add", "--", *paths) if paths else None
            self.git("commit", "-q", "--allow-empty", "-m", "init")
        return paths

    def diff_head(self, path):
        return self.git("diff", "-U0", "HEAD", "--", str(path.relative_to(self.proj)))

    def hunk_headers(self, path):
        return [line.split(" @@")[0] for line in self.diff_head(path).splitlines() if line.startswith("@@")]

    def stdin_call(self, path):
        return f"{self.ktlint} --log-level=none --format --stdin --stdin-path={path}"

    def whole_file_call(self, path):
        return f"{self.ktlint} --format {path}"


class TestChangedMode(GitRepoCase):
    def test_only_changed_lines_are_formatted(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        edited = list(OLD)
        edited[7] = "new  target"
        path.write_text(text(*edited), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        edited[7] = "new target"
        self.assertEqual(path.read_text(encoding="utf-8"), text(*edited))
        self.assertEqual(self.hunk_headers(path), ["@@ -8 +8"])
        self.assertEqual(self.calls()[0], self.stdin_call(path))

    def test_added_lines_are_formatted(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  one", "added  two"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added one", "added two"))

    def test_several_changed_regions(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        edited = ["first  new", *OLD[1:5], "mid  new", *OLD[5:]]
        path.write_text(text(*edited), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        expected = ["first new", *OLD[1:5], "mid new", *OLD[5:]]
        self.assertEqual(path.read_text(encoding="utf-8"), text(*expected))

    def test_hunk_with_adjacent_old_line_is_applied_whole(self):
        path = self.init_repo({"App.kt": text("a", "call(1,", "old  arg)", "b", "old  tail")})["App.kt"]
        path.write_text(text("a", "call(1, \\", "old  arg)", "b", "old  tail"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text("a", "call(1, old arg)", "b", "old  tail"))

    def test_staged_and_unstaged_changes_both_count(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        edited = list(OLD)
        edited[2] = "staged  line"
        path.write_text(text(*edited), encoding="utf-8")
        self.git("add", "App.kt")
        edited[9] = "unstaged  line"
        path.write_text(text(*edited), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        edited[2], edited[9] = "staged line", "unstaged line"
        self.assertEqual(path.read_text(encoding="utf-8"), text(*edited))

    def test_missing_final_newline_on_old_last_line_is_kept(self):
        path = self.init_repo({"App.kt": "a\nb\nold  last"})["App.kt"]
        path.write_text("a  new\nb\nold  last", encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), "a new\nb\nold  last")

    def test_write_keeps_file_mode_and_leaves_no_temp_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        path.chmod(0o640)
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added line"))
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)
        self.assertEqual(sorted(p.name for p in self.proj.iterdir()), [".git", "App.kt"])

    def test_failed_rename_keeps_file_and_leaves_no_temp_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertEqual(self.run_hook(self.payload(path), drop_tools=("mv",)).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))
        self.assertEqual(sorted(p.name for p in self.proj.iterdir()), [".git", "App.kt"])

    def test_hard_linked_file_keeps_its_links(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        other = self.tmp / "Other.kt"
        os.link(path, other)
        inode = path.stat().st_ino
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added line"))
        self.assertEqual(path.stat().st_ino, inode)
        self.assertEqual(other.read_text(encoding="utf-8"), text(*OLD, "added line"))

    def link_to_tracked_file(self):
        target = self.init_repo({"real/App.kt": text(*OLD)})["real/App.kt"]
        path = self.proj / "App.kt"
        path.symlink_to("real/App.kt")
        self.git("add", "App.kt")
        self.git("commit", "-q", "-m", "link")
        target.write_text(text(*OLD, "added  line"), encoding="utf-8")
        return path, target

    def test_symlinked_file_stays_a_symlink(self):
        path, target = self.link_to_tracked_file()
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertTrue(path.is_symlink())
        self.assertEqual(os.readlink(path), "real/App.kt")
        self.assertEqual(target.read_text(encoding="utf-8"), text(*OLD, "added line"))
        self.assertEqual(self.calls()[0], self.stdin_call(target))

    def test_symlink_without_readlink_is_silent_and_keeps_file(self):
        path, target = self.link_to_tracked_file()
        self.assertSilent(self.run_hook(self.payload(path), drop_tools=("readlink",)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(target.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_file_in_subdirectory_with_relative_path(self):
        path = self.init_repo({"src/App.kt": text(*OLD)})["src/App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload("src/App.kt", cwd=str(self.proj))))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added line"))

    def test_unchanged_file_skips_ktlint(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD))

    def test_unknown_value_runs_changed_mode(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path), mode="bogus"))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added line"))
        self.assertEqual(self.calls()[0], self.stdin_call(path))

    def test_file_mode_formats_whole_tracked_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path), mode="file"))
        self.assertEqual(self.calls(), [self.whole_file_call(path)])
        self.assertNotIn("  ", path.read_text(encoding="utf-8"))


class TestChangedModeReport(GitRepoCase):
    def edit(self, *added):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, *added), encoding="utf-8")
        return path

    def violation(self, path, line):
        return f"{path}:{line}:1: Cannot fix this (custom:unfixable)\n"

    def test_unfixable_error_on_changed_line_is_reported(self):
        path = self.edit("val  UNFIXABLE")
        result = self.run_hook(self.payload(path))
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(result.stderr, HEADER.format(path) + self.violation(path, 14))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "val UNFIXABLE"))
        self.assertEqual(self.calls()[1], f"{self.ktlint} --log-level=none --stdin --stdin-path={path}")

    def test_errors_only_on_old_lines_are_silent(self):
        path = self.init_repo({"App.kt": text("old UNFIXABLE", *OLD)})["App.kt"]
        path.write_text(text("old UNFIXABLE", *OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text("old UNFIXABLE", *OLD, "added line"))

    def test_line_numbers_follow_the_written_file(self):
        path = self.init_repo({"App.kt": text(*OLD, "old UNFIXABLE")})["App.kt"]
        path.write_text(text(*OLD, "call(1, \\", "UNFIXABLE)", "tail  UNFIXABLE", "old UNFIXABLE"), encoding="utf-8")
        result = self.run_hook(self.payload(path))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            result.stderr,
            HEADER.format(path) + self.violation(path, 14) + self.violation(path, 15),
        )

    def test_long_report_is_truncated_to_20_lines(self):
        path = self.edit(*(f"UNFIXABLE {i}" for i in range(25)))
        result = self.run_hook(self.payload(path))
        expected = HEADER.format(path) + "".join(self.violation(path, n) for n in range(14, 34))
        expected += "... (5 more lines truncated)\n"
        self.assertEqual((result.returncode, result.stderr), (2, expected))

    def test_parse_error_on_changed_line_is_reported_and_keeps_file(self):
        path = self.edit("val  x = PARSE_ERROR")
        result = self.run_hook(self.payload(path))
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertEqual(
            result.stderr,
            HEADER.format(path) + f"{path}:14:10: Not a valid Kotlin file (14:10 expecting an expression) ()\n",
        )
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "val  x = PARSE_ERROR"))

    def test_parse_error_only_on_old_line_is_silent(self):
        path = self.init_repo({"App.kt": text("PARSE_ERROR", *OLD)})["App.kt"]
        path.write_text(text("PARSE_ERROR", *OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text("PARSE_ERROR", *OLD, "added  line"))

    def test_unparsable_lint_output_is_silent(self):
        path = self.edit("added  line")
        self.fake_ktlint(self.ktlint, exit_code=1, lines=3)
        self.assertSilent(self.run_hook(self.payload(path)))


IMPORTS = ("package p", "", "import a.A", "import a.B", "import a.C", "import a.Y", "", "fun  old()  =  1")


class TestChangedModeMovedLines(GitRepoCase):
    def test_import_sorted_up_is_not_lost(self):
        path = self.init_repo({"App.kt": text(*IMPORTS)})["App.kt"]
        edited = [*IMPORTS[:6], "import a.Aa", *IMPORTS[6:], "val x = Aa"]
        path.write_text(text(*edited), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        expected = [*IMPORTS[:3], "import a.Aa", *IMPORTS[3:], "val x = Aa"]
        self.assertEqual(path.read_text(encoding="utf-8"), text(*expected))

    def test_import_sorted_down_is_not_repeated(self):
        head = [line for line in IMPORTS if line != "import a.C"]
        path = self.init_repo({"App.kt": text(*head)})["App.kt"]
        edited = [*head[:5], "import a.C", *head[5:], "val x = C"]
        path.write_text(text(*edited), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(path.read_text(encoding="utf-8"), text(*IMPORTS, "val x = C"))

    def test_refused_merge_keeps_file_and_still_reports(self):
        path = self.init_repo({"App.kt": text("w", "p", "q", "x", "r")})["App.kt"]
        edited = text("x", "p", "q", "x", "r")
        path.write_text(edited, encoding="utf-8")
        self.ktlint.write_text(
            "#!/bin/sh\n"
            'case " $* " in *" --format "*) printf \'p\\nq\\nx\\nx\\nr\\n\'; exit 0 ;; esac\n'
            "echo '<stdin>:1:1: Cannot fix this (custom:unfixable)' >&2\n"
            "exit 1\n",
            encoding="utf-8",
        )
        result = self.run_hook(self.payload(path))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, HEADER.format(path) + f"{path}:1:1: Cannot fix this (custom:unfixable)\n")
        self.assertEqual(path.read_text(encoding="utf-8"), edited)


class TestChangedModeFallback(GitRepoCase):
    def test_untracked_file_is_formatted_whole(self):
        self.init_repo({"Other.kt": "x\n"})
        path = self.make_file("App.kt", text(*OLD))
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [self.whole_file_call(path)])
        self.assertNotIn("  ", path.read_text(encoding="utf-8"))

    def test_repo_without_commits_formats_whole_file(self):
        path = self.init_repo({"App.kt": text(*OLD)}, commit=False)["App.kt"]
        self.git("add", "App.kt")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [self.whole_file_call(path)])

    def test_file_outside_repo_is_formatted_whole(self):
        path = self.make_file("App.kt", text(*OLD))
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [self.whole_file_call(path)])
        self.assertNotIn("  ", path.read_text(encoding="utf-8"))

    def test_missing_git_command_is_silent_and_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path), drop_tools=("git",)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_file_outside_repo_without_git_command_is_formatted_whole(self):
        path = self.make_file("App.kt", text(*OLD))
        self.assertSilent(self.run_hook(self.payload(path), drop_tools=("git",)))
        self.assertEqual(self.calls(), [self.whole_file_call(path)])
        self.assertNotIn("  ", path.read_text(encoding="utf-8"))

    def test_git_file_marks_repo_when_git_command_is_missing(self):
        path = self.make_file("sub/App.kt", text(*OLD, "added  line"))
        (self.proj / ".git").write_text("gitdir: /elsewhere\n", encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path), drop_tools=("git",)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_corrupt_index_is_silent_and_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        (self.proj / ".git" / "index").write_text("garbage", encoding="utf-8")
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_git_refusing_the_repo_is_silent_and_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        real = shutil.which("git")
        git = self.bin / "git"
        git.unlink()
        git.write_text(
            "#!/bin/sh\n"
            'case " $* " in *" rev-parse "*) echo "fatal: detected dubious ownership" >&2; exit 128 ;; esac\n'
            f'exec "{real}" "$@"\n',
            encoding="utf-8",
        )
        git.chmod(0o755)
        self.assertSilent(self.run_hook(self.payload(path)))
        self.assertEqual(self.calls(), [])
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_empty_ktlint_output_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.fake_ktlint(self.ktlint)
        self.assertEqual(self.run_hook(self.payload(path)).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_ktlint_usage_error_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.ktlint.write_text("#!/bin/sh\necho 'fun x() {}'\nexit 2\n", encoding="utf-8")
        self.assertEqual(self.run_hook(self.payload(path)).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))

    def test_missing_select_tool_keeps_file(self):
        path = self.init_repo({"App.kt": text(*OLD)})["App.kt"]
        path.write_text(text(*OLD, "added  line"), encoding="utf-8")
        self.assertEqual(self.run_hook(self.payload(path), drop_tools=("diff",)).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), text(*OLD, "added  line"))


class TestHooksConfig(unittest.TestCase):
    def test_post_tool_use_entry(self):
        hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))["hooks"]
        entries = hooks["PostToolUse"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry.get("matcher"), "Edit|Write|MultiEdit")
        self.assertEqual(len(entry["hooks"]), 1)
        hook = entry["hooks"][0]
        self.assertEqual(hook["type"], "command")
        self.assertEqual(hook["command"], 'sh "${CLAUDE_PLUGIN_ROOT}/hooks/ktlint-format.sh"')
        self.assertIsInstance(hook["timeout"], int)
        self.assertTrue(10 < hook["timeout"] <= 60)
        self.assertNotIn("async", hook)

    def test_script_shebang_and_mode(self):
        self.assertEqual(SCRIPT.read_text(encoding="utf-8").splitlines()[0], "#!/bin/sh")
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        try:
            out = subprocess.run(
                ["git", "ls-files", "-s", "hooks/ktlint-format.sh"],
                cwd=ROOT_DIR, capture_output=True, text=True, timeout=10,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        if out.strip():
            self.assertTrue(out.startswith("100755"), out)


if __name__ == "__main__":
    unittest.main()
