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

from standards_lib import CITATION, _prose_lines

ITEM_START = re.compile(r"^\s*(?:-|\d+\.) ")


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
