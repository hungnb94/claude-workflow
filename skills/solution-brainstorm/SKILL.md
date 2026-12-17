---
name: solution-brainstorm
description: Brainstorms solution options for a coding task, compares their trade-offs, and recommends one for the user to choose. Use when the user asks for options, approaches, or trade-offs before coding, such as "what are the ways to", "how should I solve", "compare approaches", or "brainstorm solutions". Do not use for plain implement, fix, or review requests, or to write code or edit files.
---

# Solution Brainstorm

Think through a coding task before any code is written.
Produce many options, keep the best few (counts in `templates.md`), recommend one, and stop to ask the user.

The output follows the user's language. Keep technical terms in English.

Read-only: do not edit files, and do not write implementation code.
Use a subagent only in Step 4 when the mode is `generator`, and never `subagent_type: "fork"`: a fork carries your
whole context into the generator, which then writes long cards that differ in length.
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

Pick the profile from `### Profiles` in `templates.md` Counts: read the `SIZE:` line of the argument
and take the row whose **Chọn khi** matches; with no `SIZE:` line, the profile is `default`.
Then pick the mode from `### Execution` next to it: the first row whose **Chọn khi** matches the argument and the profile.

When the argument contains the line `CALLER: feature-workflow`,
the calling workflow has already agreed the requirements with the user and picks the option itself.
Then Read the requirements file the argument names, skip Step 3 and the question at the end of Step 6,
and write an **Assumptions** list (including the migration choice from Step 2, if any).
The requirements file and the Assumptions take the place of the Step 3 answers in `BRIEF`.

### Step 1. Survey and detect

Profile `nhỏ` with a caller set (Step 0): survey only the requirements file and do not Read source.
Take the code around the target from `File hoặc khu vực liên quan` and `Impact và rủi ro bug`,
and the untested legacy mark, the SRP check, the owner scope check, and the outdated signals (Step 2)
from `Impact và rủi ro bug` and `Các quyết định`.
When the file says nothing about a check, write the Assumption `chưa kiểm <check>: file yêu cầu không ghi`
instead of reading code or dropping the check silently.

Otherwise:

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
Pick as many lenses as **Lenses** of the profile, in the pick order of `lenses.md`.
Mode `inline` (0 subagents): write the cards yourself through every picked lens,
with web calls only as the profile's **Web** cell allows,
and write the `file:line` you read for each claim about the codebase, as the generator does.
Mode `generator`: spawn one `sb-1-generator` with every picked lens.
Pass only `BRIEF` (the task, your Context notes, and the Step 3 answers or Assumptions), `LENSES` (the picked lenses),
the absolute paths `LENS_CATALOG` and `TEMPLATES`, and `OPTION_COUNT` (**Options** in Counts).
If the generator fails or returns too few cards,
write the missing rows yourself through the same lenses and say so in Context.

Merge the cards into part 3 in lens order.
Always write as many options as **Options** in its Counts.
No shortcut for easy tasks: a profile cuts work, never the number of rows.
A row that shares the main pattern of an earlier row #n stays as its own row,
marked `Merged into #n`; the row count never changes.

### Step 5. Converge

Judge every option against the criteria in `templates.md` and give each a verdict.
Keep as many as **Kept** in its Counts.
The kept options differ in main pattern, follow the investment rule in Counts,
and include at least one option that follows the platform standards.

Score the kept options yourself, in one pass in label order (A first):

1. Read each option from its card in the `## Option card` shape of `templates.md`
   (the generator's, or yours for a row you wrote),
   without its Knowledge line (a source pointer, not part of the mechanism).
   Put any Trade-off, `nợ SRP`, or `Lý do scope rộng hơn` from its Reason cell into Breaks written rule.
2. Read `## Criteria`, `## Weights`, and `## Judge rubric` in `templates.md`.
   Score one criterion at a time across all kept options, in criterion order, 1-5, where 5 is always the best end.
   Judge the mechanism, not the writing: a longer or more confident card earns nothing for its length.
3. When a card makes a claim about the codebase that changes a score, check it.
   When a caller is set (Step 0), do not Read or Grep source: rely on the `file:line` in the card,
   or on the requirements file for a card you wrote; a claim without evidence earns no points in criterion 1.
   Without a caller, check the claim with Read or Grep; a false claim lowers criterion 1 and says so in the Reason.
4. Apply the cap in `## Weights` to an option that copies a pattern the standards in `BRIEF` name as an anti-pattern
   or outdated, and say so in the Reason.
   Apply the copy-to-mirror cap in **Maintainability** of `## Judge rubric` to an option that copies existing code
   to follow a pattern, unless the card says why duplication is better here, and say so in the Reason.
5. Add up each option's scores into the Total row with the weights and cap in `## Weights` of `templates.md`.
   Recheck each sum before writing it.
   On a tie, order by the tie rule in `## Weights`, taking each option's investment from its Investment line.
6. Rank by Total. Keep any **Close call** (Totals within that many points in Counts) for the Recommendation.
   When a caller is set (Step 0), also give the Total of the first and second option
   for the `Top 2:` line of the Recommendation.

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
