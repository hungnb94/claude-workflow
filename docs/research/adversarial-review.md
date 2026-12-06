# Adversarial review in `/feature-workflow` B4

Research for issue #94. Measured on 2026-12-06, Opus for every agent.

## Question

B4 runs one blind reviewer, `fw-4-review`, and sends every finding to the implementer.
Does an adversarial step catch more real bugs, or stop false findings before they cost a fix,
within these limits per diff: at most 2× the median tokens, at most 2 extra subagents,
and at most 5 extra minutes?

## Test set

- **6 real reviews**: round 1 of 6 past `/feature-workflow` runs, one in this repo and five in other
  repos (called repo A-E here; no code or names from them appear in this report).
  They hold 38 original `fw-4-review` findings. Diffs span 7-87 files and 73-6,496 changed lines.
  The first label was "fixed by a commit". An independent judge re-checked the 8 findings the verifier
  rejected. Final labels: 21 real, 11 not real, 1 disputed, 5 unsure.
- **6 seeded diffs** from this repo: a merged feature commit plus one commit that plants one known bug
  (3 in Python or shell code, 3 in skill or agent rules).
  The answer key was written before any pattern ran. The repo's own tests caught none of the bugs.

## Patterns

| Pattern | What it adds |
|---|---|
| P0 baseline | Today's `fw-4-review` alone |
| P1 verifier | P0 plus one read-only agent that tries to disprove each finding and returns `confirm`, `unclear`, or `reject` with evidence |
| P2 attacker | P1 plus one read-only agent that hunts for bugs P0 missed, only on high-risk diffs (5 real reviews) |

Not measured: several reviewers plus a judge (ruled out on paper, see below).

## Results

| Metric | P0 | P1 | P2 |
|---|---|---|---|
| Seeded bugs found (6) | 6/6 | 6/6 (0 rejected) | 6/6 (attacker not run: recall already at the ceiling) |
| Real findings wrongly rejected (real reviews, 21) | 0 | 0 | 0 |
| Not-real findings that reach the implementer (real reviews, 11) | 11 | 3 | 3 + 2 new not-real |
| New real bugs found (5 high-risk real reviews) | - | 0 | +3 (1 Major, 2 Minor; 2 disputed) |
| Median tokens per diff (seeded) | 45.2k | 87.3k (1.95×) | ≥ 157k (≥ 3.5×; P1 87.3k + attacker median 70.0k; re-check not run) |
| Median time per diff (P1, P2: extra over P0) | 59.8 s (seeded, 36.0-66.8 s) | +36 s (max +75 s) | +36 s + 130 s attacker (max 187 s); re-check not run |
| Extra subagents per round | 0 | 1 | 2-3 |

- P1 on the real reviews: verifier median 50.0k tokens, about 57 s.
- P1 per seeded diff: 1.66×-2.31×. Two of six went over 2× (2.08×, 2.31×); their diffs were small,
  so P0 was cheap.
- P1 against the targets: recall ≥ baseline (21/21 real, 6/6 seeded); not-real findings to the implementer
  fell from 11 to 3 (27%, target ≤ 50%); median tokens 1.95× (target ≤ 2×, close to the limit);
  1 extra subagent (target ≤ 2); well under 5 extra minutes.

## What we learned

- All 8 findings the verifier rejected were Minor. No Blocker or Major was rejected.
  The not-real findings were mostly design opinions, rules read with the wrong scope,
  or problems that existed before the diff.
- The 2 false findings that still got through (repo C) needed a project rule in AGENTS.md,
  which wins over the standards, and a choice the user made in B1.
  So the verifier must read the project rules (CLAUDE.md, AGENTS.md, docs/adr) and the decisions
  section of the requirements.
- One verifier wrote a summary line that disagreed with its table (`reject=2`, table had 1).
  The main session must count verdicts from the table, not the summary.
- The verifier also warned against a bad fix. Its findings had no suggested fixes (as in the shipped agent),
  yet it worked out on its own that fixing one Minor finding would have hidden the main bug.

## Why the others were rejected

- **P2 attacker by default**: found 3 more real bugs, but costs at least 3.5× the baseline tokens and 2-3 extra
  subagents, over the 2× and 2-subagent limits.
- **Several reviewers plus a judge**: at least 2 extra reviewers and a judge per round; over both limits
  before it finds anything.
- **Confidence score per finding**: a number with no evidence behind it cannot be checked,
  so a wrong rejection would hide a real bug with nothing for the user to review.
- **Verifier that reproduces the bug** (runs builds or tests): breaks the B4 rule that review is static;
  B5 owns build and test.

## Recommendation

Apply P1, a verifier with an evidence gate, in B4. It runs only when the reviewer has at least one finding.
Do not apply P2 by default.

## Draft design

- New agent `agents/fw-4-review-check.md`: Opus, tools `Read, Grep, Glob, Bash`, no Edit or Write.
  - Input: requirements path, `BASE`, the comment policy (`COMMENT_POLICY`), standards, and the reviewer's
    findings table (`#`, severity, file:line, problem; no suggested fix). It never sees the plan or the solution.
  - It reads the requirements (with the decisions), the comment policy, the project rules, and the standards.
    For each finding it looks for evidence to reject first, then evidence to confirm.
  - Evidence must be checkable: file:line, a call path `a() file:line → b() file:line`,
    or `input → output`. Without it the verdict is `unclear`. Severity never changes the verdict.
  - Output: one count line, then `| # | Verdict | Evidence |`, keeping the reviewer's numbers.
- `skills/feature-workflow/SKILL.md` B4: after the reviewer writes `04-review-<n>.md`, spawn one fresh checker
  when there is at least one finding. The main session writes each verdict to the review file,
  downgrades a verdict without checkable evidence to `unclear`, and sends only `confirm` and `unclear`
  findings to `fw-3-implement`. Rejected findings go to a rejected-findings section of the review file
  and of the final report, with their evidence, so the user can check them.
- Resume: a review file with findings but no verdicts runs a fresh checker on those findings only.
- B6 step 5 (review of fixes) keeps the single reviewer.

## Limits

- Small sample (12 diffs), one run per configuration; run-to-run variance is not measured.
- Seeded bugs sit in a separate commit named "(tidy)", so they are easier to see than real bugs;
  P0 already found 6/6.
- The judge is a model. On the 8 rejections it saw the verifier's reasoning and may have been anchored.
  Findings the verifier confirmed were not re-checked.
- The baseline was not re-run on the real reviews, so the cost ratio comes from the seeded diffs.
- The shipped agent (`agents/fw-4-review-check.md`) differs from the measured prompt in three points: two drawn
  from the results (it reads the project rules and the decisions section of the requirements, and it adds two
  reasons to reject: the project rules allow it; the issue existed before the diff), and it reads `COMMENT_POLICY`
  like `fw-4-review`. These three points were not measured again. The measured median was 1.95×, close to the 2×
  limit, and the extra files the shipped agent reads may push the cost over 2×.

## Next steps

- Opt-in attacker for high-risk diffs, for users who accept at least 3.5× the cost.
- Re-run the bench several times to measure variance, with bugs that are harder to see.
- Watch P1 cost on small diffs, where it went over 2×.
