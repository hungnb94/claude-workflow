Part of skill `feature-workflow`. B1 to B7 are sections of `SKILL.md` in the same folder.

## Changing an existing test expectation

Rules for any proposal to change an assertion or expected value of an existing test, or the production behavior that
test checks:

1. Trace history with `git log -S '<main code or literal>'` and/or `git log -L <range>:<file>`, on the tested code and
   the test; `fw-0-blocker` runs it (`## Blocker decisions` of `blocker-decision.md`), the main session does not.
2. A `failed existing test needs a new expectation` line from the code agent: do not ask the user yet, follow
   `## Blocker decisions` of `blocker-decision.md` with the history of step 1.
3. The question to the user quotes the commits found (hash + subject) and says whether the current behavior was
   deliberate; with no commit, write "no related commit found".
4. History shows it was deliberate: default to keeping it, unless the story says otherwise.
5. The user agrees to change the expectation: write `Expectation change agreed: <test>` into `Decisions` of
   `01-requirements.md`, then hand back as in step 3 of `## Blocker decisions` of `blocker-decision.md`.
