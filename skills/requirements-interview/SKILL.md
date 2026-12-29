---
name: requirements-interview
description: Interviews the user with question cards to agree a story's requirements and measurable AC before coding. Use when the user types /requirements-interview, "grill", "grill me", asks to pin down requirements or stress-test an idea or plan, or when /feature-workflow B1 calls it. Do not use to find solutions (solution-brainstorm) or write tickets (issue-writing).
argument-hint: <story or Jira key>
---

# Requirements Interview

Agree a story's requirements by interview: look up in code what it already answers, ask only what the user must
decide. Result: a requirements document with measurable AC.

The output follows the user's language. Keep technical terms in English. Fixed labels stay in English.

## Input

- `STORY` = `$ARGUMENTS`. Empty: ask what they want, do not guess.
- A Jira key (even inside a URL): use the `jira-lookup` skill; its title and description become `STORY`.
- First line of args is `CALLER: feature-workflow`: caller mode. Next lines are `DIR: <path>`, then `STORY`.
  Without that line: run alone.
- Caller mode plus a `PLAN_FILE: <path>` line (caller in plan mode): everything written to
  `<DIR>/01-requirements.md` goes into that plan file's `## 01-requirements.md` section instead; nothing goes to `DIR`.

## Standards detection

Before the first question, detect the platform via `platforms.md` per `standards-lookup.md` (path: `<Base directory
of this skill>/../solution-brainstorm/standards-lookup.md`; else Glob `**/solution-brainstorm/standards-lookup.md`)
and read the standards found, then read [`questions.md`](questions.md) (same folder,
`${CLAUDE_SKILL_DIR}/questions.md`). Detect and read the standards yourself, then record their paths in
`Applied standards`. `questions.md` holds counts, choice rules, card frame and answer syntax; write every question per
its `## Question card`.

## Interview

Walk the decision tree, like the grilling skill, until both sides understand the story alike.
Each round, ask every ready question, then wait before planning the next. Ask parents before children: each
answer opens children about its consequences (choosing "save drafts" raises how long, where drafts go on logout);
ask until no child is left. Close every branch in `## Required branches` of `questions.md` one of its three ways. Look
up code yourself (Grep, Glob, Read), no reading limit, noting facts with file:line
as found: they decide the next question. The answerer may be new to project and code alike, so:

- Look up and answer every fact in the code. Ask only what the user must decide. Your answers still appear
  in the round's `Looked up` block (frame in `## Question card`) so the user can overrule a wrong one; an overruled
  line becomes a question next round.
- Story changes off-standard or mixed-responsibility code (`## Touched legacy code` of `<Base directory of this
  skill>/../legacy-refactoring/SKILL.md`): default is characterization tests, then refactor the touched part. Only if
  the user picks a minimal in-place fix for an area, record in `Decisions` the line `In-place fix agreed: <file or
  area>`; no line means no agreement.
- For each constant, flag, config key or rule the story changes or puts behind a toggle, grep **every** reference
  (production code, UI, service, test, config/JSON): first the full name or import, then the literal value where code
  copies it (e.g. `5 * 60`, `300_000`). Record each use with file:line in `Related files or areas`, marked in scope or
  out of scope with a reason.
- Code named as a model: check it against the platform's **Anti-patterns** and **Outdated signals** in `platforms.md`
  and the standards, note file:line; list an outdated model in `Related files or areas` as `do not copy` with file:line.

Before showing the summary, rewrite AC with words like "same as", "correct", "nice", "not overlapped" lacking a
measure into measurable conditions (a number, a baseline, a test scenario).

A story has UI when it changes what users see: app, web, also CLI and TUI. Fill the `UI` field
yourself when code and story make clear the platform, the changed screen or flow and how to open it; ask the user
about anything missing.

The `UI evidence` field is `UI evidence: <none | video | screenshots>`, default `none`: set `video` or `screenshots`
only when the user explicitly asks for video or screenshots in `STORY` or an answer; no separate
question for this field. `UI: none` means always `UI evidence: none`.

If `UI evidence` is not `none`, or an AC needs a device, emulator, browser, test account, external service or human
checker, ask in the same round (each per `## Question card` of `questions.md`): which device or emulator (or is one
available); which test account or environment; how config or feature flags reach the app (local JSON, remote config,
build flag, ...). Record answers in `Run environment`. Never record secrets: only "user supplies at run time"
or the env var name. None needed: `Run environment: not needed`.

When the `Performance` branch adds an AC and the project already has a benchmark for that code, add the line
`Measure command: <command>` to `Run environment`. No benchmark: leave the line out; do not ask for one.

Open decisions mean another round; a vague answer also counts as open: ask it again, do not
guess. When no decision is open and all required branches are closed, show the requirements summary and await
confirmation.

## Summary

The summary has a line with the detected platform and standards; a user's change wins: find its
absolute path per step 2 of `standards-lookup.md`. The summary has the `UI` line and the `UI evidence` line for the
user to confirm too. The summary has the reference list above so the user sees what changes and what does not. It
has a `Branch | How it closed` table with all 8 required branches, each cell: the settling question, a `Looked up`
line with file:line, or `not applicable: <reason>`. Run alone, the summary ends with the `## Handoff`
block of `questions.md`; caller mode omits it (the caller confirms). Not done until confirmed.

## Output

The document has: `Goal`; the AC table in the frame below; field `UI`; field `UI evidence`; section
`Run environment`; `Out of scope`;
`Decisions` (questions and answers, with the `In-place fix agreed` line if any); `Impact and bug risk`;
`Related files or areas` (with the reference list above and `do not copy` models, if any); `Invariants` the user
states, if any; `Applied standards` with what `standards-lookup.md` says to record (platform, absolute standards paths
or `none`, priority order). The section is always present, always headed `## Applied standards`, even when
the value is `none`.

```markdown
| # | AC |
|---|---|
| 1 | <measurable condition> |
```

`UI` is `UI: none`, or `UI: <platform>: <changed screen or flow>, <how to open it>`. Not done while the AC table
has an empty cell or the `UI` field is missing.

Build and tests are not AC: they run after coding. The AC table records only visible behavior.

- Run alone: show the summary, wait for confirmation, then print the confirmed requirements in chat; no file.
  A `## Handoff` answer both confirms and picks the next step, so act in the same turn, no re-asking:
  - `1` or `2`: call Skill `solution-brainstorm` or `feature-workflow` (in the plugin:
    `workflow:solution-brainstorm`, `workflow:feature-workflow`). The first args line is
    `AGREED REQUIREMENTS: requirements-interview`, then the confirmed requirements verbatim.
  - `3`: skill done; the session implements the requirements and `Applied standards`, following
    `direct-implement.md` (path: `<Base directory of this skill>/../solution-brainstorm/direct-implement.md`; else
    Glob `**/solution-brainstorm/direct-implement.md`): plan mode, branch, tests first,
    one `atomic-commit` per finished change, then build and test. Write code per `comment-policy.md` (path:
    `<Base directory of this skill>/../solution-brainstorm/comment-policy.md`; else Glob
    `**/solution-brainstorm/comment-policy.md`).
  - `4` or a free answer: ask another round, then re-show summary and `## Handoff`.
  - In plan mode: before showing the summary, read `plan-mode-handoff.md` (path:
    `<Base directory of this skill>/../solution-brainstorm/plan-mode-handoff.md`; else Glob
    `**/solution-brainstorm/plan-mode-handoff.md`) and ask for the next step its way, before any plan approval screen.
- Caller mode: once no decision is open, write the requirements to `<DIR>/01-requirements.md`, without the
  `Status: done` line and without showing the summary yourself; return control to the caller. With `PLAN_FILE`: write
  into the plan file section per `## Input`. The caller adds its fields, shows the summary, awaits user confirmation.

## Do not

No code edits, branches or commits. Run alone, no file writes. `## Handoff` choice `3` is the session's job after
this skill, not the skill's.

## Report

Run alone: confirmed requirements, open decisions if any, the picked next step. Caller mode: one line with
the path of the written `01-requirements.md`.
