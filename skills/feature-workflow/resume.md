Resume part of skill `feature-workflow`. B1 to B7, `Fix loop` and `Final report` are sections of `SKILL.md` in the same
folder.

## Resume

After a full context or a cut session, the user can open a new session and run `/feature-workflow <SLUG>`.
`DIR` has no files: per `Moving an old ticket` of [`ticket-dir.md`](ticket-dir.md). A run cut in plan mode before
approval also leaves no file, so it reruns from B1 (`## Interrupted in plan mode` of [`plan-mode.md`](plan-mode.md)).

Resume needs only the files in `DIR` and the short git commands of `## The main session is the coordinator` in
`SKILL.md`; it reads no diff or source (except B1: see the exception there); work that needs them goes to an agent
per the table in [`coordinator.md`](coordinator.md).

When the user chooses to resume (every `failed` item handed back follows the `Retry on Opus` rule of
`## Step transitions` in `SKILL.md`):

1. Check before reading any other file: `DIR` has step files but `01-requirements.md` is missing or has no
   `## Applied standards` heading line, or `DIR` has `03-implementation.md` but no `03-plan.md` (the old 6-step
   layout): stop, tell the user to rerun with a new slug or use an older plugin version, read no further. The message
   says an older plugin version made this run. Change and move no file. Otherwise read the Out files in order `01` to
   `07`. The step to resume is the first whose Out file is missing or lacks `Status: done`. Do not rely on memory or a
   conversation summary for finished steps. Resuming from B1 with `$ARGUMENTS` only the slug: ask the user for the story
   again. At every step, work with a `skipped: <reason>` line in an Out file is done, not rerun
   (`## Recording a skip` of `${CLAUDE_SKILL_DIR}/story-size.md`).
2. Uncommitted changes are usually the half-done work of an interrupted `fw-4-implement`. Ask the user to
   stash or drop it, do not commit it; a new agent redoes that step. Do this before switching branches.
3. With `04-implementation.md`: the branch recorded in that file (default `feature/<SLUG>`) must still exist and hold
   `BASE` (`git merge-base --is-ancestor <BASE> <branch>`); switch to it. Otherwise stop and ask the user.
3b. At B2 (`02-solution.md` exists with no `User's pick:` line): if `01-requirements.md` has an `auto pilot` line, go to
   B3 without asking; else show the options of `02-solution.md` again and ask the user to pick (B2 rules in
   `SKILL.md`), never picking for them.
3c. `DIR/baseline.md` says `Baseline: running`: its log has an `exit` line for every command: record the result; else
   follow `## Stop` of `${CLAUDE_SKILL_DIR}/baseline.md`, which records it as unfinished. Never start one here, except
   that finishing B1 starts it as usual. A batch without batch check lines in `04-implementation.md` was cut: do not
   rerun its check, B5 covers it, and list commits of no row under `## Batch checks`. A batch whose recorded check is red
   with no `C<n>` line under it, and a later row `todo`: its handover was cut, so do it first, per step 6 of B4
   (`${CLAUDE_SKILL_DIR}/b4-code.md`). A ticket of an older version has no `baseline.md` and no `Batch check` line: go
   on without either.
4. At B3 (no `03-plan.md`, or no `Status: done` yet): continue from what is missing. An incomplete plan (option,
   `Batches`, `Step table`): continue with steps 1-3 of B3, then step 4; complete but no `Status: done`: write it.
   At B4: read `Batches`, `Step table` and `Follow-up work` of `04-implementation.md` and
   `git log --oneline BASE..HEAD`. A commit on the branch but not in the table: write `done <commit>` into the matching
   row first. A `refactor` commit with no feature commit of the same row after it does not count as `done`: that row
   stays `todo`. A `failed` row: ask the user to redo or stop; a
   `failed cannot enter the test harness` or `failed existing test needs a new expectation` row: follow step 5 of
   `## Blocker decisions` of `blocker-decision.md`. Then the remaining `todo` rows go to a new
   `fw-4-implement` per step 5 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`), keep the recorded batches, one agent per
   batch. Every row `done`: run step 7 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   Restore `## Improvements` of `04-implementation.md` from `git log --oneline BASE..HEAD`: a `refactor` commit with no
   line yet gets `<#> <subject>`; a commit in `git log --oneline --grep='no improvement:' BASE..HEAD` with no line yet
   gets `<#> no improvement: see body <hash>`; read no body or diff.
5. At B5: Out files `01` to `04` all `done` and no `05-verify.md` yet: run B5; `06-review.md` already has `## Findings`:
   spawn only the `fw-5-verify`. With `05-verify.md` but no `Status: done`, the run was cut, or an older plugin version
   made it and stopped on a red command: read it and `git log --oneline BASE..HEAD`.
   - Its latest run has the current `HEAD`: read its red commands per `## Read a verify run` of
     `${CLAUDE_SKILL_DIR}/baseline.md`, then write `Status: done` and go to step 6; its red commands join the B6 fix round
     (step 3 of B6, `${CLAUDE_SKILL_DIR}/b6-review.md`).
   - Otherwise rerun B5 with a new `fw-5-verify`, only that agent when `## Findings` exists. Old fix rounds stay in the
     file as they are and do not count toward the `Fix loop` limit.
6. At B6: `05-verify.md` done and no `06-review.md` with `## Findings`: run B6 from step 1, the reviewer alone. A red
   command in the latest run of `05-verify.md` with no status in `## Red commands` goes to step 3 of B6. With
   `## Findings`: read it and `git log --oneline BASE..HEAD`. A fix commit not recorded in it:
   write `done <commit>` into the matching finding first (or row of `## Red commands`), so that you
   do not fix a finding twice. A `refactor` commit with no fix commit of the same finding after it does not count as
   `done`. Then spawn no agent to check findings. A `not fixed: rejected` finding never goes to `fw-4-implement`; one
   not yet in `## Rejected findings` (interrupted between the two writes in step 3 of B6): copy it over in the frame of
   step 3 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`). An `intent change` finding with no status: follow step 5 of
   `## Blocker decisions` of `blocker-decision.md`. A Blocker or Major `failed`: ask the user to redo or stop, except
   for reason `failed cannot enter the test harness`: do not ask that, follow step 5 of `## Blocker decisions` of
   `blocker-decision.md`; a `failed` Minor goes to "Skipped Minors" of `Final report`, do not ask. A finding marked
   `failed existing test needs a new expectation`, at any severity, Minor included: follow step 5 of
   `## Blocker decisions` of `blocker-decision.md`. Remaining findings with nothing recorded and not rejected (cut
   between steps 2 and 3 of B6, or while the agent was fixing): handle as in step 3 of B6: a Minor whose file is outside
   `git diff --name-only BASE..HEAD` gets `not fixed: outside the diff`, the rest go
   to a new `fw-4-implement` (`${CLAUDE_SKILL_DIR}/b6-review.md`).
   Restore `## Improvements` of `06-review.md` from `git log --oneline <start>..HEAD`, `<start>` being the hash of the
   `Fix base: <hash>` line of `06-review.md` (not `BASE`): a `refactor` commit with no line in that file gets
   `<#> <subject>`; a commit in
   `git log --oneline --grep='no improvement:' <start>..HEAD` with no line in that file gets
   `<#> no improvement: see body <hash>`; read no body or diff. A file without a `Fix base: <hash>` line (old run):
   restore no `## Improvements`, do not fall back to `BASE`, and report it in `Final report`.
   After the rules above, read `06-review.md` in this order, stopping at the first match (never spawn `fw-6-review`
   again, except where the last bullet says so):
   - A `Fix loop` round with items not yet `done` or `failed`: those items go to a new `fw-4-implement`, still that round,
     then verify again.
   - With `Fix base` and `HEAD` other than `Fix base` (there are fix commits, even with no `done` line), and no run yet
     in `## Verify after fixes`, or none with the current `HEAD`; or `## Red commands` has a row and there is no run
     yet: a new `fw-5-verify` as in step 4 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`).
   - Latest run in `## Verify after fixes` red: `Fix loop` with step file `06-review.md`; recorded rounds count toward
     the limit. A finished round not yet rerun: verify again.
   - Latest run green, `## Red commands` has a row and there is no `Second review:` line: step 5 of B6
     (`${CLAUDE_SKILL_DIR}/b6-review.md`).
7. At B7: read `05-verify.md`, `06-review.md` and `07-evidence.md` (if any). A commit on the branch that no file
   records: write it into the matching step's file first.
   - The latest B7 run has a B7 status (`no UI`, `no evidence requested`, `video: <file>`, `screenshots only: <reason>`
     or `unchecked: <reason>`) and its `HEAD` equals the current `HEAD`: go to `Final report`, do not rerun. Exception:
     status `no evidence requested` and the user now asks for video or screenshots: rerun B7 from step 2 (which writes
     `UI evidence` into `07-evidence.md`).

   No case above: run B7; step 1 of B7 verifies again when needed (`${CLAUDE_SKILL_DIR}/b7-evidence.md`). An old run
   whose `07-evidence.md` has the old frame (AC status table, no B7 status) reruns B7 under the new rules.
8. An interrupted B7 run (a folder in `DIR/evidence/` that no recorded `RUN_DIR` points to):
   skip that half-done folder, do not delete it, as only the new run's `RUN_DIR` counts; then rerun B7
   with a new `fw-7-evidence`.
