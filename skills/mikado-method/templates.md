# Mikado Method templates

Read by `mikado-method` before the goal approval. Limits and templates live only here.

## Limits

- Attempts without a finished node: 9

The counter goes back to 0 each time a node is finished. Reaching the limit means the goal is probably wrong or too big:
stop and let the user decide.

## State file

`mikado.md` for one run. Indent a prerequisite under the node that needs it. Give each node a number and never reuse it.
A node that two others need appears once; the second place says `needs #<n>`.

```markdown
# Mikado: <goal>

Done when: <what the user or a test can observe>
Check: `<build and test command>`
Branch: mikado/<slug>
Base: <commit the branch started from>
Approved: <date>
Attempts without a finished node: 0
Current attempt: none

## Graph

- [ ] #1 <goal> (feat)
  - [ ] #2 <prerequisite> (refactor)
    - error: `<real error line that revealed it>`
    - [x] #3 <prerequisite> (refactor) <commit>
      - error: `<real error line that revealed it>`
  - [ ] #4 <prerequisite> (refactor), needs #3
    - error: `<real error line that revealed it>`

## Later

- <cleanup or idea found on the way, file:line>
```

While an attempt runs: `Current attempt: #2 | files: <path>, <path> (new)`.

## Goal approval

```markdown
**Goal**: <the part of the feature that old code blocks>
**Done when**: <observable condition>
**Check**: `<command>`
**Branch**: `mikado/<slug>`, from `<current branch or commit>`
**Not in this run**: <rest of the feature, or none>

After you approve, I try, undo, and commit on that branch without asking again. I stop after <limit> attempts in a row
without a finished node. Nothing is pushed.
```

## Report template

```markdown
**Result**: <goal reached | stopped: reason>
**Last check**: `<command>`, <result>
**Branch**: `mikado/<slug>`

| Node | Commit |
|---|---|
| #3 <name> | <hash> <subject> |

**Open leaves**: <node and its error line, or none>
**Later**: <items, or none>
**Graph**: <absolute path of mikado.md>
```
