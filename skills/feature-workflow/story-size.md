# Story size

Read by `/feature-workflow` from B1 (picking the size) and at each step with a row in `## Reductions`. The size rules
and reductions live only here.

## Pick the size

B1 writes `Story size: <small|medium|large> - <reason>` into the summary and `01-requirements.md`; the user confirms it
with the summary.

Right below, B1 writes `Planned steps: B1-B7; reductions: <names of the work in ## Reductions whose Story size column
matches the picked size, or none>; B7: <capture UI evidence | no evidence requested | no UI>` so the user sees up front
what gets trimmed (`UI: none` gives `no UI`; else `UI evidence: none` gives `no evidence requested`). `every size`
reductions depend on the run, so they are not listed. A `code` story never has a `Planned steps` line without B4, B5
or B6 (`## Never skipped`).

| Story size | When |
|---|---|
| `small` | Touches at most 3 files, changes no public API or data (schema, stored format, migration), low risk: a mistake is easy to see and revert |
| `medium` | Neither `small` nor `large` |
| `large` | Touches many modules, changes public API or data, or high risk (security, money, data loss) |

Judge by the expected number of files, public API or data changes, and risk; if one criterion falls in a
higher level, take the higher. Default when unclear: `medium` (full behavior).

A review Blocker (B6) raises the story to `medium` for the rest of the run: write
`Story size: medium - raised by Blocker <file:line>` into that step's Out file and stop using `small`-only reductions.
A Blocker raises to `medium`; it never lowers `large`.

## Reductions

Column `Story size` is the size that may use the reduction. Add one as a row, without changing rules in `SKILL.md`.

| Step or work | Story size | Reduction | Reason after `skipped:` |
|---|---|---|---|
| B2 solution | `small` | Run profile `small` of `### Profiles` in `solution-brainstorm` (lens `conventions` only, no web, survey only the requirements file), passed through the `SIZE:` line in args. B2 at every size already runs mode `inline` (0 subagents) of `### Execution` thanks to the `CALLER:` line, so this only drops lenses and web. B2 still runs | `—` |
| B3 steps 1-2 (option pick) | `small` | With only one option, skip steps 1-2 and use it | `skipped: small, only one option` |
| B5 build and test commands | every size | Run a command subset only when `Build and test commands` has an explicit path → command mapping and every file of `git diff --name-only BASE..HEAD` matches it; no mapping or unsure: run all | `skipped: <command> matches no changed file` |

## Never skipped

B2 is never dropped, at any size. B4, B5 and B6 are never skipped when code changes, at any size: reductions
only narrow their scope (commits reviewed, commands run), never drop a whole step.
B4 runs no test, build or lint at any size: tests written in B4 first run in B5, so B5 is the first check of the code,
not a reduction to drop. The `Compile check` and `Measure command` exceptions are in
`b4-code.md`.
Unsure whether a reduction applies: do not apply it.

## Recording a skip

Each dropped work gets a `skipped: <reason>` line with its name in that step's Out file (e.g. `03-plan.md` for
B3, `06-review.md` for B6). `Resume` treats it as done: the `skipped:` line stands for the result and nothing is
rerun.

## Subagent count

Maximum subagents for a `small` story, assuming no UI and `fw-6-review` run exactly once (B6). B6 has no
finding-check step: every finding goes straight into the fix list. No step checks a diff separately: `fw-6-review`
checks deleted or loosened tests and files outside the requirements in the same review. A B6 fix adds one
`fw-4-implement` and one `fw-5-verify`. `fw-0-blocker` is spawned only for blocked lines, so it is not counted.
PRs use this number; wall time is in `run-time.md`.

| | B1 | B2 | B3 | B4 | B5 | B6 | Total |
|---|---|---|---|---|---|---|---|
| Before | 0 | 1 generator | 1 `fw-3-plan` + 1 plan reviewer | 1 `fw-4-implement` | 1 `fw-5-verify` | 1 `fw-6-review` | 6 |
| After | 0 | 0 (mode `inline`, written inline) | 1 `fw-3-plan` | 1 `fw-4-implement` | 1 `fw-5-verify` | 1 `fw-6-review` (+ 1 `fw-4-implement`, 1 `fw-5-verify` if fixing) | 4-6 |

Without a B6 fix: 1 `fw-3-plan`, 1 `fw-4-implement`, 1 `fw-5-verify`, 1 `fw-6-review` (at most 4). With a B6 fix: one
more `fw-4-implement` and `fw-5-verify` (at most 6). A red B5 command adds one `fw-6-review` of its fixes; `Fix loop`
rounds and fixes of that review add more. B5 and the B6 review run at the same time.
