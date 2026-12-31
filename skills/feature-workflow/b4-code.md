Read by `/feature-workflow` when entering B4.

## B4. Code

1. Read `03-plan.md`. Without `Status: done`, go back to B3, not to code. B4 picks no option and builds no
   `Step table`.
2. If the plan contradicts the real code, stop and tell the user; do not edit `Step table` yourself.
3. `DESIGN` = `03-plan.md` with heading `## Design`.
4. A baseline still running: end it per `## Stop` of `${CLAUDE_SKILL_DIR}/baseline.md` before anything else in this
   step. On the default branch or a detached HEAD, `git switch -c feature/<SLUG>`. Start the background device boot now
   if [`b4-device-boot.md`](b4-device-boot.md) (same folder, `${CLAUDE_SKILL_DIR}/b4-device-boot.md`) allows it.
   Before the first commit, write `04-implementation.md` (no status line yet): option, branch,
   `BASE` = `git rev-parse HEAD`, and copy `Batches`, `Step table` and `Follow-up work` from `03-plan.md` as is.
   Redoing B4 keeps an existing `BASE`, so the review still sees the earlier commits.
5. For each batch that still has a `todo` row, spawn a new `fw-4-implement` (in the plugin: `workflow:fw-4-implement`).
   One agent per batch. The next batch starts only after the previous one returns; never run two
   agents at once, and do not use `subagent_type: "fork"`: the code agent has a fresh context and knows only what you
   pass. Pass:
   - `STEP`: the batch's `todo` rows, each with its `#`, goal and expected files; first line
     `KIND: step table`.
   - `REQUIREMENTS`: absolute path to `01-requirements.md`.
   - `DESIGN`: absolute path to `03-plan.md` with heading `## Design`.
   - `STANDARDS`: the paths in `Applied standards`, or `none`.
   - `COMMENT_POLICY`: `<Base directory of this skill>/../solution-brainstorm/comment-policy.md`.
   - `PERFORMANCE_POLICY`: `<Base directory of this skill>/../solution-brainstorm/performance-policy.md`.
   - `COMMIT_STYLE`: `<Base directory of this skill>/../atomic-commit/SKILL.md`.
   - `LEGACY_RULES`: `<Base directory of this skill>/../legacy-refactoring/SKILL.md`.
   - `STORY_BASE`: `BASE` in `04-implementation.md`.
   - `RUN_COMMANDS`: `${CLAUDE_SKILL_DIR}/run-commands.sh`.
   - `BASELINE_RED`: the lines under `## Red before the story` of `DIR/baseline.md` that are not `fix asked`; no such
     file or line: `none`.

   For each row in order the agent writes the test first if the repo has tests, then the code, runs no test,
   build or lint per row, and commits the row itself (only `git add -- <file>`, no `--no-verify`). A commit may hold
   red tests until the `Batch check` after the last row, B5 or the `Fix loop` fixes them.
   Three exceptions: the `Compile check` of `01-requirements.md`, before the commit of each row that changes code, so a
   broken import or type is fixed here and not in a fix round; its `Measure command`, before and after an
   optimization that makes code harder to read (`PERFORMANCE_POLICY`); and the `Batch check`, once after the last row.
6. When the agent returns, write each `Step table` row at once from its line: `<#> done <hash>` becomes
   `done <commit>`, `<#> failed <reason>` becomes `failed <reason>`, `<#> todo` stays `todo`. Copy `<hash>` into
   `<commit>` as is, including `<refactor-hash>+<hash>` (a row with its own `refactor` commit), and `<reason>`,
   including `(kept refactor <refactor-hash>)`. Also copy:
   - each `Follow-up work` line verbatim (keep the `[outdated]` tag) into the same section of `04-implementation.md`,
     without doing out-of-scope work now;
   - the item test lines (`<#> | <test file>` or `<#> | no item test: <reason>`) into section `## Item tests` of
     `04-implementation.md`;
   - the `Improvements` block (`<#> <kind>: <description>` or `<#> no improvement: <reason>`) into section
     `## Improvements` of `04-implementation.md`.

   Copy the agent's batch check lines into section `## Batch checks` of `04-implementation.md`, under the batch number.
   - Red, and a later batch has a `todo` row: before that batch, spawn one new `fw-4-implement` with the inputs of step
     5 and `STEP` = first line `KIND: verify`, then each red command as `C1`, `C2` with exit code and error lines. It
     counts as a `failed` item for `Retry on Opus`. Record its lines there too. Whatever it returns, go on to the next
     batch; there is no second handover.
   - Red on the last batch, or `batch check timed out`: go on; B5 covers it.
   - `failed existing test needs a new expectation: <test>`: follow `## Blocker decisions` of `blocker-decision.md`
     first; the item handed back is a `KIND: verify` item.

   A `failed` row, or an `error` from the agent: stop, run no further batch, tell the user the error and what was
   tried. But for a `failed existing test needs a new expectation: <test>` or
   `failed cannot enter the test harness: <file or area>` line, follow `## Blocker decisions` of
   `blocker-decision.md` before asking the user.
   If the user picks a minimal in-place fix for that area, write the line `In-place fix agreed: <file or area>` into
   `Decisions` of `01-requirements.md`, then hand back as in step 3 of `## Blocker decisions` of
   `blocker-decision.md`; if not picked, stop.
7. Every row `done`: write `Status: done`. B4 checks no diff and spawns no checking agent: deleted, skipped or loosened
   tests and files outside the requirements are for the review of `BASE..HEAD`; `fw-6-review` catches them in B6.
   B4 does not run
   B5 or B7: B5 runs once after B4. The main session edits no code. Only the tests of the
   `Batch check` have run by now; the full build and tests first run in B5.
