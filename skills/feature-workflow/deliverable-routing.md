# Deliverable routing

Read by `## Setup` of `/feature-workflow` before creating a branch or running B1. Types, routes and examples live only
here; add a type as a row in `## Routes`, without changing rules in `SKILL.md`.

## Classify

Put `STORY` into one type of `## Routes` by intent: what the user wants to receive when done (commits, a file or
ticket, an answer, a review). By intent, not keywords: "ticket", "code" or "fix" in the sentence does not decide the
type; a sentence about code can still ask for a ticket. Read the whole sentence: main verb and thing to deliver.

Incident example: `/feature-workflow create a ticket instead of using .workflow locally, use the folder in
~/.claude ...` is `artifact`: the user wants a ticket describing the change, not the code now. Right result: 1 issue
created, 0 commits.

Unsure between two types: treat it as unclear and follow `## Question`.

## Question

Type other than `code`, or unclear: state in one sentence what you understood (type and concrete output), then ask one
question whose choices are routes from `## Routes` (the understood type's route, the `code` route, and another); not
yes/no. Only `code` runs B1-B7. Other types create no branch and no commit: follow the route the user picks, then stop
the skill.

## Routes

| Type | Intent signal | Route |
|---|---|---|
| `code` | Wants code behavior changed, receives commits | Run the 7 steps of `/feature-workflow` |
| `artifact` | Wants a non-code product: ticket, PR description, document | Ticket: skill `issue-writing` then `gh issue create` (GitHub) or skill `bio:jira-ticket` (Jira); PR description: skill `pr-explainer`; document: write a doc file |
| `answer` | Wants to understand, compare or choose, no change yet | Answer directly; to compare options, skill `solution-brainstorm`; for deep research, skill `deep-research` |
| `review` | Wants comments on existing code or a PR | Skill `code-review`; a SOLID review: skill `review-pr-solid` |
| `mixed` | Several of the above | Split by type, confirm the order with the user, then run each route |

## Examples

- "Write an issue for moving the cache to Redis" → `artifact`; `issue-writing` then `gh issue create`; no branch.
- "Why is test X flaky, and how should we fix it?" → `answer`; answer directly or `solution-brainstorm`; no branch.
- "See whether PR #42 has any problem" → `review`; route `code-review`; no branch.

## Mid-run conflict

`01-requirements.md` records `Deliverable: <type>: <concrete output>`. If a mid-run answer contradicts `Deliverable`
(for example the user only wants a ticket while the type is `code`), stop before the next step, say what conflicts, and
go back to `## Classify`.
