#!/usr/bin/env python3
"""Report token usage per agent from Claude Code session transcripts.

Usage: token-report.py <session.jsonl | session-dir> [...]
A session dir is <projects>/<project>/<session-id>/; its main transcript is
the sibling <session-id>.jsonl and subagent transcripts are subagents/*.jsonl.
Other *.jsonl files directly in a given dir are reported by file name, and
their <name>/subagents/*.jsonl are included too. A file reached twice is
counted once.
"""

import json
import sys
from pathlib import Path

USAGE_FIELDS = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_creation": "cache_creation_input_tokens",
}
MAIN_AGENT = "main"


def collect_paths(target):
    """Return paths, or (path, label) pairs for files that are not the main session."""
    target = Path(target)
    if target.is_file():
        return [target]
    paths = []
    sibling = target.with_suffix(".jsonl")
    if sibling.is_file():
        paths.append(sibling)
    for path in sorted(target.glob("*.jsonl")):
        paths.append((path, path.stem))
        paths.extend(sorted((target / path.stem / "subagents").glob("*.jsonl")))
    paths.extend(sorted((target / "subagents").glob("*.jsonl")))
    return paths


def agent_name(path):
    path = Path(path)
    if path.parent.name != "subagents":
        return MAIN_AGENT
    meta = path.with_suffix(".meta.json")
    try:
        return json.loads(meta.read_text()).get("agentType") or path.stem
    except (OSError, ValueError):
        return path.stem


def summarize(paths):
    summary = {}
    for item in paths:
        path, name = item if isinstance(item, tuple) else (item, agent_name(item))
        totals = summary.setdefault(name, {key: 0 for key in USAGE_FIELDS})
        # Claude Code writes each content block of one message as its own
        # line repeating the same usage, so count each message id once.
        by_id = {}
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                message = record.get("message") if isinstance(record, dict) else None
                usage = message.get("usage") if isinstance(message, dict) else None
                if not isinstance(usage, dict):
                    continue
                key = message.get("id") or record.get("requestId") or len(by_id)
                by_id[key] = usage
        for usage in by_id.values():
            for key, field in USAGE_FIELDS.items():
                totals[key] += usage.get(field) or 0
    return summary


def format_report(summary):
    columns = list(USAGE_FIELDS)
    rows = [(name, [summary[name][c] for c in columns]) for name in sorted(summary)]
    rows.append(("total", [sum(summary[n][c] for n in summary) for c in columns]))
    width = max(len(name) for name, _ in rows + [("agent", None)])
    lines = ["agent".ljust(width) + "".join(f"{c:>16}" for c in columns)]
    for name, values in rows:
        lines.append(name.ljust(width) + "".join(f"{v:>16}" for v in values))
    return "\n".join(lines)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print(__doc__.strip())
        return 2
    paths = []
    for arg in args:
        if not Path(arg).exists():
            print(f"not found: {arg}")
            return 2
        paths.extend(collect_paths(arg))
    seen = set()
    unique = []
    for item in paths:
        resolved = Path(item[0] if isinstance(item, tuple) else item).resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique.append(item)
    print(format_report(summarize(unique)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
