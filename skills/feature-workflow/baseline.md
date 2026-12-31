# Baseline

Read by `/feature-workflow` at the end of B1, when the background run ends, before B4 edits anything, and when a verify
run is recorded. It says which tests were red before the story. Only source of the baseline rules.

## Start

Once, when B1 is confirmed. `Resume` never starts one.
If `DIR/baseline.log` exists, run `## Stop` first: a new start would overwrite the pid of a run that is still going.

- Commands: those of `Build and test commands`, without the `Compile check` and `Batch check` lines.
- Plan mode: run none; after the approval write `Baseline: skipped: plan mode`.
- No command to run: write `Baseline: skipped: no check commands`.

Write `DIR/baseline.md` with `Baseline: running`, then run one Bash command from the repo root with
`run_in_background: true`, each command as one quoted argument, and go on without waiting. The script is
`${CLAUDE_SKILL_DIR}/run-commands.sh`:

```sh
bash "<absolute path to run-commands.sh>" 0 '<command>' '<command>' > "<DIR>/baseline.log" 2>&1
```

Edit no file of the repo and switch no branch while it runs.

A limit of `run-commands.sh`: a daemon in its own session (Gradle) stops the build when its client dies, but the idle
daemon stays.

## Record

When it ends, take the `exit` lines and the failed test names from the log with `grep` or `tail`, never the whole log:

```markdown
Baseline: <running | done | unfinished | skipped: <reason>>
Commit: <HEAD at the start>

| Command | Exit code | Seconds |
|---|---|---|

## Red before the story

- <command> | <test name, or the error line without its line number when the command names no test, once per occurrence>
```

Write `none` under the heading when nothing is red. Leave out a test that an AC of `01-requirements.md` needs green.
Red tests: tell the user at once, in one short message with their names, that they were red before the story and stay
out of scope unless the user asks to fix them. Do not stop and ask nothing.
The user asks to fix one: append `| fix asked` to its line. It then counts as red by this story everywhere below.

## Stop

Still running when B4 starts, or when a cut run is resumed: end it, wait until it is gone, and record it with
`Baseline: unfinished`. Commands that finished keep their rows and red tests.

```sh
pid=$(sed -n '1s/^pid //p' "<DIR>/baseline.log")
case "$(ps -o args= -p "${pid:-0}" 2>/dev/null)" in
  *run-commands.sh*) kill "$pid"; while kill -0 "$pid" 2>/dev/null; do sleep 1; done ;;
esac
```

This ends only what the baseline started. Never use `pkill` or `killall`. An idle build daemon may stay; leave it.
If `git status --porcelain` then shows changes, treat them as a dirty tree per `Fix loop` of `SKILL.md`.

## Read a verify run

For a command that names no test, `Failed tests` holds its error lines; compare them without their line numbers.
The same line more often than on the list is a new failure.

`fw-5-verify` never gets the list: it runs every command and reports each red one. When its run is recorded, compare the
`Failed tests` of each red command with the list, without the `fix asked` lines:

- All of them are on the list: write `red before the story` next to the command. B5, B6, `Fix loop`, B7 and `Resume`
  treat it as having no red command, and no agent gets it to fix.
- Any other failure, or `unknown`: it is a red command as usual.
