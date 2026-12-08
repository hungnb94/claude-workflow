---
name: statusline-setup
description: Installs the plugin's three-line Claude Code status line (model, project, git, context, cost, rate limits) into the user's Claude config and points settings.json at it. Use when the user types /statusline-setup or /workflow:statusline-setup. Do not use to design a custom status line from scratch.
argument-hint: "[claude config dir, default ~/.claude]"
disable-model-invocation: true
---

# Status line setup

Installs [`statusline.sh`](statusline.sh) as the user's Claude Code status line.
It writes to the user's config, so it runs only when the user types the command.

The status line shows:

1. Model and effort, project folder, git branch with staged, modified, untracked, ahead and behind counts,
   worktree, and session name.
2. A context window bar with tokens, session cost, duration, and lines added and removed.
3. 5-hour and 7-day rate limits with their reset time, and prompt cache state.

The project folder comes from `workspace.project_dir`, which stays fixed for the session.
`workspace.current_dir` follows every `cd` of the Bash tool, so a status line built on it
shows a subfolder (for example `.workflows/<slug>`) instead of the project.

## Workflow

1. Check that `jq` is installed (`command -v jq`).
   If it is missing, tell the user to install it (`brew install jq` or the system package) and stop.
2. Pick the config dir: `$ARGUMENTS` if it is not empty, otherwise `~/.claude`.
3. If `<config dir>/settings.json` already has a `statusLine` key, show its current value
   and ask the user whether to replace it. Stop if they say no.
4. Run the installer (do not copy its steps by hand):

   ```bash
   sh "${CLAUDE_SKILL_DIR}/install.sh" "<config dir>"
   ```

   It copies `statusline.sh` to `<config dir>/statusline.sh`,
   backs up an existing script and `settings.json` as `*.bak.<timestamp>`,
   and sets `statusLine` to run the copied script every 30 seconds.
   Every other key in `settings.json` is kept.
5. Preview the result with a sample input:

   ```bash
   echo '{"model":{"display_name":"Opus"},"workspace":{"project_dir":"'"$PWD"'"}}' \
     | "<config dir>/statusline.sh"
   ```

## Report

Tell the user:

- the files written and the backup paths the installer printed;
- the preview output;
- that the new status line appears on the next refresh or a new session;
- how to undo: restore the `settings.json.bak.<timestamp>` backup, or delete the `statusLine` key.

Do not edit other settings, and do not commit or push anything.
