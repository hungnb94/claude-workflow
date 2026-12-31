---
name: feature-workflow
description: Takes a whole story or feature from agreed requirements to independently reviewed local commits. Use when the user types /feature-workflow or explicitly asks to run the feature or story workflow. Do not use for an ordinary feature request, a few-line change, or investigating a bug that already happened.
---

# Feature Workflow (7 steps)

Seven fixed steps: requirements, solution, plan, code, verify (build and test), review and fix, and UI evidence
(video or screenshots of the changed UI) when the user asks for it. Each step writes a file that the next one reads.

Opening line: "I am using the feature-workflow skill, 7 steps."

The output follows the user's language. Keep technical terms in English. Fixed labels stay in English.

## Setup

- `STORY` = `$ARGUMENTS`. If empty, ask what the user wants; do not guess.
- First args line `AGREED REQUIREMENTS: requirements-interview`: the user confirmed the requirements; take `STORY`
  and run B1 per [`agreed-requirements.md`](agreed-requirements.md) (`${CLAUDE_SKILL_DIR}/agreed-requirements.md`).
- First args line `CHOSEN SOLUTION: solution-brainstorm`: the user chose an option; follow
  [`chosen-solution.md`](chosen-solution.md) (`${CLAUDE_SKILL_DIR}/chosen-solution.md`).
- Auto pilot is on only when the user writes `auto pilot`, or a standalone `auto` token, in `$ARGUMENTS` or a B1
  answer; never infer it. B1 then writes an `auto pilot` line into `01-requirements.md`; drop the phrase from `STORY`.
- A bug that already happened, or a 1-2 line change: say so and ask whether to do it directly, without the workflow.
- A Jira key (even in a URL): use skill `jira-lookup`; its title and description become `STORY`.
- Before creating a branch or running B1, classify the deliverable by intent, not keywords, with
  [`deliverable-routing.md`](deliverable-routing.md) (`${CLAUDE_SKILL_DIR}/deliverable-routing.md`).
  Only type `code` continues.
- In plan mode: B1-B3 go in the plan file and end at `ExitPlanMode`, per [`plan-mode.md`](plan-mode.md)
  (`${CLAUDE_SKILL_DIR}/plan-mode.md`); it overrides the `DIR` writes below.
- `DIR`: per [`ticket-dir.md`](ticket-dir.md) (`${CLAUDE_SKILL_DIR}/ticket-dir.md`), using the `SLUG` below.
- `SLUG`: the Jira key if any; else, if `STORY` equals a folder name in `<ROOT><PROJECT>/` or
  `<repo root>/.workflows/`, that name; else kebab-case, at most 4 words. If `DIR` has no files, first follow
  `Moving an old ticket` of `ticket-dir.md`.
  If `DIR` has files, or branch `feature/<SLUG>` exists: ask whether to resume (per `Resume` of
  `resume.md`), use a new slug, or rerun from scratch (overwrites files; the user deletes or renames the old branch
  first). On a rerun, if the old `04-implementation.md` has `BASE` and the current branch still
  has commits in `BASE..HEAD`: list them and ask to keep or drop them before overwriting. Never overwrite silently.
- Uncommitted changes in `git status --porcelain`: list them and ask the user to commit or stash them first; never
  mix them into commits. On resume, step 2 of `resume.md` replaces this rule.

## The main session is the coordinator

The main session only asks the user, hands work to subagents, records state in `DIR`, and reports. Agent table and
return frame: [`coordinator.md`](coordinator.md) (`${CLAUDE_SKILL_DIR}/coordinator.md`).

- Allowed: ask the user (B1), spawn agents, write an Out file into `DIR` from the text an agent returns, report.
- Allowed short git commands that return only file names or hashes: `git status --porcelain`, `git log --oneline`,
  `git diff --name-only`. Also `date`, for `run-time.md`.
- Forbidden: the main session does not read source, does not read `git diff` content, does not edit code,
  does not run builds or tests, does not load standards skills. Agents do that.
- Exception for B1 only (while the `requirements-interview` skill runs, and step 2 of B1): the main session searches
  itself (Grep, Glob, Read on source, `platforms.md`, standards), with no reading limit, and writes each fact with
  file:line into `01-requirements.md` as soon as it finds it, because each result decides the next question; a
  subagent would lose detail and cost a round. B2-B7 keep the `Forbidden` line. The first write to
  `01-requirements.md` (in plan mode, its section of `PLAN_FILE`) creates the `## Applied standards` heading, before
  any fact, so that a cut run still resumes.
- Exception for the baseline only: the main session itself starts, ends and reads the one background run of
  [`baseline.md`](baseline.md) (`${CLAUDE_SKILL_DIR}/baseline.md`), because stopping an agent does not end the
  commands it started.

## Step transitions

A long conversation gets summarized; files in `DIR` do not.

- Each step has **In** (files to read first) and **Out** (files to write before moving on).
- The first line of an Out file is `Status: done`. Write it only once every section has content.
- Before step N, read the Out file of step N-1. If the file or its status line is missing, redo step N-1; do not guess
  its content. Exception: the B6 review starts together with B5.
- After each step, tell the user in one line the step and the file written.
- From the user's pick in B2 to `Final report`, keep the clock, estimate and late notice of
  [`run-time.md`](run-time.md) (`${CLAUDE_SKILL_DIR}/run-time.md`).
- Keep the main context small: from B2 (B1: see the exception above), give searches and multi-file reading to an
  `Explore` subagent that returns a summary with file:line; of long command output keep only the summary and errors.
- A mid-run answer contradicts `Deliverable`: follow `## Mid-run conflict` of `deliverable-routing.md`.
- Trim by the B1 `Story size`: `${CLAUDE_SKILL_DIR}/story-size.md`. Record dropped work as `skipped: <reason>`;
  `Resume` treats it as done.
- Retry on Opus: when a `failed` row, finding or item is handed back to `fw-4-implement` (in B4, B6,
  `Fix loop`, `Resume` or `Blocker decisions`), spawn that agent with `model: "opus"`; one that never `failed` uses
  the agent's model.

## Resume

To resume (`/feature-workflow <SLUG>`), read [`resume.md`](resume.md) (`${CLAUDE_SKILL_DIR}/resume.md`).
Its step 1 stops a run made by an older plugin (`01-requirements.md` has no `## Applied standards` heading).

## Fix loop

For red commands in a verify after the B6 fix round. A red command in `05-verify.md` goes to the B6 fix round first;
B7 has no fix loop. "Done", "green" and "fixed" hold only after a fresh run, not an old result or self-assessment. The step
file is `06-review.md`, section `## Verify after fixes`.

- Write the current `HEAD` into the step file as this round's fix base, then spawn a new
  `fw-4-implement` with the inputs of step 5 of B4, `STEP` = the step's red items (each with exit code and error
  lines), first line `KIND: verify` (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- In the step file, record the fix round, the agent's lines (`<#> done <hash>`, `<#> failed <reason>`, copying
  `<hash>` verbatim, including `<refactor-hash>+<hash>`), its `Improvements` block (under `## Improvements` in the fix
  round) and each of its `Follow-up work` lines verbatim (keep the `[outdated]` tag, under `## Follow-up work` in the
  fix round). Then rerun verify with a new `fw-5-verify`. No diff check between the two; the main
  session reads no diff. Commits of this loop only pass verify and are listed in the `not reviewed` line of
  `Final report`, unless the second B6 review covers them.
  On an `<#> failed` item from the fix agent, still rerun for a fresh result; the round counts.
- At most 2 fix rounds, counted in the step file. Still red after 2: stop and report the error with its output.
- Item `failed cannot enter the test harness` or `failed existing test needs a new expectation`: before the next
  round, handle it per `## Blocker decisions` of `blocker-decision.md`; handing the item back stays in that round.
  If the user picks no option, stop and tell the user.
- The fix `fw-4-implement` returns `error` with no `<#>` line: stop and report as in step 6 of B4
  (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- An agent returns `error` because the working tree is dirty: list the changes, suggest stashing or dropping them,
  do not commit them; rerun with a new agent only once the tree is clean. Other errors: rerun once with a new agent;
  if it still fails, stop and tell the user.
- No "should pass" or "looks correct" without output. Lint passing clean replaces neither build nor test.
  B4 and B6 finding fixes run only the `Batch check`, after the last item; under `KIND: verify`
  the code agent runs only the red test files. Neither these nor the `Compile check` replaces the verify rerun;
  `fw-6-review` reviews statically and runs no build or test command.

## Changing an existing test expectation

A proposed change to an assertion, expected value or behavior that an existing test checks: follow
[`test-expectation-change.md`](test-expectation-change.md) (`${CLAUDE_SKILL_DIR}/test-expectation-change.md`).

## Blocker decisions

A `failed existing test needs a new expectation` or `failed cannot enter the test harness` line, or an `intent change`
finding: before asking the user, read [`blocker-decision.md`](blocker-decision.md) (`${CLAUDE_SKILL_DIR}/blocker-decision.md`).

## B1. Requirements

**In:** `STORY`.

1. Call Skill `requirements-interview` (in the plugin: `workflow:requirements-interview`). The first args line is
   `CALLER: feature-workflow`, then a `DIR: <DIR>` line, then `STORY`. The skill interviews the user per its
   `questions.md`, searches the code under the exception in `## The main session is the coordinator`, and writes its
   part of the requirements into `01-requirements.md` (no `Status: done` yet). If the first args line was
   `AGREED REQUIREMENTS: requirements-interview`: do not call the skill; write the agreed requirements per
   `agreed-requirements.md`.
2. Then the main session, still under that exception, adds to `01-requirements.md`: a
   `Deliverable: <type>: <concrete output>` line (per `deliverable-routing.md`), a
   `Story size: <small|medium|large> - <reason>` line and a `Planned steps` line (per `story-size.md`), a
   `Build and test commands` section (every build, test and check command of the repo) with a
   `Compile check: <command>` line, and `auto pilot` if an answer turned it on (`## Setup`). The compile check is the
   repo's fastest command that compiles or type checks code and test sources without running tests, linting or packaging
   (like `cargo check --all-targets`, `tsc --noEmit`, `./gradlew :app:compileDebugUnitTestKotlin`), or
   `Compile check: none`. When it is also one of the repo's checks, list it as a normal command too, since B5 skips this
   line.
   Next to it goes a `Batch check:` line with at most two commands, each in backticks: the repo's command for chosen
   test files, with `<item tests>` where they go, and its fast lint; or `Batch check: none`. B5 skips this line too.
3. Show a summary, the skill's part (per its `## Summary`) plus the step 2 lines, and wait for the user's
   confirmation. The summary has the `Deliverable: <type>: <concrete output>` line, the
   `Story size: <small|medium|large> - <reason>` line and the `Planned steps` line (per `story-size.md`) so the user
   confirms them too. Update the file on a correction; if an answer opens a new decision, keep asking per the skill's
   `questions.md`. No B2 without confirmation.
4. Once the user has confirmed, start the baseline per `${CLAUDE_SKILL_DIR}/baseline.md` and go to B2 without waiting
   for it.

**Out:** `01-requirements.md` with: `Goal`; line `Deliverable: <type>: <concrete output>`; field
`Story size: <small|medium|large> - <reason>`; line `Planned steps`; AC table; field `UI`; field `UI evidence`; section
`Run environment`; `Out of scope`; `Decisions` (questions and answers, with any `In-place fix agreed` line);
`Impact and bug risk`; `Related files or areas` (with the usage list and `do not copy` samples, if any); section
`Build and test commands`; `Invariants` the user stated, if any; section `Applied standards`. The frame of the skill's
sections is in its `## Output`.

`UI` and `UI evidence` decide whether B7 captures UI evidence. While the AC table has an empty cell or `UI`
is missing, do not write `Status: done` or move to B2. Build and test are not AC: they belong to
`Build and test commands`, run once after coding.

## B2. Solution

**In:** `01-requirements.md`.

First args line `CHOSEN SOLUTION: solution-brainstorm`: do not call the skill; run B2 per `chosen-solution.md`.

Call Skill `solution-brainstorm` (in the plugin: `workflow:solution-brainstorm`). The first args line is
`CALLER: feature-workflow`, then `SIZE: <small|medium|large>` (only the level from the `Story size` line of
`01-requirements.md`, the part before ` - `, no reason), then a requirements summary and the absolute path to
`01-requirements.md`.
Trimming by `Story size`: `story-size.md`.

After writing `02-solution.md`: if `01-requirements.md` has `auto pilot`, go to B3 without stopping (step 1 of B3 picks
by rule). Otherwise stop, show the kept options (name, Total, main trade-off, `Recommendation`) and ask the user to
pick one. A reply that is not one of them: ask again. No reply: stop and report, without falling back to
step 1 of B3. On a pick, write `User's pick: <option>` into `02-solution.md`; no B3 without that line.

**Out:** `02-solution.md`: kept options with Total, per-criterion score table, detailed options and recommendation,
copied from the brainstorm output; plus `User's pick: <option>` when not on `auto pilot`.

## B3. Plan

**In:** `02-solution.md`, and `01-requirements.md` for acceptance criteria, `Applied standards` and `Story size`.

0. `02-solution.md` has `User's pick: <option>`: use it and skip step 1, even if it differs from `Recommendation`.
   No such line and no `auto pilot`: go back to B2; never pick for the user.
1. Among options scoring at least 4 on both criterion #4 (Extensibility) and #7 (Maintainability) and at least 3 on #6
   (Performance), pick the highest #4+#7; on a tie the higher Total wins; still tied, use the tie rule in
   `## Weights` of `<Base directory of this skill>/../solution-brainstorm/templates.md`.
   No option qualifies: stop and ask the user.
2. Write a 3-5 sentence assessment: why this option keeps the project maintainable and extensible long term, and
   where it may become debt. If the step 1 pick differs from the one in `Recommendation` of `02-solution.md`, add one
   sentence giving the reason for the deviation; the step 1 rule does not change.
3. If the chosen option has no detail section (layers/files, skeleton) in `02-solution.md`, write it before the step
   table.
4. Hand off to a new `fw-3-plan` (in the plugin: `workflow:fw-3-plan`), not `subagent_type: "fork"`, to write
   `03-plan.md` with steps 1-3 and the batches. Pass `REQUIREMENTS` (absolute path to `01-requirements.md`), `SOLUTION`
   (`02-solution.md`), `PLAN` (`03-plan.md`) and `STANDARDS` (paths in `Applied standards`, or `none`). On
   `Status: done`, write `Status: done` as the first line of `03-plan.md`; on `failed` or `error`, stop and tell the
   user; no B4.
   Plan mode: then call `ExitPlanMode` and await approval per `plan-mode.md` before B4.

**Out:** `03-plan.md`: chosen option and score; maintainability and extensibility assessment; design if you had to
write it; the `Batches` line; the `Estimated size` line; `Step table`; `Follow-up work`.

## B4. Code

**In:** `03-plan.md`, and `01-requirements.md` for acceptance criteria, constraints, `Applied standards` and the
`Build and test commands` section.

Follow [`b4-code.md`](b4-code.md) (`${CLAUDE_SKILL_DIR}/b4-code.md`) when entering this step.

**Out:** `04-implementation.md`: chosen option; branch; `BASE`; the `Batches` line; `Step table` with every row `done`;
`Follow-up work`; `## Item tests`; `## Improvements`; `## Batch checks`; commit list (`git log --oneline BASE..HEAD`).

## B5. Verify

**In:** `04-implementation.md`.

Follow [`b5-verify.md`](b5-verify.md) (`${CLAUDE_SKILL_DIR}/b5-verify.md`) when entering this step.

**Out:** `05-verify.md`: the run (`HEAD`, command, exit code, summary line, `Failed tests`, error lines, comment
check). Write `Status: done` once the run is recorded, green or red; a red command is fixed in B6.

## B6. Review and fix

**In:** `05-verify.md` with `Status: done` (from step 3 on), and `04-implementation.md` for `BASE`.

Follow [`b6-review.md`](b6-review.md) (`${CLAUDE_SKILL_DIR}/b6-review.md`) when entering this step.

**Out:** `06-review.md`: section `## Findings` in the frame from `b6-review.md`, one row per reviewer finding with
evidence (or `missing evidence`), `Fix type` and status: fixed (which commit), `failed` (reason) or `not fixed`
(reason); column `#` keeps the reviewer's `#` (also the number in `STEP`). Section `## Rejected findings` (the fix
agent's `not fixed` lines); a `Fix base: <hash>` line when there are fix commits; `## Red commands` when B5 had one;
`## Improvements`; `## Follow-up work`; `## Batch checks`; `## Verify after fixes` (runs and fix rounds). Write
`Status: done` when there is no fix commit (`HEAD` equals `Fix base`, or no `Fix base`) and the latest run of
`05-verify.md` has no red command, or when the latest run in `## Verify after fixes` has no red command. With a row in
`## Red commands`, the `Second review:` line of step 5 (`${CLAUDE_SKILL_DIR}/b6-review.md`) must be there too.

## B7. Evidence

**In:** `06-review.md` with `Status: done`.

Follow [`b7-evidence.md`](b7-evidence.md) (`${CLAUDE_SKILL_DIR}/b7-evidence.md`) when entering this step.

**Out:** `07-evidence.md`: the runs (`HEAD`, `RUN_DIR` if any, B7 status, files, the `Timing` line and boot time).
Write `Status: done` once the run is recorded.

## Do not

No push, PR, merge or rewriting of existing commits. Every code change is made by `fw-4-implement`, one agent each
time.

## Final report

After B7, even if B6 fixed nothing, report:

- Branch, `BASE`, commit list, and each `measured:` or `not measured:` line in the commit bodies.
- Each command and exit code of the latest verify (`## Verify after fixes` of `06-review.md` if present, else
  `05-verify.md`), and that run's comment check (exit code, hit count, hit lines).
- The `Baseline` line of `baseline.md` with its commands and seconds, and the tests `red before the story`, apart from
  the red commands.
- The B7 status of the latest B7 run (from `07-evidence.md`), with the absolute path of each video or screenshot.
- Time per step, waiting time and total against the target, per `## Report` of `run-time.md`.
- Fix commits (from `Fix base` to `HEAD`); the line
  `not reviewed: <Fix base>..HEAD` when `06-review.md` has a `Fix base` other than `HEAD` (fixes after the B6 review
  were only verified; the user reads them before pushing). With a `Second review: <hash>` line, the range starts at that
  hash; no line when it equals `HEAD`.
- Remaining Blocker or Major findings (rejected ones do not count).
- Skipped Minors: Minor `failed` and `not fixed` in `## Findings` of `06-review.md`, except `not fixed: rejected`.
- "Rejected findings": the lines of `## Rejected findings` of `06-review.md`, with the rejecting evidence, and
  "Findings with missing evidence": the `missing evidence` rows of `## Findings`, with status; both for
  the user to check.
- `Follow-up work`; `Improvements` (the `## Improvements` lines of `04-implementation.md` and `06-review.md`, one per
  improvement). Fix rounds that an older plugin version left in `05-verify.md` count as a source for both.
- The `intent change: <option> (user's pick)` lines, the `DIR` path, and `git push -u origin <branch>` for the user to
  push.
- A separate block copying verbatim every `Auto-decided by brainstorm` line in `Decisions` of `01-requirements.md`,
  with history, for the user to paste into the PR body.

If the B7 status is `unchecked: <reason>`, report "waiting for a UI check" with the reason, not done.
If `Follow-up work` in `04-implementation.md` or `06-review.md` (or old fix rounds in `05-verify.md`) has a line
starting with `[outdated]`: write `DIR/cleanup-issue.md` in the `## Task / Chore` frame of
`<Base directory of this skill>/../issue-writing/templates.md`, first line `# <Title>` (verb + object), body with the
file, pattern and replacement standard from those lines, then report its path and title. With no such line, write no
file and omit this. Do not create the issue yourself.
