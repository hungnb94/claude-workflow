#!/usr/bin/env python3
"""Unit tests for skills/feature-workflow/run-commands.sh."""

import os
import shlex
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "feature-workflow" / "run-commands.sh"
TIMEOUT = 30


def run(*args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, timeout=TIMEOUT)


def wait_for(check):
    deadline = time.monotonic() + TIMEOUT
    while not check():
        if time.monotonic() > deadline:
            raise AssertionError("condition not met in time")
        time.sleep(0.05)


def is_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class TestRunCommands(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pid_file = Path(tmp.name) / "grandchild.pid"
        self.spawns_grandchild = f"sleep 60 & echo $! > {shlex.quote(str(self.pid_file))}; sleep 60"

    def grandchild(self):
        return int(self.pid_file.read_text())

    def test_all_green_exits_zero(self):
        done = run("0", "true", "echo hello")
        self.assertEqual(done.returncode, 0)
        lines = done.stdout.splitlines()
        self.assertRegex(lines[0], r"^pid \d+$")
        self.assertIn("hello", lines)
        self.assertRegex(done.stdout, r"(?m)^exit 0 \| \d+s \| true$")
        self.assertRegex(done.stdout, r"(?m)^exit 0 \| \d+s \| echo hello$")

    def test_red_command_exits_one_and_the_next_one_still_runs(self):
        done = run("0", "exit 3", "true")
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stdout, r"(?m)^pid \d+$")
        self.assertRegex(done.stdout, r"(?m)^exit 3 \| \d+s \| exit 3$")
        self.assertRegex(done.stdout, r"(?m)^exit 0 \| \d+s \| true$")

    def test_a_command_that_ends_by_itself_leaves_nothing_it_started(self):
        done = run("0", f"sleep 60 & echo $! > {shlex.quote(str(self.pid_file))}")
        self.assertEqual(done.returncode, 0)
        wait_for(lambda: not is_alive(self.grandchild()))

    def test_time_limit_ends_the_command_and_what_it_started(self):
        done = run("1", self.spawns_grandchild)
        self.assertEqual(done.returncode, 124)
        self.assertRegex(done.stdout, r"(?m)^timed out \| \d+s \| sleep 60")
        wait_for(lambda: not is_alive(self.grandchild()))

    def test_term_ends_only_what_the_script_started(self):
        bystander = subprocess.Popen(["sleep", "60"])
        self.addCleanup(bystander.wait)
        self.addCleanup(bystander.kill)
        script = subprocess.Popen(["bash", str(SCRIPT), "0", self.spawns_grandchild],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.addCleanup(script.kill)
        wait_for(lambda: self.pid_file.is_file() and self.pid_file.read_text().strip())
        script.send_signal(signal.SIGTERM)
        out, _ = script.communicate(timeout=TIMEOUT)
        self.assertEqual(script.returncode, 143)
        self.assertIn("stopped | sleep 60", out)
        wait_for(lambda: not is_alive(self.grandchild()))
        self.assertIsNone(bystander.poll())

    def test_wrong_call_exits_two(self):
        for args in ((), ("0",), ("abc", "true"), ("-1", "true")):
            with self.subTest(args=args):
                done = run(*args)
                self.assertEqual(done.returncode, 2)
                self.assertIn("usage: run-commands.sh", done.stderr)
                self.assertEqual(done.stdout, "")


if __name__ == "__main__":
    unittest.main()
