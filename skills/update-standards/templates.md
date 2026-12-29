# Templates

Read by `update-standards`. The numbers below are the only ones. Change a number here, not in `SKILL.md`.
`scripts/standards_diff.py` holds the same thresholds, and a unit test keeps the two in step.

## Contents

- Numbers
- Source entry
- PR description

## Numbers

| Name | Value | Meaning |
|---|---|---|
| Min sources | 3 | Sources a new or edited rule cites, unless one is an official deprecation notice |
| Min organizations | 2 | Different `Org:` values among those sources |
| Max changes | 10 | Rules added, edited, or deleted in one run; the rest go to Deferred |
| Max sources reviewed | 15 | Sources from `references.md` read in one run, oldest `Accessed` first |
| Suggested max turns | 80 | Hard limit for an unattended run (#84): `--max-turns 80` |
| Suggested max budget USD | 5 | Hard limit for an unattended run (#84): `--max-budget-usd 5` |

`--max-sources N` lowers **Max sources reviewed** for one run. A larger N is capped at the table value.

## Source entry

Append each new source to `references.md` with the next free number. Never renumber an old source.
Do not rewrite an old source, except: when a new or edited rule cites it and it has no `Org:`,
add `Org: <name>.` at the start of its indented metadata line. Change nothing else of it
unless you re-checked the source itself.

A new source keeps the entry format the target `references.md` already uses for its first line,
then adds an indented metadata line:

- `android-standards`, `kmp-standards`, `rust-standards`: `N. Title - [text](url)`.
- `agent-authoring`: `N. Org - Title (date). <url>`.
- The metadata line holds `Org: <Organization>.`, then `Library: <group>:<artifact>, Version <x.y.z>.`
  when the source is a library (`Library: <crate>` for a Rust crate), then `Official deprecation notice.`
  when it is one, then `Accessed <YYYY-MM-DD>`.

`Org:` is the organization that publishes the source (Google, JetBrains, Anthropic), not the author.
A personal blog uses the author's name.
`Official deprecation notice.` is only for a notice from the owner of the API or tool,
and goes on the metadata line, never in the title.

```markdown
23. Jetpack Compose release notes - [developer.android.com/jetpack/androidx/releases/compose](https://developer.android.com/jetpack/androidx/releases/compose)
    Org: Google. Official deprecation notice. Accessed 2026-12-08
24. Orbit MVI - Compose - [github.com/orbit-mvi/orbit-mvi](https://github.com/orbit-mvi/orbit-mvi)
    Org: Orbit MVI. Library: org.orbit-mvi:orbit-compose, Version 12.0.1. Accessed 2026-12-08
```

```markdown
17. Anthropic - Subagents (2026-12). <https://code.claude.com/docs/en/sub-agents>
    Org: Anthropic. Accessed 2026-12-08
```

- When a new or edited rule cites an old source without `Org:`, add the `Org:` (see above);
  the diff check fails otherwise. When you re-check an old source (new URL, new date), add its `Org:` too.

## PR description

Write it in English. Keep every section; write `None.` in a section that has nothing to list.

```markdown
# update-standards: <skill> - <topic>

## Summary

<One or two sentences: what changed and why now.> Base: `<BASE>`. Branch: `update-standards/<skill>-<topic>`.

## Changes

### 1. <Added | Edited | Deleted>: <rule in a few words>

- File: `skills/<skill>/<file>.md`
- Rule: <the new rule text, or the old text for a deletion>
- Why: <what changed in the field>
- Sources: [n] [m] [k]
  > "<verbatim sentence from the source that supports the change>" [n]

## Deferred

- <change that passed the threshold but did not fit in Max changes, with its sources>

## Sources not reviewed

- [n] <title> (Accessed <date>)

## Checks

- `python3 scripts/verify-standards.py --diff-base <BASE>`: <exit code>
- Version bump: none by `update-standards`; the caller bumps it once (by hand, or the CI workflow).
```

A deletion quotes, verbatim, the sentence of the official source that says the rule is outdated.
