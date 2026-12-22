---
name: grounded-answer
description: Answers questions only from documents (files, the current directory, or a connector such as Google Drive or Confluence), labeling each point answered with a quote, uncertain, or unknown, keeping outside knowledge separate. Use for /grounded-answer or for no-invention answers from docs, specs, policies, or wikis. Do not use for general knowledge, writing, editing, or summarizing whole docs, or debugging.
argument-hint: "[file | folder | connector] <question>"
disable-model-invocation: true
---

# Grounded Answer

Answer only from documents. Each point of the question gets exactly one label: ✅ Answered, ⚠️ Uncertain, or ❌
Unknown. Why: without this skill, Claude tends to present outside knowledge as if the documents said it, state
mere inferences as certain, and skip points it cannot answer.

The output follows the user's language. Keep technical terms in English.
This skill only reads; it edits no file.

## When to read the other files

- [`templates.md`](templates.md) (same folder, `${CLAUDE_SKILL_DIR}/templates.md`): read in Step 4, before
  writing the answer. It holds the three label definitions, the fixed ❌ sentence, the answer template, and an
  example.

## Workflow

### Step 1. Get the question and the source

Input: `$ARGUMENTS`.

- If `$ARGUMENTS` is empty, or names only a source with no question: ask what the user wants to know, then stop.
  Do not invent or guess a question.
- Separate the source from the question. The source is a named file or folder, a named connector (Google Drive,
  Confluence, Notion…), or nothing.

### Step 2. Read the source

- Named file or folder: read only that source, no other file. Search a named folder as in the no-source case
  below, but only inside it.
- Named file or folder does not exist (e.g. a typo): tell the user and stop. Do not fall back to the current
  directory or another source.
- Named connector: use only that connector's tools. If it is not installed, not logged in, or a call fails, tell
  the user and stop. Do not fall back to the current directory or another source.
- No source named: search the current directory, subfolders included. Use Grep and Glob with keywords for each
  point and read only the matching passages, not the whole tree. If many files match or the directory is large,
  have the built-in `Explore` subagent search and return verbatim quotes with `file:line`, to keep context small.
  A file Glob finds but Grep cannot read (PDF, docx…): use Read; if Read fails too, list it under "Not covered".
- Record every file or page read and whatever could not be checked (unopenable files, truncated results, skipped
  folders).

### Step 3. Split the points, quote first

- Split the question into points, each asking one thing.
- For each point, before concluding, copy the relevant passages verbatim with their location (`file:line`, or
  page and section in a connector). Find every mention of the point, since two sources may disagree.

### Step 4. Label and write the answer

Read `templates.md`, label each point by its definitions, and write with its answer template. Keep three rules:

- One label per point. Torn between ✅ and ⚠️: choose ⚠️.
- Conflicting sources: ⚠️, quote both, pick neither.
- Outside knowledge never goes in a labeled answer. It may appear only on the separate "Outside the documents
  (unverified)" line under a ❌ or ⚠️ point, and only when truly useful.

## Report

End the answer with:

- Sources read: each file or page.
- Not covered: sources or parts unreadable or skipped, or "none".
