Read by `/feature-workflow` when entering B7. Step 6 of B4 is in `${CLAUDE_SKILL_DIR}/b4-code.md`.

## B7. Evidence

1. Run only when the latest verify (`## Verify after fixes` of `06-review.md` if present, else `05-verify.md`) has no
   red command and its `HEAD` equals `git rev-parse --short HEAD`. Otherwise verify again: into `## Verify after fixes`
   with a new `fw-5-verify` if it exists (red: `Fix loop`, step file `06-review.md`), else do B5 first. Never capture
   evidence on code that has not passed build and test.
2. `UI evidence` comes from `07-evidence.md`, else from `01-requirements.md`; missing means `none`. This step does not
   edit `01-requirements.md`. A request for video or screenshots after B1: write `UI evidence: <video|screenshots>` into
   `07-evidence.md`; if `Run environment` is `not needed`, also ask B1's `Run environment` questions and write the
   answers into `07-evidence.md`. `UI evidence` `none`: spawn no agent, do not ask `UI`, status `no UI` if `UI: none` is
   already recorded, else `no evidence requested`. Otherwise, if `01-requirements.md` has no `UI` field, ask the user
   for the `UI` value in the B1 format and write `UI: <value>` into `07-evidence.md` in its place (reuse one already
   there). `UI` (in `01-requirements.md` or written in this step) is `UI: none`: spawn no agent, status `no UI`. When
   not spawning, write the run into `07-evidence.md` with `HEAD` and that status, and the step ends.
3. Otherwise: spawn a new `fw-7-evidence` (in the plugin: `workflow:fw-7-evidence`); do not use `subagent_type: "fork"`.
   Pass `REQUIREMENTS`, `BASE`, `EVIDENCE_DIR` = `DIR/evidence/`, `EVIDENCE_KIND` = the `UI evidence` value of step 2,
   `UI` if taken in step 2, `DEVICE` = id in the `Device` line B4 wrote, if any (step 4 also copies that line's boot
   time). The main session captures nothing and only copies the agent's result. `error dirty working tree`: list the
   changes, suggest stash or drop (no commit), new agent once clean. `error no UI`: ask `UI`, redo step 2. Other errors:
   retry once with a new agent; still failing, write it into `07-evidence.md`, stop, tell the user.
4. Write the run into `07-evidence.md`: `HEAD`, `RUN_DIR` the agent returned, the status copied as is (`video: <file>`,
   `screenshots only: <reason>` or `unchecked: <reason>`), the files and the agent's `Timing` line. Drop files not
   inside this run's `RUN_DIR` (check with `ls`); none left: write `unchecked: no evidence file`. `unchecked` does not
   block and opens no fix round, it only changes the final report. The B7 status goes only into `07-evidence.md` and the
   final report, never into `01-requirements.md`; that file does not change after B1, except the `In-place fix agreed`
   line of step 6 of B4 (also when asked in B6, `Resume` or `Fix loop`), the `Expectation change agreed` line of
   `test-expectation-change.md` and the `Auto-decided by brainstorm` line of `blocker-decision.md`.
