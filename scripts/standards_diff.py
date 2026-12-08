"""
Diff-mode checks for standards skills: find the rules a change adds, edits, or deletes, and check each
new or edited rule against the source policy.

A rule is a block of prose that cites at least one source `[n]` or principle ID `(C1)` in the base or the
head version. A block is a list item (a `- ` or `N. ` line and its indented continuation lines) or a
paragraph (consecutive non-blank lines that are not list items, headings, or table rows). Fenced code is
not prose. Principle IDs make a block count as a rule, but only `[n]` citations count toward the source
threshold.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from standards_lib import CITATION, PRINCIPLE_ID, Source, covered_skills, parse_sources, prose_lines, rule_files

MIN_SOURCES = 3
MIN_ORGS = 2
MAX_CHANGES = 10
DEPRECATION_MARK = "Official deprecation notice"

ITEM_START = re.compile(r"^\s*(?:-|\d+\.) ")
BLOCK_BREAK = re.compile(r"^\s*(?:#|\|)")
ORG = re.compile(
    r"\bOrg: (.+?)\.(?=\s+(?:Accessed\b|Library:|Version\b|" + re.escape(DEPRECATION_MARK) + r")|\s*$)"
)


@dataclass(frozen=True)
class RuleChange:
    path: str
    kind: str
    line: int
    citations: tuple[int, ...]


@dataclass(frozen=True)
class _Block:
    line: int
    text: str
    citations: tuple[int, ...]
    cites_principle: bool

    @property
    def is_rule(self) -> bool:
        return bool(self.citations) or self.cites_principle


def _citations(prose: str) -> tuple[int, ...]:
    numbers = (int(n) for match in CITATION.finditer(prose) for n in match.group(1).split(","))
    return tuple(dict.fromkeys(numbers))


def _blocks(text: str) -> list[_Block]:
    raw = text.splitlines()
    blocks: list[tuple[int, list[str], list[str]]] = []
    current = None
    current_is_item = False
    previous = 0
    for index, prose in prose_lines(text):
        line = raw[index - 1]
        if index != previous + 1:
            current = None
        previous = index
        if not line.strip() or BLOCK_BREAK.match(line):
            current = None
            continue
        starts_item = bool(ITEM_START.match(line))
        continues = current is not None and not starts_item and (line[0].isspace() or not current_is_item)
        if continues:
            current[1].append(line)
            current[2].append(prose)
        else:
            current = (index, [line], [prose])
            current_is_item = starts_item
            blocks.append(current)
    result = []
    for start, lines, prose in blocks:
        joined = "\n".join(prose)
        result.append(_Block(start, "\n".join(lines), _citations(joined), bool(PRINCIPLE_ID.search(joined))))
    return result


def rule_changes(path: str, base_text: str, head_text: str) -> list[RuleChange]:
    base, head = _blocks(base_text), _blocks(head_text)
    matcher = SequenceMatcher(None, [i.text for i in base], [i.text for i in head], autojunk=False)
    changes = []

    def add(kind: str, item: _Block, other: _Block | None = None):
        if item.is_rule or (other is not None and other.is_rule):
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


def _metadata_lines(source: Source) -> list[str]:
    return source.text.splitlines()[1:]


def _is_deprecation_notice(source: Source) -> bool:
    return any(DEPRECATION_MARK in line for line in _metadata_lines(source))


def _org(source: Source) -> str | None:
    match = next(filter(None, (ORG.search(line) for line in _metadata_lines(source))), None)
    return match.group(1).strip().casefold() if match else None


def _skill_of(path: str) -> str:
    return path.rsplit("/", 1)[0]


def _rule_problems(change: RuleChange, sources: dict[int, Source]) -> list[str]:
    where = f"{change.path}:{change.line}"
    cited = [sources[n] for n in change.citations if n in sources]
    if any(_is_deprecation_notice(source) for source in cited):
        return []
    problems = []
    if len(cited) < MIN_SOURCES:
        problems.append(
            f"{where} {change.kind} rule cites {len(cited)} source(s) as [n], needs at least {MIN_SOURCES}"
            f" cited as [n] (principle IDs like (C1) do not count) or one source marked '{DEPRECATION_MARK}'"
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


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo_root, capture_output=True, text=True)


def read_at(repo_root: Path, ref: str, rel_path: str) -> str:
    result = _git(repo_root, "show", f"{ref}:{rel_path}")
    return result.stdout if result.returncode == 0 else ""


def _read_head(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def _rule_paths(repo_root: Path, base: str, skill: Path) -> list[str]:
    rel_skill = skill.relative_to(repo_root).as_posix()
    listed = _git(repo_root, "ls-tree", "--name-only", base, f"{rel_skill}/").stdout.split()
    at_base = {p for p in listed if p.endswith(".md") and not p.endswith("/references.md")}
    at_head = {path.relative_to(repo_root).as_posix() for path in rule_files(skill)}
    return sorted(at_base | at_head)


def check_diff(repo_root: Path, base: str) -> bool:
    print(f"[INFO] Running Diff Policy Check (base: {base})...")
    if _git(repo_root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        print(f"[FAIL] '{base}' is not a commit in {repo_root}")
        return False
    changes: list[RuleChange] = []
    base_sources: dict[str, list[Source]] = {}
    head_sources: dict[str, list[Source]] = {}
    for skill in covered_skills(repo_root):
        rel_skill = skill.relative_to(repo_root).as_posix()
        for rel_path in _rule_paths(repo_root, base, skill):
            changes += rule_changes(rel_path, read_at(repo_root, base, rel_path), _read_head(repo_root / rel_path))
        references = f"{rel_skill}/references.md"
        base_sources[rel_skill] = parse_sources(read_at(repo_root, base, references))
        head_sources[rel_skill] = parse_sources(_read_head(repo_root / references))
    problems = policy_problems(changes, base_sources, head_sources)
    for problem in problems:
        print(f"[FAIL] {problem}")
    if not problems:
        print(f"[PASS] {len(changes)} rule change(s) since {base} meet the source policy")
    return not problems
