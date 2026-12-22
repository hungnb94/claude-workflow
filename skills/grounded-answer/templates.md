# Grounded Answer - Labels and answer template

Read by `grounded-answer` in Step 4. Change labels, fixed sentences, or the template here.

## Three labels

Each point gets exactly one label. Translate label names into the asker's language; keep the symbols.

| Label | When | Required |
|---|---|---|
| ✅ Answered | The documents state it directly, no inference needed | A verbatim quote in quotation marks, with `file:line` or the connector location (page name, section) |
| ⚠️ Uncertain | Inference is needed; the text is vague; or sources conflict | A one-sentence reason and the relevant quote with location. On conflict, quote both and pick neither |
| ❌ Unknown | The sources read do not cover it | The fixed sentence "Not found in the sources read.", in the asker's language |

- ❌ speaks about the sources read; it does not claim the information exists nowhere.
- A ✅ answer only restates what the quote says. Adding anything the quote does not say makes the point ⚠️.

## The "Outside the documents (unverified)" line

- Only under a ❌ or ⚠️ point, and only when you really know something useful to the asker.
- Never under a ✅ point.
- Start it with exactly the label `Outside the documents (unverified):`, in the asker's language.
- Do not use it to pick a side when sources conflict.

## Answer template

```markdown
**1. <first point>** - ✅ Answered

<short answer>
> "<verbatim quote>" - `<file>:<line>`

**2. <second point>** - ⚠️ Uncertain

Reason: <inferred | vague | conflicting>, <one sentence>.
> "<verbatim quote>" - `<file>:<line>`

Outside the documents (unverified): <only when truly useful>

**3. <third point>** - ❌ Unknown

Not found in the sources read.

Outside the documents (unverified): <only when truly useful>

---
Sources read: `<file>`, `<file>`
Not covered: <sources or parts skipped, or "none">
```

## Example

Question: "How many days of annual leave do we get, can we work remotely, does the company pay for parking, and
how long is probation?"
Sources: `handbook.md`, `onboarding.md`.

```markdown
**1. Annual leave** - ✅ Answered

12 days of paid leave per year.
> "Official employees get 12 days of paid annual leave each year" - `handbook.md:15`

**2. Remote work** - ⚠️ Uncertain

Reason: vague, the documents do not say who approves it or for how many days.
> "Remote work is considered depending on the nature of the job" - `handbook.md:22`

**3. Parking support** - ❌ Unknown

Not found in the sources read.

Outside the documents (unverified): many companies state parking policy in admin department notices, so you could
ask that department.

**4. Probation length** - ⚠️ Uncertain

Reason: conflicting, the two files give different periods.
> "The probation period is 2 months" - `handbook.md:8`

> "The probation period lasts 60 working days" - `onboarding.md:5`

---
Sources read: `handbook.md`, `onboarding.md`
Not covered: none
```

Point 4 picks neither 2 months nor 60 working days.
Point 3 has an "Outside the documents" line because there is a truly useful hint, placed under the ❌ label and
kept apart from "Not found in the sources read."
