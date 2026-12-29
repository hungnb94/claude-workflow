# Direct implementation

Single source of the "implement directly in this session" rule. Read by `solution-brainstorm` (choice `1` of
section 7) and `requirements-interview` (choice `3` of `## Handoff`). Change it here; do not copy it into a skill.

The code's source is the chosen option (brainstorm) or the confirmed requirements with `Applied standards` (interview).

## Before code

1. In plan mode: write the plan to the plan file, then call `ExitPlanMode` before editing files.
2. On the main branch (`main`, `master` or the repo default) or a detached HEAD: create branch `feature/<slug>` before
   coding.
   `<slug>` comes from the task name, lowercase, joined by `-`. If that branch exists, ask the user; do not guess.
3. Record the baseline in a temp folder outside the repo: the output of `git status --porcelain --untracked-files=all`
   and a copy of each file it lists. Those changes are the user's.

## Code

- Follow the source above, the standards read, and `comment-policy.md` (next to this file).
- Choose between speed and readability by `performance-policy.md` (next to this file), and measure as it says.
- Write tests before code. For untested old code, write characterization tests for the touched part first.

## Commit

Commit each logical change, with its test, before you start the next one. Follow the message, staging and safety rules
of the `atomic-commit` skill. Never ask the user to approve a commit or a commit plan. Unclear boundaries: merge the
groups and report why.

- File clean at the baseline: `git commit --only -- <files>`, after `git add -- <file>` for a new file. What the user
  had staged stays staged and out of the commit.
- File dirty at the baseline: commit only your difference from the copy. Build the patch with
  `git diff --no-index -- <copy> <file>`, put the file's repo path in its headers, run
  `git apply --cached --recount <patch>`, then `git commit`; refresh the copy after that commit.
- The patch does not apply, the file was untracked at the baseline, or the user had anything staged: do not commit a
  file that was dirty at the baseline; leave it uncommitted and report it.

Stop and tell the user only when committing is unsafe: a merge or rebase in progress, a possible secret already staged,
or a hook failure you cannot fix.

## Build and test

1. After the last commit, run the repo's build and tests.
2. Build or tests red: fix and rerun. Once green, commit the fix by `## Commit` as a new commit, no amend.
3. Still red after 2 fixes: stop and report the error with the failing command's output.

## Report

List the commits made, each `measured:` or `not measured:` line, the groups merged and why, the files left
uncommitted (the user's and yours), and say that nothing was pushed.
