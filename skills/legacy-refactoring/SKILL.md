---
name: legacy-refactoring
description: Rules for changing untested or legacy code - characterization tests, Boy Scout rule, Sprout/Wrap, seams, Branch by Abstraction, Strangler Fig, Mikado, cost ladder, SRP check, owner scope check. Use when a task touches legacy code, or when planning, coding, or reviewing an incremental refactor. Do not use for platform rules (use android-standards or kmp-standards).
---

# Legacy refactoring

Single source for touched legacy code, Boy Scout, cost ladder, SRP check, owner scope check and
technique definitions. Read it for untested legacy targets (no covering test, or not
buildable in a test), or you need Boy Scout, SRP check or owner scope check.
Heuristics (Feathers, Fowler, Hammant, Ellnestam/Brolund), not an industry standard.

The output follows the user's language. Keep technical terms in English.

Hat rule (Two Hats): `Hat: feature` is only for feature tasks; a pure refactor
(e.g. a refactor option in `/solution-brainstorm`) uses only `Hat: any`.

## Touched legacy code

- Scope: code the task changes (not only reads or calls) that breaks standards or mixes responsibilities.
  Fixing a poor base later costs more.
- No tests: first write characterization tests pinning the touched part's behavior.
- Then refactor the touched part to standard as its own `refactor` commit, before the feature commit;
  the feature commit only adds behavior on top.
- Minimal in-place fix (no refactor) only if the user agreed at B1 of `/feature-workflow`,
  i.e. `Decisions` in `01-requirements.md` has an `In-place fix agreed: <file or area>` line covering the touched part
  (standalone `/solution-brainstorm` asks at Step 3); record debt: `SRP debt` per SRP check,
  `untested debt` per Full tests for new code.
- Touched part that cannot enter the test harness: do not refactor it; record `untested debt: <symbol>`.
  Standalone `/solution-brainstorm` asks at Step 3.
  In `/feature-workflow`, `fw-4-implement` cannot ask the user:
  if an `In-place fix agreed` line covers it, make the minimal fix;
  if an `Auto-decided by brainstorm` line does, follow its option;
  else record `<#> failed cannot enter the test harness: <file or area>` for that item;
  the main session handles it per `## Blocker decisions` in `feature-workflow/blocker-decision.md`.
- Off-standard code outside the touched scope: do not refactor; record in `Follow-up refactors`
  (in `/feature-workflow`: `fw-4-implement` records it in `Follow-up work` with a file list, never in both).
- The <2 implementations rule (Shared conventions) still applies:
  refactoring is no reason to add an abstraction.

## Boy Scout

- Unit: each `STEP` item that changes existing files (in `/feature-workflow`: each `fw-4-implement` item).
  Covers every changed existing file, including docs and prompts (skill/agent markdown): code in such repos.
  Pure config (JSON, version) is exempt, no reason needed.
- Scope: only the function or class (docs/prompts: section) the item changes; not parts only read or called.
- Improve at least one thing in scope, behavior unchanged. Allowed (closed list): `rename` (for clarity),
  `extract function`, `remove duplication`, `named constant` (for a magic number), `delete dead code` (including
  old comments), `simplify condition`, `add missing test` (for touched behavior). Nothing else counts.
- Forbidden: changing behavior; adding an abstraction (the <2 implementations rule still applies); format-only changes;
  changes outside the touched scope.
- Separate `refactor` commit, tests green, before the item's feature commit.
  A `refactor` commit from `## Touched legacy code` counts as the improvement; no second commit.
- Nothing worth fixing: record `no improvement: <reason>`; no change just to meet the rule.

## Replaced paths

- Scope: an item replacing a code path: function, class, flag/config branch, resource (string, asset, config key),
  and tests checking only the old path. Applies to pure config (JSON) too; the `## Boy Scout` config exemption
  does not.
- Grep its names and literals (code, tests, config, strings). Counting rule: skip references from the old path
  and from tests only checking it (deleted in the same commit, below). No references left: delete it in the item's
  feature commit, not a separate `refactor` commit; references left: keep it.
  Deleting is item behavior, not a `## Boy Scout` improvement.
- Tests checking only the old path are the sole exception to never deleting existing tests: delete only when every
  assertion checks only a symbol or literal of the old path deleted in the same commit, and grep at `HEAD` finds no
  reference to them. A test asserting anything else stays; follow the rule for changing existing expectations.
- Existing dead code (not created by the diff): delete only within Boy Scout scope (the function/class/section the
  item changes), counted as a `## Boy Scout` "delete dead code" improvement; outside it, keep it, record it
  in `Follow-up refactors` (in `/feature-workflow`: the outdated-pattern line in `Follow-up work`, in the line format
  of item 4 of `<output>` in `fw-4-implement`).

## SRP check

- Scope: classes, modules, functions the task changes or adds to, tested or not (not only read or called).
  Mixed responsibilities = ≥2 independent reasons to change; YAGNI limit:
  ignore small private helpers using state; never split just for file length.
- Hard rule: never put a NEW responsibility into the target;
  it goes in a new class (Sprout Class/Wrap Class, not Sprout/Wrap Method).
- Changing logic in a mixed area: without a test net, write characterization tests first (Touched legacy code);
  then Extract Method/Class (Fowler) on the touched part in its own `refactor` commit before the feature commit,
  unit-test it happy/edge/error, then make the task's change in the extracted code.
- Minimal in-place fix only if the user agreed at B1 (an `In-place fix agreed` line, as in Touched legacy code;
  e.g. the split exceeds story budget): record `SRP debt: <target> - <reason it is not split>`.
  No hand-made Extract Class without characterization tests.
- Split only responsibilities the task touches; record the rest in `Follow-up refactors`
  (responsibility, file:line, technique).

## Owner scope check

- Scope: lifecycle/registration dependencies the task adds or re-attaches (lifecycle owner, listener host, scope,
  Context). List candidate owners from narrowest to widest, with why each binds the target.
- Hard rule: use the narrowest owner stopping the target at the right time and for the right cause, passed in by
  the caller; the target never takes a wider object to pull the owner out.
- Same behavior today is not a tie: the narrower owner wins.
  A wider owner must record `Wider scope reason`; "less to pass in" is not a reason.

## Cost ladder

| Rung | fw (adds a feature) | Enough when | Climb when |
|---|---|---|---|
| 1 | Sprout/Wrap | Small, independent change, no old logic to edit | Existing logic must change, or the call site needs another branch |
| 2 | dependency-breaking Feathers | A seam can be fixed/created within one story | Replace a part with ≥2 implementations or ≥2 consumers, old and new paths coexisting over many commits |
| 3 | Branch by Abstraction | The replacement is inside the codebase | Replacing a whole subsystem across an external boundary |
| 4 | Strangler Fig | Last rung | None - propose splitting the story |

Mikado Method overlays any rung, is not one.
Cost order within rung 1 of fw: Sprout Method < Sprout Class < Wrap Method < Wrap Class.

## Shared conventions

- Climbing a rung requires `Why the cheaper rung is not enough`; missing information: record a question, no guess.
- Compare rungs only between options with the same owner scope; a cheaper rung never offsets a wider owner.
- Sprout/Wrap inserts only ONE unconditional call (or rename + wrapping method), no new if-else in the old method.
- Count interfaces by implementations, not consumers (call sites). A second data source the task needs (fake, mock,
  stub, offline, demo, unfinished backend; chosen at build, runtime, or in tests) is a second implementation,
  even with only 1 consumer. With 1 implementation and no need for a second source, create no interface.
- No new abstraction with <2 implementations;
  Extract Interface and Branch by Abstraction are allowed with ≥2 implementations, even with only 1 consumer.
- Never self-climb a rung while executing; on failure, record the reason and BLOCKED.

## Full tests for new code

- New sprout/wrap/extract code: unit tests written FIRST (TDD), happy/edge/error, same commit.
- Call site into legacy: characterization test if it can enter the harness; otherwise record
  `untested debt: <symbol>` in plan/output.
- No coverage threshold.

## Read when needed

| Task | Read |
|---|---|
| Technique definitions, steps, tests (Sprout Method to Mikado Method) | `techniques.md` |
| Rule sources | `references.md` |
