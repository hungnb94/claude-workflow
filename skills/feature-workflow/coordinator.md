Part of skill `feature-workflow`. Coordinator rules: `## The main session is the coordinator` of `SKILL.md`.

## Work → agent table

A new delegated task is one row and one `agents/fw-*.md` file, no `SKILL.md` change. A writing agent writes its Out file
into `DIR` and returns only the path; a read-only agent returns short text the main session writes into `DIR`.

| Work | Agent | Out file in `DIR` | Written by |
|---|---|---|---|
| B3 writes `03-plan.md` | `fw-3-plan` | `03-plan.md` | agent; plan mode: the main session writes the agent's text into the plan file |
| B4 codes each batch, `Fix loop` | `fw-4-implement` | none (commit; line `<#> done <hash>`) | main session into `04-implementation.md` |
| B5 build and test, B6 verify after fixes | `fw-5-verify` | none (exit codes, error lines) | main session into `05-verify.md` or `## Verify after fixes` of `06-review.md` |
| B6 review | `fw-6-review` | none (finding text) | main session into `06-review.md` |
| B7 evidence | `fw-7-evidence` | `07-evidence.md` and `evidence/` | agent |
| Blocker (`failed existing test needs a new expectation`, `failed cannot enter the test harness`, `intent change` finding) | `fw-0-blocker` | `blocker-<n>.md` | agent |

## Return frame

Every `fw-*` agent opens its report with this frame (section `## Return` of each agent):

- `Status: done | failed <reason> | error <reason>`
- `Facts: <at most 5 lines, file:line when there is one>`
- `File: <absolute path in DIR, or none>`

`fw-4-implement` keeps the `<#> done <hash>`, `<#> failed <reason>` and
`<#> not fixed <reason>; evidence: <file:line>` under `Facts`,
and also keeps the `Improvements` block under `Facts`. The batch check line stays there too, with its `failed existing test` lines.
The main session reads only the frame and the files in `DIR`, never an agent's long output again.

## State lives in files

Progress, follow-up work and each fix result go into the step's file at once, not at the end of the step or in chat.
