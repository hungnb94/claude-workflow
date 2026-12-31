---
name: mikado-method
description: Runs the Mikado Method to fit a feature part or refactor into tangled code - try it, record what broke, undo, work from the leaves up to the goal. Use when the user says Mikado or "mikado graph", or when a real attempt broke the build or tests outside the expected area. Do not use for small edits, cleanup, or new code that touches no old code (see legacy-refactoring for single techniques).
argument-hint: <goal, or the slug of a run to resume>
---

# Mikado Method

Get a change into tangled code without ever leaving it broken. A failed attempt is an experiment: keep what it
taught you in a graph, throw its code away, and do the prerequisites first.

The output follows the user's language. Keep technical terms in English. Fixed labels in `mikado.md` stay in English.

## When to read the other files

- `${CLAUDE_SKILL_DIR}/templates.md`: before asking for approval. It holds the attempt limit and every template.
- `${CLAUDE_SKILL_DIR}/references.md`: only when the user asks where a rule comes from.

## When not to use

- The change is small enough to hold in your head: make it directly.
- Only cleanup is left (formatting, renames, types): commit it on its own.
- The new code does not touch old code, or no command can check the result.
- You are an agent of `/feature-workflow`: its coding agent runs no tests between items, so the loop has no signal.
  Use the `Mikado Method` entry of `legacy-refactoring/techniques.md` there.

## Set the goal

1. `$ARGUMENTS` is empty and the conversation names no goal: ask for one. Do not guess.
   It names an existing run: go to `## Resume a run`.
2. Narrow a feature to the part that old code blocks. The goal is that part working, not the whole feature.
   List the rest under `## Later`.
3. Find the build and test command in the repo. None found: ask how to check the result.
4. Show the goal approval from `templates.md` and wait. This is the only approval: after it, attempts, undos, and local
   commits run without asking.

## Start

1. `git status --porcelain --untracked-files=all` must be empty. Otherwise stop, leave every file alone, and list them.
   Exception: you proposed this skill right after your own failed attempt, and every listed change is from that attempt.
   Then write the state file first, record that attempt on the goal as in **Broken** below, and undo it.
   Any change that is not yours, or that you are unsure about: stop and ask.
2. Create the branch named in the approval. If it already exists, ask.
3. Run the check. Red: stop and report it. An experiment tells you nothing when the code was already broken.
4. Run `git status` again. A check that leaves files behind would hide what an attempt changed: stop and report them.
5. Create `mikado.md` from the template, unless step 1 already did. Path: `<ROOT><PROJECT>/mikado-<slug>/mikado.md`,
   with `ROOT` and `PROJECT` from `${CLAUDE_SKILL_DIR}/../feature-workflow/ticket-dir.md`.
   It sits outside the repo, so no undo can remove it.

## Loop

Work on one node at a time, in this session. Try the goal itself first; after that, always pick a leaf: an open node
with no open prerequisite. The goal becomes a leaf once all its prerequisites are done.

1. Write the node into `Current attempt`. Add each file path there **before** you edit, create, move, or delete it.
   An interrupted session can then tell which changes to undo.
2. Make the direct change for that node only.
   - The goal: write the feature's test first, then the feature.
   - A prerequisite: change structure, not behavior. If no test covers the code, first write a characterization test
     and see it pass on the old code (`## Touched legacy code` of the `legacy-refactoring` skill).
3. Run the check once and follow one row:

| Result | Do |
|---|---|
| **Green** | Commit, mark the node `[x]` with its hash, set the counter to 0, clear `Current attempt`. |
| **Broken** | Do not fix the new errors. Add one child node per cause, each with a real error line. Add 1 to the counter. Then undo the attempt. |
| **Needs another node** | Stop editing. Record the dependency, add 1 to the counter, undo, and pick again. Do not do the other node's work here. |

- Record causes, not every error: twelve call sites failing for one reason are one node.
- The cause is a mistake in your own edit, not a prerequisite: note it on the node and undo. The retry is a new attempt.
- The change grows past the node while you edit: treat it as **Broken** and split the node.
- Never delete, skip, or loosen a test to get green.
- Cleanup and ideas found on the way go under `## Later`, never into the graph.

Commit with the message and staging rules of the `atomic-commit` skill, without its plan approval: `refactor` for a
prerequisite, `feat` for a feature goal (`refactor` when the goal is a pure refactor). One node, one commit.
A pre-commit hook that rejects the commit counts as **Broken**.

## Undo an attempt

Undo the whole attempt, including the parts that looked right. They come back faster once the prerequisites are done.

1. Write the graph to `mikado.md` first; after the undo it is the only record.
2. Compare `git status --porcelain --untracked-files=all` with the files in `Current attempt`.
   A file not on that list is not yours to undo: stop and ask.
3. For each file that exists in `HEAD`: `git restore --staged --worktree -- <file>`.
4. For each file the attempt created: `git rm --cached --quiet --ignore-unmatch -- <file>`, then `rm -- <file>`.
5. `git status --porcelain --untracked-files=all` must be empty. Then clear `Current attempt`.

Never run `git checkout -- .`, `git reset --hard`, `git stash`, or `git clean` here: they reach files the attempt did
not touch, or hide the failed code where it can come back.

## Resume a run

1. Read `mikado.md`. No file for that slug: list the runs you found and ask.
2. Uncommitted changes come first, before any branch switch. All of them in `Current attempt`: undo the attempt.
   Any other file: stop and ask.
3. Switch to `Branch`. If it is missing or does not contain `Base`, stop and ask.
4. Compare the graph with `git log --oneline <Base>..HEAD`. A finished commit whose node is still open: mark it `[x]`,
   set the counter to 0, and clear `Current attempt`.
5. Run the check. Green: continue the loop. Red: stop and report it.

The approval in `mikado.md` still holds, so do not ask for it again. A changed goal needs a new approval.

## Stop

- The goal is done and its check is green.
- The counter reaches the limit in `templates.md`.
- A file outside the attempt changed, or an undo did not end with a clean tree.
- The only way on would change the approved goal or existing behavior.

Undo a running attempt before you stop, unless an unknown file is the reason. Keep every finished commit.
Never push, amend, or open a pull request unless the user asks.

## Report

Fill in the report from `templates.md`: goal reached or why it stopped, commits, open leaves, and `Later`.
Say which check ran last and its result.
