Part of skill `feature-workflow`; steps, `Fix loop` and `Final report` are in `SKILL.md`, same folder.

## Blocker decisions

For the code agent's `failed existing test needs a new expectation` and `failed cannot enter the test harness` lines,
and `fw-6-review`'s `intent change` findings (`SUBJECT` `intent`), in B4, B6, `Fix loop` and `Resume` (`resume.md`).
Run before any question to the user about that blocker. Other `failed` lines follow that step's rules.
Every hand-back to `fw-4-implement` here follows the `Retry on Opus` rule of `## Step transitions` in `SKILL.md`.

1. The history trace is done by `fw-0-blocker` in step 2: for a test, per step 1 of
   `## Changing an existing test expectation` of `test-expectation-change.md`; for an area, `git log -L` and/or
   `git log -S` on it. The agent keeps hash + subject of at most 3 commits, or "no related commit found".
2. Spawn a new `fw-0-blocker` (in the plugin: `workflow:fw-0-blocker`), passing `BLOCKER` (the agent's `failed` line),
   `REQUIREMENTS` (absolute path to `01-requirements.md`), `OUT` is `DIR/blocker-<step>-<#>.md` (`<step>` is `b3`,
   `b4-<round>`, `b6-<finding>` (review blocker) or `fix-<round>` (`Fix loop`); `<#>` is the number of the row, finding
   or item) and `SUBJECT` (`test`, `area` or `intent`, with `file:line` or test name). The agent runs the history, calls
   Skill `solution-brainstorm` with `CALLER: feature-workflow`, writes `OUT`, leaves `02-solution.md` alone, and returns
   a recommendation plus `auto-decide: met` or `auto-decide: not met (<condition>)`. It returns `failed` (Skill error):
   stop and tell the user.
   An `intent change` finding: `BLOCKER` is the finding (with `file:line`), `SUBJECT` is `intent`; run steps 1-2 for a
   shortlist, skip step 3 (no auto-decide), always ask the user in step 4. A picked option goes back to `fw-4-implement`
   as a `clear fix` finding of the same fix round (same fix base, then that flow's verify), recorded as
   `intent change: <option> (user's pick)`, listed in `Final report`, not written into `01-requirements.md`.
3. Auto-decide when the agent returns `auto-decide: met`, which means all three:
   (a) the top option by Total in the `Top 2:` line of `Recommendation` of that file beats the second option by at least
   **Auto-decide margin** Total points (the number is in `## Counts` of
   `<Base directory of this skill>/../solution-brainstorm/templates.md`);
   (b) the option keeps the intent history shows: the case the guard blocks is still caught, not just deleting or
   loosening the guard;
   (c) it changes no AC, `Out of scope` or invariant of `01-requirements.md`.
   Then write
   `Auto-decided by brainstorm: <blocker> → <option> (<Total>, margin <n>); history: <hash> <subject>`
   into `Decisions` of `01-requirements.md` (`<n>` is the Total gap between the top and second option), do not ask the
   user, and hand back to a new `fw-4-implement` with `DESIGN` = the blocker file and the heading of that option:
   at B4 `STEP` holds only that row; once it is `done`, hand the batch's remaining `todo` rows as in step 5 of B4 with
   the original `DESIGN` (`${CLAUDE_SKILL_DIR}/b4-code.md`); at B6 (review blocker or red command) hand that item
   back; in `Fix loop` (the verify after B6 fixes) hand that item back, still that fix round.
4. Otherwise: ask the user one question with the shortlist of the `⭐ top` options of the blocker file (their number is
   **Detailed** in `## Counts`; Total and one line each), the recommendation, the history of step 1, and the unmet
   condition. Ask no question that only accepts or rejects one change. The user picks a changed expectation: follow
   step 5 of `## Changing an existing test expectation` of `test-expectation-change.md`; an in-place fix: follow step 6
   of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`); another option: hand back as in step 3 with `DESIGN` = the blocker file and
   that option's heading; none: stop and tell the user.
5. Resuming: with no blocker file, start at step 1. A blocker file exists but `Decisions` has no decision for that
   blocker: do not rerun brainstorm, check the step 3 condition on that file and do step 3 or 4. With an
   `Auto-decided by brainstorm` line for that blocker and the row, finding or item still `failed`, hand it to a new
   `fw-4-implement` as in step 3, do not ask again.
