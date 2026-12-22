# Chosen solution

Read from `## Setup` of `SKILL.md` when the first args line is `CHOSEN SOLUTION: solution-brainstorm`.
Only source for this entry path; B1-B7 are in `SKILL.md`.

## Detection

A standalone `solution-brainstorm` sends that line when the user picks `<label> 2` in `Handoff`. After it come
parts 4-6 of the brainstorm output (kept options, details, `Recommendation`), a `User's pick: <label>` line, then the
agreed requirements if any (starting with the line `AGREED REQUIREMENTS: requirements-interview`; keep that line).
B2 does not brainstorm again.

## Setup

- With agreed requirements: take `STORY` and `01-requirements.md` per `agreed-requirements.md`, as if the first args
  line were `AGREED REQUIREMENTS`.
- Without: `STORY` is the task the user gave the brainstorm; if it cannot be identified, ask, do not guess.
- The rest of `## Setup` still runs, including `deliverable-routing.md`, `SLUG`, `DIR`, branch and uncommitted-change
  checks and plan mode.

## B1

- With agreed requirements: B1 only confirms, per `agreed-requirements.md`.
- Without: B1 runs the full interview as usual.
- If the user corrects the requirements at confirmation: ask exactly one question, "keep option `<label>` (`1`) or
  compare again in B2 (`2`)". Without corrections, do not ask.

## B2

- Keep the option (or not asked): do not call `solution-brainstorm`. Write the received parts 4-6 and the
  `User's pick: <label>` line into `02-solution.md` (plan mode: the `## 02-solution.md` section of `PLAN_FILE`), then
  go to B3, which uses that option through its step 0.
- Compare again: B2 runs as usual (calls `solution-brainstorm` in caller mode); drop the received parts and the old
  `User's pick` line.
