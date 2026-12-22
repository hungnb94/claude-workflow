# Comment policy

Single source of comment rules for code a workflow writes or edits.
Read by `/solution-brainstorm` (skeletons and the implement step right after), `/feature-workflow` (B4),
agent `fw-4-implement` and agent `fw-6-review`.
Change rules here; do not copy them into a skill or agent.

## Default

No comment. First rename, extract a function or simplify so the code explains itself. Comment only what the code
still cannot express.

## Replace a WHY comment

Before keeping a WHY comment, try in order; the first that can hold the point replaces it:

1. Naming: rename or extract a function, constant or variable so the name states the constraint.
2. Write a test that fails when the constraint breaks, named after the constraint.
3. Put the reason in the change's commit message.

Keep it only when none can hold it, and it falls under "Kept".

## Kept (WHY only)

- Hidden API or device limits that names and tests cannot express.
- Workaround: with an issue link and the removal condition.
- License header.
- Public API docs when the target project's convention requires them.
- `TODO` with an issue (`TODO(#123)`, issue key or URL).
- The `// pseudo` marker in `/solution-brainstorm` skeletons when unsure of an API.

## Do not write

- Comments repeating the code (`// increment i`, `// return result`, `// constructor`).
- Labels, banners, sections (`// ===== Helpers =====`, `// region`).
- Changelogs in code (`// fixed ...`, `// bugfix ...`, `// added for ...`): git has the history.
- Author names, dates.
- Commented-out code.
- TODO without an issue.
- Doc comments only restating the function name and parameters on internal code.

## Examples

```kotlin
// Bad: repeats the code
// Check if user is adult
if (user.age >= 18) { ... }

// Good: the name explains itself
if (user.isAdult) { ... }

// Good: a WHY the code cannot express
// Firmware v2 drops packets under 20 ms apart (issue #312)
delay(MIN_PACKET_GAP)
```

## Scope

Covers code you write or edit, including existing comments in every function or block the diff changes: reread
them; delete or fix comments no longer true after the change. Do not delete existing comments outside those
functions or blocks. Not for markdown reports in `.workflows/`.

## Review severity

| Severity | When |
|---|---|
| Major | Commented-out code, or redundant comments repeated systematically (3 or more places in the diff) |
| Major | A false (stale) comment in changed code |
| Minor | Occasional redundant comments |

A WHY comment allowed by "Kept" is not a finding.

## Machine check

`comment-check.sh` (next to this file) lists every comment line added in `BASE..HEAD`:
run `sh <absolute path to comment-check.sh> <BASE>` in the target repo. Each hit is one line
`<file>:<line>: <comment>` with a hint; exit 0 with no hits, 1 with hits, 2 on wrong usage.
It skips lines it surely recognizes as kept (license, `TODO` with an issue, `pseudo`, tool directives, shebang);
other hits are still judged by this file. It does not see stale comments: check those by reading, per "Scope".
