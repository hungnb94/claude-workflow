Read by `/feature-workflow` when entering B6.

## B6. Review and fix

1. Runs in the same message as step 1 of B5 (`${CLAUDE_SKILL_DIR}/b5-verify.md`), before the result of that run is known.
   Spawn agent `fw-6-review` (in the plugin: `workflow:fw-6-review`). Pass only `REQUIREMENTS` (absolute path to
   `01-requirements.md`), `BASE`, `STORY_BASE` (same value as `BASE` here), `COMMENT_POLICY` (absolute path), `COMMENT_CHECK`
   (`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`), `PERFORMANCE_POLICY`
   (`<Base directory of this skill>/../solution-brainstorm/performance-policy.md`) and `STANDARDS` (the paths in
   `Applied standards`, or `none`). Pass no `02-solution.md` or `04-implementation.md`, and do not use
   `subagent_type: "fork"`: the reviewer judges the code without the writer's intent.
2. Record every reviewer finding in `## Findings` of `06-review.md`, in the frame under **Out**,
   as soon as the reviewer returns, before any fix, with the reviewer's `#`, `Evidence` and `Fix type` kept. There is
   no finding check: spawn no agent to refute one. No finding: still write the heading, with `none`, since
   `Resume` reads it as "reviewed". An `Evidence` cell without file:line, or without a failing
   input, scenario or call path: write `missing evidence` (keep what the reviewer wrote); the finding still goes to the
   fix list. An empty `Fix type` cell means `clear fix`. A Blocker raises `Story size` per `story-size.md`.
3. Start once both agents of step 1 have returned and `05-verify.md` has `Status: done`.
   An `intent change` finding does not go into `STEP`: handle it per `## Blocker decisions` of
   `blocker-decision.md` with `SUBJECT` `intent`, always ask the user, never auto-decide. A picked option hands the
   finding to `fw-4-implement` like a `clear fix` finding of the same fix round (same `Fix base`, same agent if not yet
   spawned), status `intent change: <option> (user's pick)`; with no pick, write `not fixed: no option picked`, which
   counts as a remaining Blocker or Major in `Final report`.
   Spawn exactly one new `fw-4-implement` for every Blocker, Major and every Minor whose file is in
   `git diff --name-only BASE..HEAD` (files the story touched), only when that list
   is not empty (empty: spawn nothing). A red command in the latest run of `05-verify.md` counts as an entry of that
   list and goes to the same agent. Pass inputs as in step 5 of B4, with
   `STEP` = the list of those findings (each with the reviewer's `#`, file:line, problem, evidence, suggested fix),
   first line `KIND: findings` (`${CLAUDE_SKILL_DIR}/b4-code.md`); do not renumber. With red commands, `STEP` has a block
   before it: first line `KIND: verify`, then each red command as `V1`, `V2`, ... with exit code and error lines. Write
   those numbers into section `## Red commands` of `06-review.md` with the status the agent returns; a `failed` one is
   no stop, step 4 runs it again, except the two `failed` reasons of `## Blocker decisions` of `blocker-decision.md`:
   follow that file first.
   A Minor whose file is not in that list gets `not fixed: outside the diff` in the `Status` column of `## Findings`.
   Before spawning, write the current `HEAD` into `06-review.md` as a line `Fix base: <hash>`; keep the line if it exists.
   The agent fixes each finding with a new commit, with a test when the finding adds behavior, and runs the
   `Batch check` once after the last one. Copy its lines into `## Batch checks` of `06-review.md`; red or timed out:
   go on to step 4, no Opus handover.
   When it returns, write at once into `06-review.md` (column `Status` of `## Findings`) each finding from the line the
   agent returned: `<#> done <hash>` becomes `done <commit>`, `<#> failed <reason>` becomes `failed <reason>`,
   copied as is, as in step 6 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   `<#> not fixed <reason>; evidence: <file:line>` (the agent found the finding wrong): write `not fixed: rejected` into
   `Status`, copy the finding into section `## Rejected findings` in the frame
   `| # | Severity | file:line | Problem | Evidence against |` (the agent's reason and evidence), and go on
   without asking the user; a rejected finding does not count as a remaining Blocker or Major.
   Copy the agent's `Improvements` block into section `## Improvements` of `06-review.md`, and each of its
   `Follow-up work` lines verbatim (keep the `[outdated]` tag) into section `## Follow-up work` of `06-review.md`.
   A Blocker or Major
   `failed`: stop and ask the user to redo or stop, except for reason `failed cannot enter the test harness` or
   `failed existing test needs a new expectation`: do not ask that, follow `## Blocker decisions` of
   `blocker-decision.md`.
   A `failed` Minor is only recorded, not a stop. A
   `failed existing test needs a new expectation: <test>` line: follow `## Blocker decisions` of `blocker-decision.md`,
   at every severity, Minor included. An agent `error` with no line for the findings: stop and report as in step 6 of B4
   (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   This step does not run B5 or B7, and adds no row to `Step table` of the finished `04-implementation.md`.
4. With fix commits (`HEAD` differs from `Fix base`, even if the step 3 agent returned no `done` line, for example a
   `refactor` commit then `failed`), or a red command in step 3: spawn a new `fw-5-verify` at once
   with the inputs of step 1 of B5 (`${CLAUDE_SKILL_DIR}/b5-verify.md`), with no diff check first, and record the run
   in section `## Verify after fixes` of `06-review.md` as in step 2 of B5. A red command: fix per `Fix loop` with step
   file `06-review.md`, first line `KIND: verify`; later fixes and reruns also go into `## Verify after fixes`.
   Without a red command in step 3: do not spawn `fw-6-review` again: fix commits only pass verify, with no second
   review. `Final report` lists the range no reviewer saw on the `not reviewed` line.
5. Second review, once, only when `## Red commands` has a row and the latest verify has no red command: what turned a
   red command green needs an independent look. Spawn a new `fw-6-review` with the inputs of step 1, except `BASE` =
   `Fix base` (`HEAD` equals `Fix base`: spawn nothing, write `Second review: no fix commit`). When it returns, write
   `Second review: <hash of the HEAD it read>` and its findings, numbered on from the last `#`, into `06-review.md` in
   one go. Handle only the new findings by steps 2-3, then verify by step 4 if that made commits. There is no third
   review.

**Out:** frame of `06-review.md`:

   ```markdown
   Fix base: <hash of HEAD before spawning fw-4-implement>

   ## Findings

   | # | Severity | file:line | Problem | Evidence | Fix type | Status |
   |---|---|---|---|---|---|---|
   | <reviewer's #> | <Blocker, Major or Minor> | <file:line> | <problem> | <input → output, call path, or missing evidence> | <clear fix or intent change> | done <commit> |

   ## Red commands

   | # | Command | Status |
   |---|---|---|
   | <V1> | <red command of `05-verify.md`> | done <commit> |

   ## Verify after fixes

   <the `fw-5-verify` runs and `Fix loop` fixes>
   ```

Status: empty (not fixed yet), `done <commit>`, `failed <reason>`, `not fixed: <reason>`
(including `not fixed: rejected`, `not fixed: outside the diff`), `intent change: <option> (user's pick)`.
