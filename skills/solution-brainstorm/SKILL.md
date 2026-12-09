---
name: solution-brainstorm
description: Brainstorms solution options for a coding task, compares their trade-offs, and recommends one for the user to choose. Use when the user asks for options, approaches, or trade-offs before coding, such as "what are the ways to", "how should I solve", "compare approaches", or "brainstorm solutions". Do not use for plain implement, fix, or review requests, or to write code or edit files.
---

# Solution Brainstorm

Think through a coding task before any code is written.
Produce many options, keep the best few (counts in `templates.md`), recommend one, and stop to ask the user.

The output follows the user's language. Keep technical terms in English.

Read-only: do not edit files, and do not write implementation code.
Use subagents only in Steps 4 and 5, and never `subagent_type: "fork"`: a fork inherits your context,
so the lenses stop differing and the judge stops being blind.
Do not start any other workflow; only suggest one in the last message.

## Source priority

When sources disagree, follow the priority in step 4 of `standards-lookup.md`; that list is the only one.
A pattern found only in the existing code is not a project convention,
so an option that copies one the standards name as an anti-pattern
or outdated gets the cap in `## Weights` of `templates.md`.

An option that goes against a written project rule (CLAUDE.md, AGENTS.md, docs/adr) is still allowed.
Label it **Trade-off** and name the rule it breaks.

## Workflow

### Step 0. Get the task

The task is `$ARGUMENTS`.
A caller that invokes this skill on its own, the model or another skill, passes a one-line task summary as the argument.
If `$ARGUMENTS` is empty or only spaces, ask the user what to solve.
Do not guess a task.

When the argument contains the line `CALLER: feature-workflow`,
the calling workflow has already agreed the requirements with the user and picks the option itself.
Then Read the requirements file the argument names, skip Step 3 and the question at the end of Step 6,
and write an **Assumptions** list (including the migration choice from Step 2, if any).
The requirements file and the Assumptions take the place of the Step 3 answers in `BRIEF`.

### Step 1. Survey and detect

- Read the build files, the package or folder layout, CLAUDE.md, AGENTS.md, and docs/adr.
- Follow `standards-lookup.md` (next to this file; if missing, Glob `**/solution-brainstorm/standards-lookup.md`)
  to pick the platform section in `platforms.md` and read its standards.
  When a caller is set (Step 0) and the requirements file already records the platform and standards,
  use those standards instead of looking them up again,
  but still read that platform's section in `platforms.md` for Step 2's **Outdated signals**.
  Write the platform and the absolute paths of its standards in your Context notes, so they reach `BRIEF`.
  Use only the architecture, pattern, and migration rules of the standards;
  ignore rules about how another workflow runs (slices, delegation, commits).
- Mark the target as untested legacy when no test covers it or it cannot be instantiated in a test.
  Then Read the `legacy-refactoring` rules: `../legacy-refactoring/SKILL.md` from this skill's base directory;
  if missing, Glob `**/legacy-refactoring/SKILL.md`.
  Read `techniques.md` next to it (`legacy-refactoring/techniques.md`) for a technique's steps.
  If it cannot be read, say so and continue.
  Use `Mũ: feature` techniques only when the task adds behavior;
  for a pure refactor use only `Mũ: chung` techniques (Two Hats).
- Apply the SRP check (`## Kiểm tra SRP` in the `legacy-refactoring` rules) to every class
  and function the task changes, tested or not.
  Note each hit (file:line, test net or not) in Context.
- Apply the owner scope check (`## Kiểm tra phạm vi owner` in the `legacy-refactoring` rules)
  to every lifecycle, listener, or scope dependency the task adds or rebinds.
  Note its owners (narrow to wide, with cause) in Context.

### Step 2. Check for outdated tech

Compare the project with the **Outdated signals** line of the section
and with the migration rules in the standards from Step 1, if any.

- Signal found: list what you found (file and line).
  Add one question to Step 3: migrate as part of this task, or keep the current tech?
- A written project rule (CLAUDE.md, AGENTS.md, docs/adr) that already decides it counts as the answer. Do not ask.
- No signal found: continue.

### Step 3. Clarify

Ask everything in one message, then wait:
the migration question from Step 2 (if any) plus only what blocks option design, at most 5 questions in total.
If nothing blocks, or a caller is set (Step 0), ask none and continue.
If the user says to just go, write an **Assumptions** list (including the migration choice you assumed) and continue.

### Step 4. Diverge

Read `templates.md` and `lenses.md` (both next to this file).
Pick as many lenses as **Generators** in Counts, in the pick order of `lenses.md`.
In one message, spawn one `sb-1-generator` per lens so none sees another's output.
Pass only `BRIEF` (the task, your Context notes, and the Step 3 answers or Assumptions), `LENS`,
the absolute paths `LENS_CATALOG` and `TEMPLATES`, and `OPTION_COUNT` (**Options per generator** in Counts).
If a generator fails or returns too few cards,
write its missing rows yourself through the same lens and say so in Context.

Merge the cards into part 3 in lens order.
Always write as many options as **Options** in its Counts.
No shortcut for easy tasks.
A row that shares the main pattern of an earlier row #n stays as its own row,
marked `Merged into #n`; the row count never changes.

### Step 5. Converge

Judge every option against the criteria in `templates.md` and give each a verdict.
Keep as many as **Kept** in its Counts.
The kept options differ in main pattern, follow the investment rule in Counts,
and include at least one option that follows the platform standards.

Score the kept options with the blind judge:

1. Use each option's card in the `## Option card` shape of `templates.md`
   (the generator's, or yours for a row you wrote), without its Knowledge line, which would reveal the lens.
   Put any Trade-off, `nợ SRP`, or `Lý do scope rộng hơn` from its Reason cell into Breaks written rule.
   Relabel the cards `O1`, `O2`, and so on in a shuffled order.
2. In one message, spawn as many `sb-2-judge` as **Judge agents** in Counts.
   Give each `CARDS`: one block per reading order, as many blocks as **Judge orderings** in Counts,
   each block holding every card written out in full in that order.
   Make the orders by the rule under Counts in `templates.md`.
   Also pass `BRIEF`, `TEMPLATES`, and `SHORTLIST` (**Detailed** in Counts).
3. Map the labels back and average each score over every ordering of every judge.
   Add up each option's scores into the Total row with the weights and cap in `## Weights` of `templates.md`.
   Recheck each sum before writing it.
   Keep any shortlist disagreement between orderings or close call for the Recommendation.
   When a caller is set (Step 0), also add up each ordering's own Total for its first and second option,
   with the same weights and cap, for the Recommendation.
   If a judge returns fewer tables than the blocks in its `CARDS`, or every judge fails,
   say so in Context and score each ordering that has no table yourself.

Untested legacy: A uses the cheapest sufficient rung of the catalog's cost ladder.
Any later option that climbs a rung states why the cheaper rung is not enough (`Lý do bậc rẻ hơn không đủ`).
Every option that changes untested code writes characterization tests for the touched part first
and refactors that part in its own `refactor` commit
before the feature commit (`## Code cũ bị chạm` in the `legacy-refactoring` rules).

SRP check fired: drop any option that puts a new responsibility into the target.
A follows the check's cheapest reaction that still refactors the touched part.
Keep an in-place option without that refactor only when the user agreed to it (`/feature-workflow` B1, or Step 3 here),
which the requirements file records as a `Sửa tại chỗ được đồng ý` line;
it names its `nợ SRP` in its Reason cell and scores lower on criterion 7.

Owner scope check fired: drop any option that reaches its owner through a wider object.
A wider-owner option writes `Lý do scope rộng hơn` in its Reason cell.

### Step 6. Write and stop

Read `comment-policy.md` (next to this file).
Fill in the `templates.md` output.
Use the project language for skeletons.
Keep each skeleton short and follow the comment policy: no comments except `// pseudo` when you are unsure of an API.

End with the recommendation and ask the user which option to choose.
Then stop.
Offer to implement it or to hand it to `/feature-workflow`, but do neither on your own.

When a caller is set (Step 0), leave out the closing question and the offer,
and hand control back to the caller after the recommendation.

If the user later asks you to implement the chosen option in this session, write the code by `comment-policy.md`.
