# Interview questions

Read by `requirements-interview` before the first question. Counts, choice rules and question frame live only here;
do not copy them into `SKILL.md`.

Write the question cards, the column headers, the answer syntax line, and the `Handoff` block in
the user's language. Keep `Q1`, `T1`, `(a)`,
`Low`/`Mid`/`High`, `yes`, the symbols, and skill names.

## Counts

- 6 choices per question.
- 2 choices only when the question truly has just 2; it must say why.
- At most 5 questions per round.

## Required branches

Every story, however small-looking, goes through all 8 branches:

1. Main flow: what the user does and sees when all goes right.
2. Edge cases: empty, huge or very many values, first use, repeated actions.
3. Errors and empty states: no network, server error, no data, action cancelled midway.
4. Permissions or other users: who may see or do what, several people or devices at once.
5. Existing data and compatibility: what becomes of current data, config or versions.
6. Performance: how much data, how often it runs, and how fast it must feel.
7. Out of scope: what this story deliberately leaves out.
8. Measuring success: what shows the story is done and right.

For `Performance`, first look at what the story touches:

- It touches a list, startup, a chart, a network call, or a large amount of data: settle how much data there is and
  how fast it must feel, then write at least one AC that can be measured or checked ("opens in under 500 ms with 5,000
  rows on <device>", "scrolls 5,000 rows with no visible stutter"). Take the amount of data from the code when it is
  there.
- It touches none of them: close it with `not applicable: <reason>` and ask nothing.

Each branch closes in exactly one way:

- Code lookup answers it: record the finding with file:line in the `Looked up` block.
- The user must decide: ask one question per `## Question card`.
- The story does not touch it: record `not applicable: <reason>`.

## Choice rules

- Choices differ in direction, not just degree. Six points on one axis (leaner, sturdier) often miss
  the best choice.
- Always at least 1 choice following the standards read (platform standards and repo conventions). That row names the
  standard or convention it follows (standard name or file:line).
- Always at least 1 out-of-frame choice: reframe the problem, split the story, do nothing, or a direction unlike the
  way the question is posed. It answers a different question, not one more variant of the same answer.
- The two "at least 1" rules apply to 6-choice questions. With only 2 choices, one of them follows the standards, and
  the question says why there is no out-of-frame direction.
- No two choices differing only in detail. Two rows differing only in one detail the user sees (a printed line, a
  label, a column name) are one direction: merge them and find another; no two rows with the same content in column
  What the user sees.
- Each row stands alone: no cell describes by referring to another row ("Like (x)", "same as (x)").
- Choices are about requirements (what users see, how far to go), not code: that is `solution-brainstorm`'s
  job. Do not ask a question whose choices differ only in code.
- Choices of every question appear only as the 5-column table
  `Choice | Level | What the user sees | Impact on code and bug risk | When to choose`, including 2-choice questions
  and questions rewritten after `<question>?`; never as bullets or prose.
- Rows go by Level from Low to High, including the out-of-frame row. Level is the choice's scope and effort: Low, Mid
  or High.
- Exactly 1 row has ⭐, the choice in the `➡️ Suggestion` line.

## Question card

Each question is answerable without hunting for more. The answerer may be new to the project, knowing little code,
so write plainly.

Each round opens with one `Looked up` block before the first question: what you answered from code this round, to be
overruled if wrong. Nothing looked up: drop the block.

```markdown
🔎 **Looked up** (say so if one is wrong, like `T2 wrong: ...`)

- T1: <finding, in plain words> (<file:line>)
```

After the `Looked up` block (if any) comes Q1 directly, with no summary table of questions.

```markdown
❓ **Q1** - **<title>**

- Decision to settle: <one sentence>
- Why it matters: what the user sees break on a wrong choice
- Context: <1-2 sentences for a newcomer: what this story or feature is, who uses it, why change>; <1-2 plain
  sentences on what the user sees today>; which part of the system, how it runs now (cite file:line or screen).

| Choice | Level | What the user sees | Impact on code and bug risk | When to choose |
|---|---|---|---|---|
| (a) ... | <Low/Mid/High> | ... | ... | ... |
| (b) ... | <Low/Mid/High> | ... | ... | ... |
| (c) ⭐ ... | <Low/Mid/High> | ... | ... | ... |
| (d) ... | <Low/Mid/High> | ... | ... | ... |
| (e) ... | <Low/Mid/High> | ... | ... | ... |
| (f) ... | <Low/Mid/High> | ... | ... | ... |

➡️ Suggestion: <choice>, because <reason>.
```

Put ⭐ on the recommended row, any row; (c) is only an example. Rows per Level vary by
question, not necessarily even.

Plain words: explain each project term (class, module, flag, screen name) on first use or replace it with what the user
sees. Each cell says one thing, briefly. Column `What the user sees` must give a concrete example (screen, value
or scenario).

With only 2 choices the table has 2 rows (a), (b), and `Decision to settle` says why only 2.

Before sending a round, check each question against `## Choice rules` and the card frame above, then also: if a card
has an unexplained project term, a newcomer could not answer it or tell the choices apart, or the choices are not in a
table, rewrite that question.

## Answer

State the answer syntax once per round, after the last question, not per question:

```markdown
Answer: `yes` (take every suggestion), `<question><letter>` like `1c 2a` (pick per question), `<question>?` like `2?`
(not clear, explain more), or answer freely.
```

A `<question>?` question is rewritten more simply, not verbatim, still a 5-column table, and asked next round.

## Handoff

Only when run alone. The summary ends with this block, to confirm and pick the next step at once:

```markdown
Pick one to go on:

- `1`: confirm, then run `solution-brainstorm` (see and compare approaches, no code yet)
- `2`: confirm, then run `feature-workflow` (the whole process up to local commits)
- `3`: confirm, then implement directly in this session
- `4`: change the requirements or grill more

Or answer freely.
```

Exactly 1 of `1`, `2`, `3` has ⭐ right after the number, with a one-sentence reason on its line:

- `3` when the change is small and the approach is clear.
- `1` when several solutions are worth comparing before coding.
- `2` otherwise.
