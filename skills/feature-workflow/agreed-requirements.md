# Agreed requirements

Read from `## Setup` of `SKILL.md` when the first args line is `AGREED REQUIREMENTS: requirements-interview`.
Only source for this entry path; B1-B7 are in `SKILL.md`.

## Detection

A standalone `requirements-interview` hands its confirmed requirements to `solution-brainstorm`, which passes them on
under that line, so they usually arrive through `chosen-solution.md`. Args that start with that line directly work too.
After it come the confirmed requirements, per the skill's `## Output`, so B1 does not interview again.

No AC table, an empty cell in it, or no `UI` field: drop the marker line, use the rest as `STORY` and run B1 normally.

## Setup

`STORY` = the goal of the requirements. The rest of `## Setup` still runs on that `STORY`: deliverable classification
per `deliverable-routing.md`, `SLUG`, `DIR`, branch and uncommitted-change checks, plan mode.

## B1

1. Skip step 1 of B1: do not call `requirements-interview`. Write the requirements verbatim, without the marker line,
   into `01-requirements.md` (no `Status: done` yet); in plan mode, into the `## 01-requirements.md` section of
   `PLAN_FILE` per `plan-mode.md`. The file always has a `## Applied standards` heading, even when the value is `none`.
2. Do step 2 of B1 as usual.
3. Do step 3 of B1, but the summary holds only the step 2 lines and the path to `01-requirements.md` (or the section
   name in `PLAN_FILE`), since the user just confirmed the skill's part. Update the file on a correction; if an answer
   opens a new decision, keep asking per `questions.md` of skill `requirements-interview`.

The other B1 rules of `SKILL.md` still apply.
