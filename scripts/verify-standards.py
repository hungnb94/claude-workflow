#!/usr/bin/env python3
"""
Zero-dependency checks for skills that keep their sources in references.md.
Validates, for every covered skill:
1. Each [n] citation in a rule file has source n in references.md.
2. Each principle ID like (C1) is listed in the Principles table of references.md.
3. Each source has 'Accessed YYYY-MM-DD'; a 'Library:' source also has 'Version x.y.z'.
4. SKILL.md stays under 500 lines.
5. Any other .md file over 100 lines starts with a '## Contents' section.

Usage:
  python3 scripts/verify-standards.py
  python3 scripts/verify-standards.py --list-skills
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

EXCLUDED_SKILLS = ("atomic-commit", "issue-writing", "pr-explainer")
MAX_SKILL_LINES = 500
MAX_LINES_WITHOUT_CONTENTS = 100

ACCESSED = re.compile(r"\bAccessed (\d{4}-\d{2}-\d{2})\b")
LIBRARY = re.compile(r"\bLibrary: ")
VERSION = re.compile(r"\bVersion \d+\.\d+\.\d+\b")
SOURCE_START = re.compile(r"^(\d+)\. ")
SOURCES_HEADING = re.compile(r"^## Sources\s*$")
PRINCIPLES_HEADING = re.compile(r"^## Principles\s*$", flags=re.MULTILINE)
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\](?!\()")
PRINCIPLE_ID = re.compile(r"\(([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\)")
PRINCIPLE_ROW = re.compile(r"^\|\s*([A-Z]\d+)\s*\|")
INLINE_CODE = re.compile(r"`[^`]*`")
FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True)
class Source:
    number: int
    line: int
    text: str


def _source_lines(text: str) -> list[tuple[int, str]]:
    numbered = list(enumerate(text.splitlines(), 1))
    heading = next((i for i, (_, line) in enumerate(numbered) if SOURCES_HEADING.match(line)), None)
    if heading is None:
        return numbered
    end = next((i for i in range(heading + 1, len(numbered)) if numbered[i][1].startswith("## ")), len(numbered))
    return numbered[heading + 1:end]


def parse_sources(text: str) -> list[Source]:
    sources = []
    number = start = None
    lines: list[str] = []
    for index, line in _source_lines(text):
        match = SOURCE_START.match(line)
        if match:
            if number is not None:
                sources.append(Source(number, start, "\n".join(lines)))
            number, start, lines = int(match.group(1)), index, [line]
        elif number is not None and line.strip() and line[0].isspace():
            lines.append(line)
        elif number is not None:
            sources.append(Source(number, start, "\n".join(lines)))
            number = None
    if number is not None:
        sources.append(Source(number, start, "\n".join(lines)))
    return sources


def _prose_lines(text: str):
    in_fence = False
    for index, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield index, INLINE_CODE.sub("", line)


def extract_citations(text: str) -> list[tuple[int, int]]:
    return [
        (index, int(number))
        for index, line in _prose_lines(text)
        for match in CITATION.finditer(line)
        for number in match.group(1).split(",")
    ]


def extract_principle_ids(text: str) -> list[tuple[int, str]]:
    return [
        (index, principle.strip())
        for index, line in _prose_lines(text)
        for match in PRINCIPLE_ID.finditer(line)
        for principle in match.group(1).split(",")
    ]


def _section(text: str, heading: str) -> str:
    parts = re.split(rf"^## {re.escape(heading)}\s*$", text, maxsplit=1, flags=re.MULTILINE)
    if len(parts) < 2:
        return ""
    return re.split(r"^## ", parts[1], maxsplit=1, flags=re.MULTILINE)[0]


def parse_principles(text: str) -> set[str]:
    return {
        match.group(1)
        for line in _section(text, "Principles").splitlines()
        for match in [PRINCIPLE_ROW.match(line)]
        if match
    }


def _is_valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def source_problems(source: Source) -> list[str]:
    problems = []
    accessed = ACCESSED.search(source.text)
    if not accessed:
        problems.append("missing 'Accessed YYYY-MM-DD'")
    elif not _is_valid_date(accessed.group(1)):
        problems.append(f"invalid access date '{accessed.group(1)}'")
    if LIBRARY.search(source.text) and not VERSION.search(source.text):
        problems.append("library source missing 'Version x.y.z'")
    return problems


def has_contents(text: str) -> bool:
    first_section = re.search(r"^## (.*)$", text, flags=re.MULTILINE)
    return bool(first_section) and first_section.group(1).strip() == "Contents"


def find_repo_root() -> Path:
    current = Path(__file__).resolve().parent
    while current != current.parent:
        if (current / ".git").exists() or (current / ".claude-plugin").exists():
            return current
        current = current.parent
    return Path.cwd()


def covered_skills(repo_root: Path) -> list[Path]:
    return sorted(
        references.parent
        for references in (repo_root / "skills").glob("*/references.md")
        if references.parent.name not in EXCLUDED_SKILLS
    )


def _rule_files(skill: Path) -> list[Path]:
    return sorted(path for path in skill.glob("*.md") if path.name != "references.md")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _rel(path: Path, repo_root: Path) -> Path:
    return path.relative_to(repo_root)


def check_citations(repo_root: Path) -> bool:
    print("[INFO] Running Citation Check...")
    all_valid = True
    for skill in covered_skills(repo_root):
        numbers = {source.number for source in parse_sources(_read(skill / "references.md"))}
        cited = 0
        skill_valid = True
        for path in _rule_files(skill):
            for line, number in extract_citations(_read(path)):
                cited += 1
                if number not in numbers:
                    print(f"[FAIL] {_rel(path, repo_root)}:{line} cites [{number}] but references.md has no source {number}")
                    skill_valid = False
        if skill_valid:
            print(f"[PASS] {_rel(skill, repo_root)}: {cited} citation(s) match references.md")
        all_valid = all_valid and skill_valid
    return all_valid


def check_principles(repo_root: Path) -> bool:
    print("[INFO] Running Principle ID Check...")
    all_valid = True
    for skill in covered_skills(repo_root):
        references = _read(skill / "references.md")
        if not PRINCIPLES_HEADING.search(references):
            continue
        principles = parse_principles(references)
        cited = 0
        skill_valid = True
        for path in _rule_files(skill):
            for line, principle in extract_principle_ids(_read(path)):
                cited += 1
                if principle not in principles:
                    print(f"[FAIL] {_rel(path, repo_root)}:{line} cites ({principle}) but the Principles table has no {principle}")
                    skill_valid = False
        if skill_valid:
            print(f"[PASS] {_rel(skill, repo_root)}: {cited} principle ID(s) match the Principles table")
        all_valid = all_valid and skill_valid
    return all_valid


def check_sources(repo_root: Path) -> bool:
    print("[INFO] Running Source Metadata Check...")
    all_valid = True
    for skill in covered_skills(repo_root):
        references = skill / "references.md"
        sources = parse_sources(_read(references))
        skill_valid = True
        for source in sources:
            for problem in source_problems(source):
                print(f"[FAIL] {_rel(references, repo_root)}:{source.line} source {source.number}: {problem}")
                skill_valid = False
        if skill_valid:
            print(f"[PASS] {_rel(references, repo_root)}: {len(sources)} source(s) have access date and version")
        all_valid = all_valid and skill_valid
    return all_valid


def check_skill_size(repo_root: Path) -> bool:
    print(f"[INFO] Running SKILL.md Size Check (limit: under {MAX_SKILL_LINES} lines)...")
    all_valid = True
    for skill in covered_skills(repo_root):
        path = skill / "SKILL.md"
        if not path.is_file():
            continue
        count = len(_read(path).splitlines())
        if count >= MAX_SKILL_LINES:
            print(f"[FAIL] {_rel(path, repo_root)}:{count} has {count} lines, keep it under {MAX_SKILL_LINES}")
            all_valid = False
        else:
            print(f"[PASS] {_rel(path, repo_root)}: {count} lines")
    return all_valid


def check_contents(repo_root: Path) -> bool:
    print(f"[INFO] Running Contents Check (files over {MAX_LINES_WITHOUT_CONTENTS} lines)...")
    all_valid = True
    for skill in covered_skills(repo_root):
        for path in sorted(skill.glob("*.md")):
            if path.name == "SKILL.md":
                continue
            text = _read(path)
            count = len(text.splitlines())
            if count > MAX_LINES_WITHOUT_CONTENTS and not has_contents(text):
                print(f"[FAIL] {_rel(path, repo_root)}:1 has {count} lines but no '## Contents' section at the top")
                all_valid = False
    if all_valid:
        print(f"[PASS] Every reference file over {MAX_LINES_WITHOUT_CONTENTS} lines has a contents list")
    return all_valid


def main():
    parser = argparse.ArgumentParser(
        description="Verify citations, source metadata, and size of skills that have references.md."
    )
    parser.add_argument(
        "--repo-root",
        type=str,
        default=None,
        help="Path to repository root (auto-detected if omitted)",
    )
    parser.add_argument(
        "--list-skills",
        action="store_true",
        help="Print the names of the skills these checks cover, one per line, and exit",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root()

    if args.list_skills:
        for skill in covered_skills(repo_root):
            print(skill.name)
        sys.exit(0)

    print(f"[INFO] Target repository root: {repo_root}")

    checks = [
        ("Citations", check_citations),
        ("Principle IDs", check_principles),
        ("Source Metadata", check_sources),
        ("SKILL.md Size", check_skill_size),
        ("Contents Lists", check_contents),
    ]

    failed_checks = []
    for name, check_fn in checks:
        print("-" * 60)
        if not check_fn(repo_root):
            failed_checks.append(name)

    print("=" * 60)
    if failed_checks:
        print(f"[SUMMARY] FAILED: {len(failed_checks)} check(s) failed:")
        for name in failed_checks:
            print(f"  - {name}")
        sys.exit(1)
    print("[SUMMARY] PASSED: All standards checks passed successfully.")
    sys.exit(0)


if __name__ == "__main__":
    main()
