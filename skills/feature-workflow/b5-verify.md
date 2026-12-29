Read by `/feature-workflow` when entering B5.

## B5. Verify

Build and tests run only in this step, after B4: once, plus a rerun after each B5 fix. B4, steps 1-3 of B6 and the
code agent do not run them; the verify after B6 fixes reuses steps 1-2.
Comment check hits do not turn B5 red and open no `Fix loop`.

1. Spawn a new `fw-5-verify` (in the plugin: `workflow:fw-5-verify`); do not use
   `subagent_type: "fork"`. Pass `REQUIREMENTS` (absolute path to `01-requirements.md`), `CHECKS` (the commands in
   `Build and test commands`, except its `Compile check` line, or `none`), `BASE` and `COMMENT_CHECK`
   (`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`). The main session runs no check
   command itself and only copies what the agent returns. Trimming by `Story size`: `story-size.md`.
2. Record the run in `05-verify.md` as soon as the agent returns: `HEAD`, each command, exit code, output summary
   line, error lines of red commands, and the comment check result (exit code, hit count, hit lines). On
   `no check commands`, the final report says nothing ran.
3. A red command: do not go to B6, do not report done. Fix per `Fix loop` with step file `05-verify.md`, first line
   `KIND: verify`, `STEP` = the red commands (with exit code and error lines); an agent `error` is handled there too.
