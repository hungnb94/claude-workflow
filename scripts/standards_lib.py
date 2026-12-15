"""
Parsers shared by verify-standards.py and standards_diff.py for skills that keep their sources in
references.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

EXCLUDED_SKILLS = ("atomic-commit", "issue-writing", "pr-explainer")

ACCESSED = re.compile(r"\bAccessed (\d{4}-\d{2}-\d{2})\b")
LIBRARY = re.compile(r"\bLibrary: ")
VERSION = re.compile(r"\bVersion \d+\.\d+\.\d+\b")
SOURCE_START = re.compile(r"^(\d+)\. ")
SOURCES_HEADING = re.compile(r"^## Sources\s*$")
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\](?!\()")
PRINCIPLE_ID = re.compile(r"\(([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\)")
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


def prose_lines(text: str):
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
        for index, line in prose_lines(text)
        for match in CITATION.finditer(line)
        for number in match.group(1).split(",")
    ]


def covered_skills(repo_root: Path) -> list[Path]:
    return sorted(
        references.parent
        for references in (repo_root / "skills").glob("*/references.md")
        if references.parent.name not in EXCLUDED_SKILLS
    )


def updatable_skills(repo_root: Path) -> list[Path]:
    """Covered skills whose references.md has numbered sources, the only ones update-standards can refresh."""
    return [skill for skill in covered_skills(repo_root) if parse_sources((skill / "references.md").read_text())]


def rule_files(skill: Path) -> list[Path]:
    return sorted(path for path in skill.glob("*.md") if path.name != "references.md")
