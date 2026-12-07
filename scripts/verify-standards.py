#!/usr/bin/env python3
"""
Zero-dependency checks for skills that keep their sources in references.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

ACCESSED = re.compile(r"\bAccessed (\d{4}-\d{2}-\d{2})\b")
LIBRARY = re.compile(r"\bLibrary: ")
VERSION = re.compile(r"\bVersion \d+\.\d+(\.\d+)?\b")
SOURCE_START = re.compile(r"^(\d+)\. ")
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\](?!\()")
PRINCIPLE_ID = re.compile(r"\(([A-Z]\d+)\)")
PRINCIPLE_ROW = re.compile(r"^\|\s*([A-Z]\d+)\s*\|")
INLINE_CODE = re.compile(r"`[^`]*`")
FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True)
class Source:
    number: int
    line: int
    text: str


def parse_sources(text: str) -> list[Source]:
    sources = []
    number = start = None
    lines: list[str] = []
    for index, line in enumerate(text.splitlines(), 1):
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
        (index, match.group(1))
        for index, line in _prose_lines(text)
        for match in PRINCIPLE_ID.finditer(line)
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


def source_problems(source: Source) -> list[str]:
    problems = []
    if not ACCESSED.search(source.text):
        problems.append("missing 'Accessed YYYY-MM-DD'")
    if LIBRARY.search(source.text) and not VERSION.search(source.text):
        problems.append("library source missing 'Version x.y.z'")
    return problems


def has_contents(text: str) -> bool:
    first_section = re.search(r"^## (.*)$", text, flags=re.MULTILINE)
    return bool(first_section) and first_section.group(1).strip() == "Contents"
