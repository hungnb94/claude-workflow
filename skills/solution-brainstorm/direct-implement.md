# Direct implementation

Single source of the "implement directly in this session" rule. Read by `solution-brainstorm` (choice `1` of
section 7) and `requirements-interview` (choice `3` of `## Handoff`). Change it here; do not copy it into a skill.

The code's source is the chosen option (brainstorm) or the confirmed requirements with `Applied standards` (interview).

## Before code

1. In plan mode: write the plan to the plan file, then call `ExitPlanMode` before editing files.
2. On the main branch (`main`, `master` or the repo default): create branch `feature/<slug>` before coding.
   `<slug>` comes from the task name, lowercase, joined by `-`. If that branch exists, ask the user; do not guess.

## Code

- Follow the source above, the standards read, and `comment-policy.md` (next to this file).
- Write tests before code. For untested old code, write characterization tests for the touched part first.

## Commit, build, and test

1. Commit with the `atomic-commit` skill (the user approves the commit plan).
2. After committing, run the repo's build and tests.
3. Build or tests red: fix and rerun. Once green, commit the fix with `atomic-commit` as a new commit, no amend.
4. Still red after 2 fixes: stop and report the error with the failing command's output.
