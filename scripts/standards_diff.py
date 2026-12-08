"""
Diff-mode checks for standards skills: find the rules a change adds, edits, or deletes, and check each
new or edited rule against the source policy.

A rule is a list item in prose (a `- ` or `N. ` line and its indented continuation lines) that cites at
least one source `[n]` in the base or the head version.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from standards_lib import CITATION, Source, _prose_lines, parse_sources  # noqa: F401

MIN_SOURCES = 3
MIN_ORGS = 2
MAX_CHANGES = 10
DEPRECATION_MARK = "Official deprecation notice"

ITEM_START = re.compile(r"^\s*(?:-|\d+\.) ")
ORG = re.compile(r"\bOrg: (.+?)\.(?:\s|$)", flags=re.MULTILINE)


@dataclass(frozen=True)
class RuleChange:
    path: str
    kind: str
    line: int
    citations: tuple[int, ...]


@dataclass(frozen=True)
class _Item:
    line: int
    text: str
    citations: tuple[int, ...]


def _citations(prose: str) -> tuple[int, ...]:
    numbers = (int(n) for match in CITATION.finditer(prose) for n in match.group(1).split(","))
    return tuple(dict.fromkeys(numbers))


def _items(text: str) -> list[_Item]:
    raw = text.splitlines()
    blocks: list[tuple[int, list[str], list[str]]] = []
    current = None
    for index, prose in _prose_lines(text):
        line = raw[index - 1]
        if ITEM_START.match(line):
            current = (index, [line], [prose])
            blocks.append(current)
        elif current is not None and line.strip() and line[0].isspace():
            current[1].append(line)
            current[2].append(prose)
        else:
            current = None
    return [_Item(start, "\n".join(lines), _citations("\n".join(prose))) for start, lines, prose in blocks]


def rule_changes(path: str, base_text: str, head_text: str) -> list[RuleChange]:
    base, head = _items(base_text), _items(head_text)
    matcher = SequenceMatcher(None, [i.text for i in base], [i.text for i in head], autojunk=False)
    changes = []

    def add(kind: str, item: _Item, other: _Item | None = None):
        if item.citations or (other is not None and other.citations):
            changes.append(RuleChange(path, kind, item.line, item.citations))

    for tag, b1, b2, h1, h2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        old, new = base[b1:b2], head[h1:h2]
        paired = min(len(old), len(new)) if tag == "replace" else 0
        for before, after in zip(old[:paired], new[:paired]):
            add("edited", after, before)
        for after in new[paired:]:
            add("added", after)
        for before in old[paired:]:
            add("deleted", before)
    return sorted(changes, key=lambda c: (c.kind == "deleted", c.line))


def _org(source: Source) -> str | None:
    match = ORG.search(source.text)
    return match.group(1).strip().casefold() if match else None


def _skill_of(path: str) -> str:
    return path.rsplit("/", 1)[0]


def _rule_problems(change: RuleChange, sources: dict[int, Source]) -> list[str]:
    where = f"{change.path}:{change.line}"
    cited = [sources[n] for n in change.citations if n in sources]
    if any(DEPRECATION_MARK in source.text for source in cited):
        return []
    problems = []
    if len(cited) < MIN_SOURCES:
        problems.append(
            f"{where} {change.kind} rule cites {len(cited)} source(s), needs at least {MIN_SOURCES}"
            f" or one source marked '{DEPRECATION_MARK}'"
        )
    without_org = [source.number for source in cited if _org(source) is None]
    for number in without_org:
        problems.append(f"{where} {change.kind} rule cites source {number}, which has no 'Org: <name>.'")
    orgs = {_org(source) for source in cited} - {None}
    if not without_org and len(cited) >= MIN_SOURCES and len(orgs) < MIN_ORGS:
        problems.append(
            f"{where} {change.kind} rule cites sources from {len(orgs)} organization(s), needs at least {MIN_ORGS}"
        )
    return problems


def _source_problems(skill: str, base: list[Source], head: list[Source]) -> list[str]:
    before = {source.number: source.text for source in base}
    return [
        f"{skill}/references.md:{source.line} source {source.number} is new or edited but has no 'Org: <name>.'"
        for source in head
        if before.get(source.number) != source.text and _org(source) is None
    ]


def policy_problems(
    changes: list[RuleChange],
    base_sources: dict[str, list[Source]],
    head_sources: dict[str, list[Source]],
) -> list[str]:
    problems = []
    for change in changes:
        if change.kind == "deleted":
            continue
        sources = {source.number: source for source in head_sources.get(_skill_of(change.path), [])}
        problems += _rule_problems(change, sources)
    for skill, head in head_sources.items():
        problems += _source_problems(skill, base_sources.get(skill, []), head)
    if len(changes) > MAX_CHANGES:
        first_extra = changes[MAX_CHANGES]
        problems.append(
            f"{first_extra.path}:{first_extra.line} diff has {len(changes)} rule change(s), at most {MAX_CHANGES}"
            " per run; move the rest to Deferred"
        )
    return problems
