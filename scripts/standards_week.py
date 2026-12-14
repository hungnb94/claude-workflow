#!/usr/bin/env python3
"""
Helper for .github/workflows/update-standards.yml.
Every subcommand prints key=value lines to stdout for $GITHUB_OUTPUT; errors go to stderr.

Usage:
  python3 scripts/standards_week.py pick [--week N] [--skill S] [--topic T]
  python3 scripts/standards_week.py check --base BASE [--head HEAD]
  python3 scripts/standards_week.py pr-meta --skill S
  python3 scripts/standards_week.py version
  python3 scripts/standards_week.py verify-release --base BASE
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from standards_lib import covered_skills  # noqa: E402

SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SKILLS_PREFIX = "skills/"
RELEASE_PREFIX = "chore(release):"
MANIFESTS = (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json")
PLUGIN_MANIFEST = MANIFESTS[0]
BRANCH_PREFIX = "update-standards/"
MAX_TITLE = 72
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


def outside_skills(paths: list[str], allowed: tuple[str, ...] = ()) -> list[str]:
    return [path for path in paths if not path.startswith(SKILLS_PREFIX) and path not in allowed]


def check_problems(subjects: list[str], paths: list[str]) -> list[str]:
    problems = [f"path outside skills/**: {path}" for path in outside_skills(paths)]
    problems += [f"release commit made by the model: {subject}" for subject in subjects if subject.startswith(RELEASE_PREFIX)]
    return problems


def pr_title(skill: str, topic: str) -> str:
    template = f"feat({skill}): refresh {{}} standards"
    room = MAX_TITLE - len(template.format(""))
    return template.format(topic[:room].rstrip("-"))


def branch_topic(branch: str, skill: str) -> str | None:
    prefix = f"{BRANCH_PREFIX}{skill}-"
    if not branch.startswith(prefix):
        return None
    topic = branch[len(prefix):]
    return topic if is_slug(topic) else None


def release_problem(subjects: list[str], version: str) -> str | None:
    releases = [subject for subject in subjects if subject.startswith(RELEASE_PREFIX)]
    if len(releases) != 1:
        return f"expected exactly one '{RELEASE_PREFIX}' commit, found {len(releases)}"
    if subjects[-1] != releases[0]:
        return f"the '{RELEASE_PREFIX}' commit must be the last commit"
    expected = f"{RELEASE_PREFIX} bump version to {version}"
    if releases[0] != expected:
        return f"release subject is '{releases[0]}', expected '{expected}'"
    return None


def read_version(manifest_text: str) -> str:
    try:
        version = json.loads(manifest_text).get("version")
    except (ValueError, AttributeError):
        version = None
    if not isinstance(version, str) or not version:
        raise RuntimeError(f"{PLUGIN_MANIFEST} has no version")
    return version


def _git(repo_root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo_root, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def commit_subjects(repo_root: Path, base: str, head: str) -> list[str]:
    return _git(repo_root, "log", "--format=%s", "--reverse", f"{base}..{head}").splitlines()


def changed_paths(repo_root: Path, base: str, head: str) -> list[str]:
    return _git(repo_root, "diff", "--name-only", "--no-renames", base, head).splitlines()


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


def cmd_check(args, repo_root: Path) -> int:
    try:
        subjects = commit_subjects(repo_root, args.base, args.head)
        if not subjects:
            print("publish=false")
            return 0
        problems = check_problems(subjects, changed_paths(repo_root, args.base, args.head))
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("publish=true")
    return 0


def cmd_pr_meta(args, repo_root: Path) -> int:
    try:
        branch = _git(repo_root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    topic = branch_topic(branch, args.skill)
    if topic is None:
        print(f"branch '{branch}' is not {BRANCH_PREFIX}{args.skill}-<topic> with a slug topic", file=sys.stderr)
        return 1
    print(f"branch={branch}")
    print(f"topic={topic}")
    print(f"title={pr_title(args.skill, topic)}")
    return 0


def cmd_version(args, repo_root: Path) -> int:
    try:
        text = (repo_root / PLUGIN_MANIFEST).read_text(encoding="utf-8")
        version = read_version(text)
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"version={version}")
    return 0


def cmd_verify_release(args, repo_root: Path) -> int:
    try:
        version = read_version(_git(repo_root, "show", f"HEAD:{PLUGIN_MANIFEST}"))
        subjects = commit_subjects(repo_root, args.base, "HEAD")
        paths = changed_paths(repo_root, args.base, "HEAD")
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    problems = [f"path outside the allowed zone: {path}" for path in outside_skills(paths, MANIFESTS)]
    problem = release_problem(subjects, version)
    if problem:
        problems.append(problem)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"version={version}")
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

    check = commands.add_parser("check", parents=[common], help="Check the commits the model made on top of BASE")
    check.add_argument("--base", required=True, help="Commit the run started from")
    check.add_argument("--head", default="HEAD", help="Tip of the model's commits (default: HEAD)")
    check.set_defaults(run=cmd_check)

    meta = commands.add_parser("pr-meta", parents=[common], help="Derive the PR title from the current branch")
    meta.add_argument("--skill", required=True, help="Skill the branch was made for")
    meta.set_defaults(run=cmd_pr_meta)

    commands.add_parser("version", parents=[common], help="Print the version in plugin.json").set_defaults(run=cmd_version)

    release = commands.add_parser("verify-release", parents=[common], help="Check the commits after the version bump")
    release.add_argument("--base", required=True, help="Commit the run started from")
    release.set_defaults(run=cmd_verify_release)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root()
    return args.run(args, repo_root)


if __name__ == "__main__":
    sys.exit(main())
