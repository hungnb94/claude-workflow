# Plan mode

Read from `## Setup` of `SKILL.md` in plan mode. Only source of the plan mode rules; B1-B7 are in `SKILL.md`.

## Detection

Plan mode is on when the harness says so: only one plan file may be written, no write commands, end with
`ExitPlanMode`. `PLAN_FILE` = the absolute path of the plan file the harness gives. Without that notice the
skill runs normally.

## Scope

Plan mode runs only B1-B3; B4-B7 change code, so they wait for the user to approve `ExitPlanMode`. Only the `code`
deliverable of `deliverable-routing.md` follows this file; other types follow their own route.

## Setup in plan mode

- The read-only parts of `## Setup` still run: `git status --porcelain`, checking `DIR` and branch `feature/<SLUG>`.
- Create no branch, write nothing into `DIR`, spawn no agent that writes files. Still ask "resume, new slug or rerun";
  on resume, tell the user to leave plan mode and run again, since resuming may need writes.

## Plan file instead of DIR

Each Out file of B1-B3 is a section of `PLAN_FILE`: `## 01-requirements.md`, `## 02-solution.md`, `## 03-plan.md`,
with the real file's content, including `Status: done`. `## Step transitions` is unchanged: wherever it
reads or writes `DIR/<file>`, use the section of that name. After each step, name the section instead of the file.

- B1: call `requirements-interview` as in step 1 of B1, adding a `PLAN_FILE: <PLAN_FILE>` line right after `DIR:`.
  The skill writes into `## 01-requirements.md`; the main session adds the step 2 lines to it. B1 questions
  and confirmation are unchanged. Agreed requirements (`agreed-requirements.md`): do not call the skill; the main
  session writes them verbatim into that section.
- B2: the main session writes the brainstorm output into section `## 02-solution.md`. The user still picks as in B2;
  `auto pilot` keeps its rule. Chosen option (`chosen-solution.md`): do not call brainstorm; the main session writes
  the received parts and the `User's pick` line into section `## 02-solution.md`.
- B3: steps 0-3 as usual. Step 4 as in B3 of `SKILL.md`, with `REQUIREMENTS`, `SOLUTION`, `PLAN` = `PLAN_FILE` plus
  the section heading, and `fw-3-plan` also gets `RETURN: text`: it returns the full plan, which the main session
  writes into section `## 03-plan.md`.

## Approval gate

Once `## 03-plan.md` has `Status: done`, call `ExitPlanMode`, even with `auto pilot`: writing code always
needs the user's approval.

- The user rejects with feedback: fix the section in `PLAN_FILE` by that step's rules (a requirements change restarts
  from B1, an option change from B2), then call `ExitPlanMode` again.
- The user does not approve: stop. `DIR` has no files and no branch exists.

## After approval

Plan mode is off. Write the three sections to `DIR/01-requirements.md`, `DIR/02-solution.md`, `DIR/03-plan.md`,
content verbatim without the section headings. From here `DIR` is the source of truth; do not reread
`PLAN_FILE`. Also write `DIR/baseline.md` with `Baseline: skipped: plan mode` (`${CLAUDE_SKILL_DIR}/baseline.md`).
Then go to B4 as usual.

## Interrupted in plan mode

A run interrupted before approval leaves no file in `DIR`, so `/feature-workflow <SLUG>` restarts from B1.
The old session's plan file is not a source.
