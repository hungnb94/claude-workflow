# Templates

Read at Steps 4-6.
These are the only counts, criteria, and weights; change them here, not in `SKILL.md`.

## Counts

- Options: 18
- Kept: 9
- Detailed: 5
- Min per level: 2
- Industry web calls: 3
- Auto-decide margin: 3
- Close call: 1

### Profiles

| Profile | Choose when | Lenses | Web | Survey (Step 1) |
|---|---|---|---|---|
| default | no `SIZE:` line, or `SIZE:` is not `small` | 2 | only the `industry` lens, at most **Industry web calls** | as in Step 1 |
| small | `SIZE: small` | 1 (`conventions`) | none | only the requirements file when a caller is set |

Each picked lens fills an equal share of **Options**.

### Execution

| Mode | Choose when |
|---|---|
| inline | every profile (Step 4 writes the cards in the main session) |

**Auto-decide margin** is read by `## Blocker decisions` of `feature-workflow/blocker-decision.md`:
it decides without the user only when the top option beats the second option by at least this many points of Total.

Sort kept options by investment and label them A, B, C and so on.
A is the cheapest Low option and the last one is the most durable High option.
Keep at least **Min per level** options at each of Low, Mid and High.
If a level has fewer fitting options than **Min per level**,
fill it with the closest ones and say why in each one's Reason cell.
Always keep at least one option that follows the platform standards, even when the existing code does not.

Rank the kept options by Total, highest first; on a tie, use the tie rule in `## Weights`.
The first **Detailed** of them are the top options, marked `⭐ top 1`, `⭐ top 2` and so on in rank order.
The recommended option is always a top option: if the rank leaves it out, it takes the last top place and its marker.
Top options get the full block in part 4; every other kept option gets the short block.
The marker never changes label order in parts 3 and 4.

## Criteria

Score each option 1-5 per criterion. 5 is always the best end.

1. Fit with written rules and standards
2. Testability
3. Effort and complexity (5 = least)
4. Extensibility without over-engineering
5. Risk and migration cost (5 = lowest)
6. Performance and operations
7. Maintainability (SRP, cohesion, coupling):
   5 = every touched class and function keeps one reason to change and uses the narrowest owner

## Weights

| # | Criterion | Weight |
|---|---|---|
| 4 | Extensibility without over-engineering | 2 |
| 6 | Performance and operations | 2 |
| 7 | Maintainability | 2 |
| others | | 1 |

- Total = sum of score x weight, out of 50 (5 x 10).
  A durable design costs less than fixing a weak base later, so #4 and #7 count double.
  Users feel a slow hot path every day, so #6 counts double too; Effort and Risk still count.
- Tie: the higher #6 goes first, then the higher #4 + #7, then the higher investment, then the earlier label.
- Speed floor: an option scoring #6 below 3 stays in the list with its scores, but it is never the recommended option
  and stays out of the `Top 2:` line. Fewer than two options left for that line: write `Top 2: none`, so nothing is
  decided without the user. No kept option reaches 3: recommend none and ask the user which one to accept.
- Cap: an option that copies a pattern the standards name as an anti-pattern or outdated scores #1 ≤ 2 and #7 ≤ 2,
  even when the existing code uses that pattern.

## Option card

Step 4 writes each option in this shape and Step 5 scores it.
Each field is one line; How it works is at most 3 sentences.
Equal lengths stop a long card winning on length.

```markdown
#### <n>. <Name> (<main pattern>)

- Investment: Low / Mid / High
- How it works: <at most 3 sentences, tied to files or conventions in this codebase; say whether it reuses or copies existing code, and why if it copies>
- Breaks written rule: <the written project rule (CLAUDE.md, AGENTS.md, docs/adr) it goes against, or none>
- Knowledge: <the source the idea comes from: a path or a URL>
```

## Judge rubric

What 5 and 1 mean; score in between by closeness to each end.

- **Fit**: 5 = follows every written project rule (CLAUDE.md, AGENTS.md, docs/adr)
  and the platform standards in the brief; 1 = breaks a written project rule without a stated reason.
  A pattern found only in the existing code is not a convention: leaving it for the standards does not lower Fit.
  Following the convention means using the existing abstraction, not copying it.
- **Testability**: 5 = the new behavior is testable with the current test setup; 1 = needs a large new harness first.
- **Effort**: 5 = a few files in one module; 1 = many modules or a data migration.
- **Extensibility**: 5 = the next similar change adds code without editing this one,
  and nothing is built for needs that do not exist yet; 1 = every similar change edits it again,
  or it adds layers nothing uses.
- **Risk**: 5 = easy to revert, no change to data or a public API; 1 = a one-way change to data or a public API.
- **Performance and operations**: 5 = no new cost on a hot path and nothing new to run;
  3 = a small new cost off a hot path; 1 = a measurable cost on a hot path, or new infrastructure to operate.
  `## Hot path` of `performance-policy.md` (next to this file) says what a hot path is.
- **Maintainability**: 5 = every touched class and function keeps one reason to change and uses the narrowest owner;
  1 = adds a responsibility to a class that already mixes them.
  An option that follows a pattern by copying an existing class or function (2 or more near-identical copies)
  scores at most 2, unless the card says why duplication is better here
  (for example, the rule of three is not met, or the copies are expected to diverge).

## Options list

Working notes for Steps 4 and 5.
Never print this list or the option cards: the reader chooses among the kept options, and dropped rows are noise.

Always one row per option, as many rows as **Options** in Counts.
One or two lines per row.
Rows follow the lens order.

| # | Option (main pattern) | Lens | Investment | Verdict | Reason |
|---|---|---|---|---|---|
| 1 | Name (pattern) | conventions | Low / Mid / High | Kept / Dropped / Merged into #n | Why, tied to this project |

As many rows as **Kept** in Counts are `Kept`, following the investment rule in Counts.
Use `Merged into #n` only when a row shares the main pattern of an earlier row #n.

## Output

Write in the user's language. Keep technical terms in English. Use these parts in this order.

### 1. Context

Two or three lines: the task, the detected platform and the paths of its standards, the architecture you found,
and any project convention that shaped the options.
Then one line naming the lenses you used.
Then one bullet per SRP hit and per owner scope dependency from Step 1, if any.

### 2. Assumptions

Only if the user said to just go, or a caller is set. One bullet each.

### 3. Kept options

Kept options only, one row each in label order.
Put each top option's marker from Counts after its label, like `C ⭐ top 1`.
One sentence per How it works cell and one phrase per When to choose cell.
Total is the option's Total from the score table below.

| Label | Option (main pattern) | Investment | How it works | When to choose | Total |
|---|---|---|---|---|---|
| <label> | Name (pattern) | Low / Mid / High | One sentence | One phrase | <Total>/50 |

Right below that table, put the scores by criterion inside `<details>` with the summary `Scores by criterion`,
and leave a blank line after the summary so the table renders.
One column per kept option in label order; keep its column count equal to **Kept**.
One row per criterion, in the order of the Criteria list, then a bold Total row.
Each score is the Step 5 score of that option.
Total is the weighted sum of the option's scores by `## Weights`, out of 50.

| Criterion | A (Low) | B | C | D | E | F | G | H | I (High) |
|---|---|---|---|---|---|---|---|---|---|
| Fit with written rules and standards | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 |
| (one row for each remaining criterion) | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 | 1-5 |
| **Total (/50)** | **sum** | **sum** | **sum** | **sum** | **sum** | **sum** | **sum** | **sum** | **sum** |

### 4. Kept options in detail

One block per kept option, in label order.
Every heading ends with the option's Total in parentheses, so nobody scrolls back to the scores.
A top option (Counts) uses the full block, with its marker after the label;
every other kept option uses the short block.
The reader does not see the options list, so when an option's Reason cell holds `SRP debt`, `Wider scope reason`,
or why it fills a level, repeat it in the option's Cons.

Full block, for a top option:

```markdown
#### Option <label> <⭐ top n> - <name> (<main pattern>, <Low / Mid / High>) (<Total>/50)

**Trade-off:** <only if it goes against a written project rule (CLAUDE.md, AGENTS.md, docs/adr): which rule it breaks>

- How it works: 3-5 sentences.
- Layers/files: a short tree.
- Skeleton: at most about 20 lines in the project language. No comments (`comment-policy.md`); mark `// pseudo` if you are unsure of an API.
- Pros:
- Cons:
- When to choose:
- Legacy technique & tests (only when Step 1 found an untested legacy target or the SRP check fired): technique and rung from the `legacy-refactoring` skill; new-code tests written first (TDD) covering happy/edge/error; call-site characterization test, or the untested debt; why a cheaper rung is not enough (`Why the cheaper rung is not enough`) if it climbs.
- Effort: S | M | L
```

Short block, for every other kept option:

```markdown
#### Option <label> - <name> (<main pattern>, <Low / Mid / High>) (<Total>/50)

**Trade-off:** <only if it goes against a written project rule (CLAUDE.md, AGENTS.md, docs/adr): which rule it breaks>

- How it works: 1-2 sentences.
- Pros: one line.
- Cons: one line.
- When to choose: one phrase.
- Legacy technique (only when the full block would have a Legacy technique & tests line): technique and rung, plus `Why the cheaper rung is not enough` if it climbs.
- Effort: S | M | L
```

### 5. Recommendation

```markdown
**Recommendation:** Option <X> (<Total>/50), because <reason tied to this project>.

<only if X does not have the highest Total: why it still wins over the higher-scoring option>

<only if the top two Totals are a **Close call** (differ by at most that many points): which options, and the one question that would separate them>

<only if a caller is set (`SKILL.md` Step 0): one line `Top 2: <X> <Total>/50, <Y> <Total>/50`, like `Top 2: D 41/50, B 37/50`>

<only if the SRP check fired: Follow-up refactors, one line per responsibility left in the target (file:line, technique); they can become tickets with `/issue-writing`>

<only if no caller is set: end with section 6 below, which asks for the option and the next step in one message>
```

Leave out section 6 when a caller is set (`SKILL.md` Step 0).

### 6. Handoff

Only when run alone (no caller set, `SKILL.md` Step 0). Leave it out when a caller is set.

Write this block in the user's language. Keep `Q1`, `T1`, `(a)`,
`Low`/`Mid`/`High`, `yes`, the symbols, and skill names.

The output ends with this block, so the user picks the option and the next step in one answer:

```markdown
`yes`: take option <X> and <action of the ⭐ step>

Or pick an option and a step (answer `<label> <step>`, like `C 2`):

- `1`: implement the chosen option in this session
- `2`: run `feature-workflow` with the chosen option
- `3`: agree the requirements with `requirements-interview`
- `4`: change the scope, then brainstorm again

Or answer freely.
```

- Hide step `3` when the task has the marker `AGREED REQUIREMENTS: requirements-interview` (`SKILL.md` Step 0).
  The other steps keep their numbers.
- Exactly one of `1`, `2`, `3` has ⭐ right after the number, with a one-sentence reason on the same line.
  The first matching rule wins, in this order:
  - `3` when the requirements are not agreed and open decisions remain
    (the output has Assumptions or a **Close call**).
  - `1` when the recommended option has `Effort: S`.
  - `2` when it has `Effort: M` or `L`.
- Answer syntax: `<label> <step>` (a label from the kept options plus a step), `yes`, or a free answer.
  `yes` means the recommended option plus the step with ⭐.
- The `yes` line names the recommended option's label and says what the ⭐ step does:
  - `1`: implement it now in this session.
  - `2`: run `feature-workflow` with it, up to reviewed local commits.
  - `3`: agree the requirements with `requirements-interview` first, no code yet.
- No option recommended: leave out the `yes` line and the ⭐.
