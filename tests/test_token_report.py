#!/usr/bin/env python3
"""Unit tests for scripts/token-report.py."""

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "token_report", ROOT_DIR / "scripts" / "token-report.py"
)
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)


def usage_line(inp, out, cread=0, ccreate=0, msg_id=None, request_id=None):
    message = {"usage": {
        "input_tokens": inp,
        "output_tokens": out,
        "cache_read_input_tokens": cread,
        "cache_creation_input_tokens": ccreate,
    }}
    if msg_id:
        message["id"] = msg_id
    record = {"type": "assistant", "message": message}
    if request_id:
        record["requestId"] = request_id
    return json.dumps(record)


class TokenReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.session = Path(self.tmp.name) / "abc"
        sub = self.session / "subagents"
        sub.mkdir(parents=True)
        self.main_file = Path(self.tmp.name) / "abc.jsonl"
        self.main_file.write_text("\n".join([
            usage_line(10, 5, 100, 20),
            json.dumps({"type": "user", "message": {"content": "hi"}}),
            "not json",
            usage_line(1, 2, 3, 4),
        ]) + "\n")
        (sub / "agent-x1.jsonl").write_text(usage_line(7, 8, 9, 10) + "\n")
        (sub / "agent-x1.meta.json").write_text(json.dumps({"agentType": "workflow:fw-3-implement"}))
        (sub / "agent-y2.jsonl").write_text(usage_line(1, 1) + "\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_summarize_single_file_counts_as_main(self):
        summary = tr.summarize([self.main_file])
        self.assertEqual(summary["main"], {"input": 11, "output": 7, "cache_read": 103, "cache_creation": 24})

    def test_summarize_counts_repeated_message_id_once(self):
        path = Path(self.tmp.name) / "dup.jsonl"
        path.write_text("\n".join([
            usage_line(5, 1, msg_id="m1"),
            usage_line(5, 3, msg_id="m1"),
            usage_line(2, 2, request_id="r1"),
            usage_line(2, 2, request_id="r1"),
            usage_line(1, 1),
        ]) + "\n")
        summary = tr.summarize([path])
        self.assertEqual(summary["main"]["input"], 8)
        self.assertEqual(summary["main"]["output"], 6)

    def test_session_dir_includes_subagents_named_by_meta_or_file(self):
        paths = tr.collect_paths(self.session)
        summary = tr.summarize(paths)
        self.assertEqual(summary["workflow:fw-3-implement"]["input"], 7)
        self.assertEqual(summary["agent-y2"]["output"], 1)
        self.assertIn("main", summary)

    def test_project_dir_labels_other_sessions_by_file(self):
        (self.session / "other.jsonl").write_text(usage_line(3, 3) + "\n")
        summary = tr.summarize(tr.collect_paths(self.session))
        self.assertEqual(summary["main"]["input"], 11)
        self.assertEqual(summary["other"]["input"], 3)

    def test_project_dir_includes_subagents_of_each_session(self):
        other_sub = self.session / "other" / "subagents"
        other_sub.mkdir(parents=True)
        (self.session / "other.jsonl").write_text(usage_line(3, 3) + "\n")
        (other_sub / "agent-z3.jsonl").write_text(usage_line(4, 4) + "\n")
        summary = tr.summarize(tr.collect_paths(self.session))
        self.assertEqual(summary["agent-z3"]["input"], 4)

    def test_main_counts_file_given_twice_once(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            tr.main([str(self.main_file), str(self.session)])
        main_row = [l for l in buf.getvalue().splitlines() if l.startswith("main")][0]
        self.assertEqual(main_row.split()[1], "11")

    def test_format_report_has_total_row(self):
        summary = {"main": {"input": 1, "output": 2, "cache_read": 3, "cache_creation": 4},
                   "a": {"input": 10, "output": 20, "cache_read": 30, "cache_creation": 40}}
        report = tr.format_report(summary)
        total = [l for l in report.splitlines() if l.startswith("total")][0]
        self.assertEqual(total.split()[1:], ["11", "22", "33", "44"])

    def test_main_prints_report(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = tr.main([str(self.session)])
        self.assertEqual(code, 0)
        self.assertIn("workflow:fw-3-implement", buf.getvalue())

    def test_main_missing_path_returns_error(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(tr.main([str(Path(self.tmp.name) / "nope")]), 2)


if __name__ == "__main__":
    unittest.main()
