Read by `/feature-workflow` when entering B5.

## B5. Verify

The full build and tests run only in this step, after B4: once, plus a rerun after the B6 fix round and each `Fix loop`
round. B4, steps 1-3 of B6 and the code agent do not run them; the verify after B6 fixes reuses steps 1-2.
The baseline and the `Batch check` do not replace it.
Comment check hits do not turn B5 red and open no `Fix loop`.

1. In the same message as the reviewer of step 1 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`; both only read the same
   `HEAD`, so neither waits for the other), spawn a new `fw-5-verify` (in the plugin: `workflow:fw-5-verify`); do not use
   `subagent_type: "fork"`. Pass `REQUIREMENTS` (absolute path to `01-requirements.md`), `CHECKS` (the commands in
   `Build and test commands`, except its `Compile check` and `Batch check` lines, or `none`), `BASE` and `COMMENT_CHECK`
   (`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`). The main session runs no check
   command itself and only copies what the agent returns. Trimming by `Story size`: `story-size.md`.
2. Record the run in `05-verify.md` as soon as the agent returns: `HEAD`, each command, exit code, output summary
   line, `Failed tests` and error lines of red commands, and the comment check result (exit code, hit count, hit lines). On
   `no check commands`, the final report says nothing ran.
   Then write `Status: done`, green or red: the step is the run, not its result.
   A red command: read it per `## Read a verify run` of `${CLAUDE_SKILL_DIR}/baseline.md`.
3. A red command: do not report done and spawn no fix agent here. Step 3 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`)
   fixes it together with the findings, in one round, once both agents have returned. An agent `error`: handle it as in
   `Fix loop` before that round.
