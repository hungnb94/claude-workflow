# Handoff in plan mode

Single source of the "choose the next step in plan mode" rule. Read by `requirements-interview` and
`solution-brainstorm` when run alone, before showing the `Handoff` block. Change it here; do not copy it into a skill.

Caller mode or outside plan mode: skip this file.

Plan mode requires every turn to end with `AskUserQuestion` or `ExitPlanMode`. A requirements summary or option list is
not yet a plan: the user still picks the next step. Until then, do not call
`ExitPlanMode` and do not write the plan file.

## Ask for the next step

1. First print the full summary or brainstorm output in chat, without the `Handoff` block.
2. In the same turn, call `AskUserQuestion` with one single-choice question.
   - `requirements-interview`: two options: confirm and run `solution-brainstorm`, or change the requirements.
   - `solution-brainstorm`: the steps for the recommended option, with its label in the question. Each step of the
     `Handoff` block is one option, keeping number, order and ⭐. The `yes` line's action goes in the ⭐ option's
     description, with the ⭐ reason. The question adds: for another option, type `<label> <step>`, like `B 2`, in the
     free answer box. A hidden step `3` is absent from the menu too.
3. No `AskUserQuestion` in the session: print the `Handoff` block as text, then stop and wait, still without
   `ExitPlanMode`.

## After the answer

- The user picks: do that step in the same turn, by the skill's rule for it. Free answers also follow the skill's
  rule. The next step handles the plan file and its own `ExitPlanMode`.
- The user closes the menu without picking: stop; do not pick the next step, do not call `ExitPlanMode`.
