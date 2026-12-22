# Ticket folder

Tickets live outside the repo, all projects in one place:

- `ROOT` = `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.workflows/`.
- `PROJECT` = `<owner>/<repo>` from `git remote get-url origin`, without host and `.git`; supports
  `git@host:owner/repo.git` and `https://host/owner/repo.git`. Without `origin`: `local/<repo root folder name>`.
- `DIR` = `<ROOT><PROJECT>/<SLUG>/`, always an absolute path.

## Moving an old ticket

`DIR` has no files but `<repo root>/.workflows/<SLUG>/` (the old location) does: ask the user whether to move them to
`DIR`. Before asking: if the old location has step files but its `01-requirements.md` is missing or has no
`## Applied standards` heading line, do not ask or move; stop as in step 1 of `## Resume` of
[`resume.md`](resume.md). Never move on your own and never read both places; if the user declines, go on with `DIR` empty (a new ticket
in `DIR`) without reading the old location.
