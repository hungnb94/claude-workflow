#!/usr/bin/env python3
"""
Helper for .github/workflows/update-standards.yml.
Every subcommand prints key=value lines to stdout for $GITHUB_OUTPUT; errors go to stderr.

Usage:
  python3 scripts/standards_week.py pick [--week N] [--skill S] [--topic T]
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from standards_lib import covered_skills  # noqa: E402

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
EXIT_BAD_INPUT = 2


class PickError(Exception):
    pass


def is_slug(value: str) -> bool:
    return bool(SLUG.match(value))


def skill_names(repo_root: Path) -> list[str]:
    return [skill.name for skill in covered_skills(repo_root)]


def pick_skill(skills: list[str], week: int, override: str | None) -> str:
    if not skills:
        raise PickError("no skill has a references.md")
    if override:
        if override not in skills:
            raise PickError(f"skill '{override}' is not in the list: {', '.join(sorted(skills))}")
        return override
    ordered = sorted(skills)
    return ordered[week % len(ordered)]


def find_repo_root() -> Path:
    current = Path(__file__).resolve().parent
    while current != current.parent:
        if (current / ".git").exists() or (current / ".claude-plugin").exists():
            return current
        current = current.parent
    return Path.cwd()


def current_iso_week() -> int:
    return datetime.now(timezone.utc).isocalendar()[1]


def cmd_pick(args, repo_root: Path) -> int:
    if args.topic and not is_slug(args.topic):
        print(f"topic '{args.topic}' must match {SLUG.pattern}", file=sys.stderr)
        return EXIT_BAD_INPUT
    week = args.week if args.week is not None else current_iso_week()
    try:
        skill = pick_skill(skill_names(repo_root), week, args.skill)
    except PickError as error:
        print(error, file=sys.stderr)
        return EXIT_BAD_INPUT
    print(f"skill={skill}")
    print(f"topic={args.topic or ''}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repo-root", type=str, default=None, help="Path to repository root (auto-detected if omitted)")

    parser = argparse.ArgumentParser(description="Helper for the weekly update-standards workflow.")
    commands = parser.add_subparsers(dest="command", required=True)

    pick = commands.add_parser("pick", parents=[common], help="Choose the skill for this week")
    pick.add_argument("--week", type=int, default=None, help="ISO week number (default: today, UTC)")
    pick.add_argument("--skill", default=None, help="Use this skill instead of the weekly one")
    pick.add_argument("--topic", default=None, help="Topic slug passed on to the skill")
    pick.set_defaults(run=cmd_pick)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root()
    return args.run(args, repo_root)


if __name__ == "__main__":
    sys.exit(main())
