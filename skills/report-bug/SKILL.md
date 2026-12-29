---
name: report-bug
description: Drafts a bug report about a skill, agent, or hook of the workflow plugin for its public GitHub repository. Use when the user types /report-bug or /workflow:report-bug. Do not use for a bug in the user's own project or in another plugin.
argument-hint: "[what went wrong]"
disable-model-invocation: true
---

# Report a plugin bug

Turns a failure of this plugin into a bug report for `hungnb94/claude-workflow` with enough facts to fix it.
The report is public, so it runs only when the user types the command.

The output follows the user's language. Keep technical terms in English.
The issue title and body are written in English.

## Workflow

### Step 1. Get the failure

Input: `$ARGUMENTS`.

If `$ARGUMENTS` is empty and the conversation shows no failure, ask what went wrong. Do not guess.

A report needs the expected result, the actual result, and a way to reproduce the failure.
If one of them is missing, ask for all missing ones in one message, at most 5 questions.
Write `TBD` for anything else that is missing, and add a question to `Open questions`.

Two different failures make two drafts, so each issue holds one bug.

### Step 2. Check the scope

Only a skill, agent, or hook found in `skills/`, `agents/`, or `hooks/` of the `workflow` plugin is in scope.
A bug in the user's own project or in another plugin is out of scope: say why, and stop.

### Step 3. Collect the evidence

Use only the current conversation and the files of this plugin. Do not read the logs of other sessions.

Take the version of the component that failed, not of the one installed now: an update can make them differ.

- Its base directory in the conversation usually holds the version number.
- A base directory with no version number (the plugin was loaded with `--plugin-dir`):
  read `.claude-plugin/plugin.json` at the root of that plugin.
- An agent or a hook shows no base directory: read `${CLAUDE_SKILL_DIR}/../../.claude-plugin/plugin.json`,
  and say in the draft that this is the installed version.

When the component did not follow its own instructions, find the rule it broke.
Cite it as `file:line` from the plugin root, for example `skills/atomic-commit/SKILL.md:36`.

### Step 4. Draft and redact

Read [`redaction.md`](redaction.md) (`${CLAUDE_SKILL_DIR}/redaction.md`) first and apply it to every draft.

Read these, and only the parts named:

- [`templates.md`](../issue-writing/templates.md) (`${CLAUDE_SKILL_DIR}/../issue-writing/templates.md`):
  only `## Bug`. Fill every Required field.
- [`issue-writing`](../issue-writing/SKILL.md) (`${CLAUDE_SKILL_DIR}/../issue-writing/SKILL.md`):
  only `### Title`, `### Bug reports`, and `## Missing information`.

Name the failing component in the title and in `Environment`.
Give the plugin version as a number in `Environment`.
Put the broken rule and its `file:line` in `Evidence`.

Run `mktemp -d` once for each draft, so drafts never share a file.
A shell variable can be lost between two commands, so use the path that `mktemp` printed.
Write `title.txt` and `body.md` there with the Write tool. Do not put the text into a shell command.
Then do the second read from `redaction.md` on both files.

### Step 5. Look for duplicates

Each draft gets its own searches, over open and closed issues:

```bash
gh issue list --repo hungnb94/claude-workflow --state all --search "<keywords>" --json number,title,state,url
```

Take the keywords from the redacted draft. Use only lowercase letters, digits, and spaces.
GitHub returns only issues that match every word, so a long query misses duplicates.
Use 2 to 3 keywords in each search, and run at least 2 searches:
one for the component name, one for the symptom.

When an issue looks like the same bug, show its number, title, state, and link,
and ask the user to choose one:

- Comment on that issue: write the new facts to `comment.md` in the draft folder, under the same rules as the body.
- Create a new issue.
- Stop: send nothing for this draft, and go on with the next one.

When a search fails, say that duplicates were not checked, and go on to Step 6.
Only when `gh` is missing or not logged in, follow [When sending fails](#when-sending-fails)
after the approval instead of Step 7. After any other search error, still send with Step 7.

### Step 6. Show the exact text and wait

Read the files again and show their text word for word:
the title and body for a new issue, or the comment for an existing one.
Print each one inside a four-backtick block, so the labels and code blocks show as written.
Say where it goes, and that it will be public under the user's own GitHub account.

Send nothing until the user says yes to this text.
An earlier agreement or auto pilot does not count.
When the user changes the text, update the file, do the second read, show it again, and wait again.

### Step 7. Send

Send from the approved files, so the sent text is the approved text.

A new issue:

```bash
gh issue create --repo hungnb94/claude-workflow --title "$(cat <dir>/title.txt)" --body-file <dir>/body.md --label bug
```

A comment on an existing issue:

```bash
gh issue comment <number> --repo hungnb94/claude-workflow --body-file <dir>/comment.md
```

Give the user the link.
After a new issue, read the labels back, because GitHub can drop a label without an error
when the user has no push access:

```bash
gh issue view <number> --repo hungnb94/claude-workflow --json labels,url
```

When the `bug` label is missing, say so.
When a command fails, follow [When sending fails](#when-sending-fails).

## When sending fails

This applies when `gh` is missing or not logged in, the network is down, or GitHub returns an error.
A search error in Step 5 alone does not lead here.

When the result is unclear (a timeout, or a connection lost halfway), the issue or comment may exist.
Check before you send again. For a new issue, list the user's own latest issues.
Do not use `--search` here, because the search index can lag:

```bash
gh issue list --repo hungnb94/claude-workflow --state all --author "@me" --limit 10 --json number,title,createdAt,url
```

For a comment:

```bash
gh issue view <number> --repo hungnb94/claude-workflow --json comments
```

- It is there: give the link, and do not send it again.
- It is not there: send the same approved file once more.
- The check cannot run: do not send again, and say that the result is unknown.

When `gh` refuses `--label`, run the check above to confirm that no issue was created,
then send again without `--label bug`, and say that the label is missing.

When it still cannot be sent, print:

1. The reason, with the error line of `gh`.
2. The approved title and body, or the comment, word for word.
3. `https://github.com/hungnb94/claude-workflow/issues/new`, and for a comment the link of the existing issue.

## Do not

- Do not create an issue or a comment before the user approved its exact text.
- Do not fix the bug, and do not run the failing skill again to reproduce it.
- Do not edit files of the user's project or of the plugin.

## Report

Give the link of each issue or comment, and list every `TBD` and what was not checked.
When nothing was sent, say so.
