# Claude Workflow

[![CI](https://github.com/hungnb94/claude-workflow/actions/workflows/ci.yml/badge.svg)](https://github.com/hungnb94/claude-workflow/actions/workflows/ci.yml)

A Claude Code plugin (`workflow`) with a seven-step feature workflow that agrees the requirements before code,
scores options before choosing one, keeps every commit green, and reviews with an agent that never saw the plan.
It also ships platform standards for Android, Kotlin Multiplatform, and Rust, twelve smaller skills for everyday work
(issues, PRs, commits, research, learning, status line), desktop notifications, and a Kotlin formatting hook.

## Installation

```bash
# From the marketplace (recommended)
claude plugin marketplace add hungnb94/claude-workflow
claude plugin install workflow@claude-workflow

# Local development: load the plugin from this folder
claude --plugin-dir .

# Checks that CI runs
claude plugin validate --strict .
python3 scripts/verify-integrity.py
python3 scripts/verify-standards.py
python3 -m unittest discover tests
shellcheck -s sh hooks/*.sh
shellcheck -s sh skills/statusline-setup/install.sh
shellcheck -s sh skills/solution-brainstorm/comment-*.sh
shellcheck -s bash skills/statusline-setup/statusline.sh
npx -y markdownlint-cli -c .markdownlint.json "**/*.md" --ignore ".workflows/**" --ignore "node_modules/**"
```

## Skills

Run a skill with `/<name>`; the plugin-namespaced form `/workflow:<name>` also works.
Skills marked *manual* run only when you type the command;
the others can also be loaded by the model when the request fits.

| Skill | What it does |
|---|---|
| [`/feature-workflow`](skills/feature-workflow/SKILL.md) | Takes one story from requirements to reviewed, verified local commits in seven steps (see below). |
| [`/requirements-interview`](skills/requirements-interview/SKILL.md) | Grills you with plain question cards, following each answer down the decision tree and closing eight required branches (performance, edge cases, errors, permissions, old data, ...), until the requirements and measurable acceptance criteria are agreed. Looks up the code itself and shows what it found so you can correct it. Run alone, `yes` confirms the summary and always goes on to `/solution-brainstorm`; `/feature-workflow` B1 runs it in caller mode. Never edits code itself. |
| [`/solution-brainstorm`](skills/solution-brainstorm/SKILL.md) | Reads the codebase, lists 18 options itself, working through two knowledge lenses, narrows them to 9, shows only those, scores them on a fixed rubric, details the top 5, and asks you to choose. Run alone, it ends with one choice of option and next step: `yes` takes the recommended option and says what happens next, or pick another (implement directly, `/feature-workflow`, `/requirements-interview`, or brainstorm again); direct implementation commits with `atomic-commit` and then runs the build and tests. It edits nothing until you pick. |
| [`/android-standards`](skills/android-standards/SKILL.md) | Android and Kotlin standards (coroutines, Flow, Clean Architecture, MVVM, Hilt, Compose, performance, readable structure, testing, Java to Kotlin migration). Loaded on its own when an Android project is detected. |
| [`/kmp-standards`](skills/kmp-standards/SKILL.md) | Kotlin Multiplatform standards (source sets, expect/actual, Gradle, cross-target coroutines, performance, readable structure). Loaded on its own when a KMP project is detected. |
| [`/rust-standards`](skills/rust-standards/SKILL.md) | Rust standards (ownership, errors, API design, parallelism, tests, Cargo, performance, async, unsafe and FFI). Loaded on its own when a Rust project is detected. |
| [`/legacy-refactoring`](skills/legacy-refactoring/SKILL.md) | Rules for changing untested or legacy code (characterization tests, Boy Scout rule, Sprout/Wrap, seams, cost ladder, SRP and owner scope checks, Mikado). Loaded on its own when a task touches legacy code; `/solution-brainstorm` and `/feature-workflow` read it. |
| [`/mikado-method`](skills/mikado-method/SKILL.md) | Fits a feature part or refactor into tangled code: you approve one goal, then it tries the change, records what broke in a graph outside the repo, undoes the attempt, and commits prerequisites leaf by leaf on a local branch until the goal works or it stops making progress. Resumes in a new session. |
| [`/issue-writing`](skills/issue-writing/SKILL.md) | Drafts or improves a Jira or GitHub story, bug, task, or spike from templates; marks missing data as TBD. Drafts text only. |
| [`/pr-explainer`](skills/pr-explainer/SKILL.md) | Explains a PR twice from the same facts: a plain-language metaphor version and a technical one with root cause, fix, and checks that ran. Output in English. |
| [`/atomic-commit`](skills/atomic-commit/SKILL.md) | Splits uncommitted changes into atomic Conventional Commits, shows a plan first, and never pushes. |
| [`/jira-lookup`](skills/jira-lookup/SKILL.md) | Reads a Jira item, its links, and comments with `acli` before you start; read-only unless you ask. |
| [`/agent-authoring`](skills/agent-authoring/SKILL.md) | Best practices for skills, hooks, slash commands, subagents, and CLAUDE.md or AGENTS.md. |
| [`/distill-expertise`](skills/distill-expertise/SKILL.md) | *Manual.* Distills proven knowledge on a topic: searches the web for 10-12 candidates, keeps 6 teachers from at least 3 schools whose students also succeeded, and writes a sourced reference to `docs/research/`. |
| [`/learning-coach`](skills/learning-coach/SKILL.md) | *Manual.* Teaches one concept through examples, metaphors, exercises, and a graded teach-back. |
| [`/grounded-answer`](skills/grounded-answer/SKILL.md) | *Manual.* Answers only from the files, folder, or connector you name, labeling each point answered, uncertain, or unknown with a quote. |
| [`/update-standards`](skills/update-standards/SKILL.md) | *Manual.* Updates the rules of one standards skill on one topic from current sources (a source threshold across several organizations, or an official deprecation notice) and leaves a local branch with one commit per change and a PR description. Never pushes and does not bump the version; the caller does. |
| [`/report-bug`](skills/report-bug/SKILL.md) | *Manual.* Turns a failure of one of this plugin's skills, agents, or hooks into an issue on this repository: redacts project data, looks for duplicates, shows the exact public text, and posts it with `gh` only after you say yes. |
| [`/statusline-setup`](skills/statusline-setup/SKILL.md) | *Manual.* Installs a three-line status line (model, project, git, context, cost, rate limits) into `~/.claude` and points `settings.json` at it, backing up what it replaces. The project name comes from `workspace.project_dir`, so a `cd` in the Bash tool does not change it. |

## Feature Workflow

```bash
/feature-workflow "<story description, Jira key, or .md path>"
```

It first classifies what you want back by intent
([`deliverable-routing.md`](skills/feature-workflow/deliverable-routing.md)): only a code change runs the
steps; a ticket, doc, answer, or review goes to its own route with no branch and no commit.
For a code change, B1 also sets a story size
([`story-size.md`](skills/feature-workflow/story-size.md)) and lists the steps it will run, with any cut steps, in
a `Planned steps` line you confirm: a small story runs fewer subagents, while code (B4), build/test (B5) and review (B6)
always run when code changes. A resumed run treats a step recorded as `skipped: <reason>` as done.

Started in plan mode ([`plan-mode.md`](skills/feature-workflow/plan-mode.md)), the workflow runs B1-B3 inside the
plan file with no branch and no write to the ticket folder, then stops at `ExitPlanMode`. Once you approve, it writes
the three step files to the ticket folder and goes on with B4.

The workflow asks you questions in B1 and waits for you to confirm the requirements, and, after B2, which
solution to plan. B3-B7 then run on their own. Turn on auto pilot with `auto pilot` (or the token `auto`) in the
`/feature-workflow` args to skip the B2 question; B3 then picks the option by rule:

1. **B1 Requirements**: runs [`/requirements-interview`](skills/requirements-interview/SKILL.md) in caller mode,
   which interviews you in plain words with question cards
   ([`questions.md`](skills/requirements-interview/questions.md)), looks up the code itself, and keeps asking
   until no decision is open, every required branch is closed, and the acceptance criteria are measurable. It also
   records whether the story has UI and whether you asked for a video or screenshots (default: none). Requirements
   already agreed in a standalone `/requirements-interview` run, passed on by the brainstorm, skip the interview
   ([`agreed-requirements.md`](skills/feature-workflow/agreed-requirements.md)): B1 only adds and confirms its own
   fields.
   Once you confirm, outside plan mode, when the repo has check commands, it runs them once in the background
   ([`baseline.md`](skills/feature-workflow/baseline.md)) and tells you which tests were red before the story.
   It also records a `Batch check`: the repo's command for chosen test files and its fast lint, or `none`.
   A solution already chosen in a standalone `/solution-brainstorm` run
   ([`chosen-solution.md`](skills/feature-workflow/chosen-solution.md)) keeps B1 and skips the brainstorm in B2.
2. **B2 Solution**: runs Solution Brainstorm in caller mode and passes the story size. In caller mode it writes the
   options itself at every size, and a small story runs the lighter `small` profile
   (one lens, no web). Then it stops, shows the options and the recommendation, and
   waits for your pick (recorded as `User's pick: ...` in `02-solution.md`); with auto pilot it does not stop.
3. **B3 Plan**: a fresh `fw-3-plan` picks the option and writes the step table in `03-plan.md`, and B3 ends there.
   No agent reviews the plan: B6 reviews the diff against the acceptance criteria.
4. **B4 Code**: one fresh `fw-4-implement` codes the step table test first,
   one commit per row (1 batch for a small or medium story; for a large one, 1 batch per 18 rows, rounded up, at most 3;
   batches run one after another). It runs no test, build, or lint per row.
   After the last row it runs one batch check, as B1 recorded it: the changed test files and the repo's fast lint,
   limited to 5 minutes. It fixes its own reds in at most 2 rounds; a check still red goes once to a new agent on Opus
   when a later batch exists. Without a recorded batch check, the tests it writes first run in B5.
   Before each code commit it runs the `Compile check` that B1 recorded, the repo's fastest compile or type check,
   so it does not check signatures and imports by reading; a slow one (over 20 seconds) runs once per batch.
   It runs only the project's benchmark, when the requirements name one and an optimization makes code harder to read
   ([`performance-policy.md`](skills/solution-brainstorm/performance-policy.md)).
   No diff check runs here: the B6 reviewer reads the whole `BASE..HEAD`.
5. **B5 Verify**: a fresh `fw-5-verify` runs every build and test command once, at the same time as the B6 review.
   Red commands and findings go to one `fw-4-implement` in one fix round, which reruns only the red test files and runs
   the batch check after the findings;
   commands still red after it get at most 2 more fix rounds;
   a red test that existed before the story goes through the blocker flow before its expectation changes;
   one the baseline already found red is reported as `red before the story` and not sent to a fix round.
   It also runs `comment-check.sh` once per run; its hits go to `05-verify.md` and the final report
   but never turn B5 red.
6. **B6 Review + fix**: a blind `fw-6-review` checks the diff, taking the added comment lines from `comment-check.sh`;
   a deleted, skipped or loosened test is a Blocker and a file outside the requirements is a Major;
   each finding carries checkable evidence (file:line and the input or scenario that fails, or `missing evidence`)
   and is labeled `clear fix` (fixed automatically) or `intent change` (changes the requirements, so the user chooses
   through the blocker flow). There is no separate finding check: one fresh `fw-4-implement` fixes the findings,
   and may reject a wrong one with `not fixed` and file:line evidence instead of fixing it.
   Rejected findings and findings without evidence are listed in the final report.
   Fixes of a red B5 command get a second review once verify is green; other fix commits are not reviewed again.
   A fresh `fw-5-verify` runs again, its runs go to `## Verify after fixes` of `06-review.md`, and the final report
   lists the others as `not reviewed: <Fix base>..HEAD` for you to read before push.
7. **B7 Evidence**: only on a green latest verify (B5, or the verify after the B6 fixes) at the current
   `HEAD`, only when you asked for a video or screenshots
   and the story has UI, a fresh `fw-7-evidence` records them for the changed UI.
   A story with no UI is recorded as `no UI`; any other run records
   `no evidence requested` and no emulator is booted early.
   It grades no acceptance criterion.

Principles:

- **State lives in files**: each step writes one file to
  `${CLAUDE_CONFIG_DIR:-~/.claude}/.workflows/<owner>/<repo>/<slug>/` (`<owner>/<repo>` from the `origin`
  remote, or `local/<repo folder>` without one): `01-requirements.md` to `07-evidence.md`, and the next
  step starts only from that file.
  Run `/feature-workflow <slug>` in a fresh session to resume
  ([`resume.md`](skills/feature-workflow/resume.md)). A run made by an older plugin version (its
  `01-requirements.md` has no `## Applied standards` heading) is not resumed: start again with a new slug.
  Agent renames (#152): `fw-6-verify` is now `fw-5-verify` and `fw-5-review` is now `fw-6-review`.
- **Time target**: from your pick in B2 to the final report, the run aims at 30 minutes, or 45 when the plan's estimated
  size does not fit in 30. It records the time of each step, says so as soon as it expects to be late, and drops no
  check to catch up ([`run-time.md`](skills/feature-workflow/run-time.md)).
- **Blind reviewer**: `fw-6-review` sees the requirements, the standards, and the diff, not the plan;
  it has no Edit or Write tool and runs no build or test command (B5 checks those).
- **One writer at a time**: only `fw-4-implement` writes code, one fresh agent at a time;
  the main session writes the workflow files.
- **Blockers go to an agent**: when a code agent returns a `failed` line that needs a decision, a fresh
  `fw-0-blocker` traces the git history, runs Solution Brainstorm in caller mode, and writes `blocker-<n>.md`.
- **Fresh verify and evidence agents**: B5, B6 (verify after fixes) and B7 each run in a new context,
  so a passing result is never the implementer's own claim.
- Commits stay local on `feature/<slug>`; nothing is pushed.

The full rules, stop conditions, and file formats live in [`skills/feature-workflow/SKILL.md`](skills/feature-workflow/SKILL.md).
When the implementer is blocked, the main session follows
[`blocker-decision.md`](skills/feature-workflow/blocker-decision.md) and
[`test-expectation-change.md`](skills/feature-workflow/test-expectation-change.md).
The bodies of B4 to B7 live in their own files: [`b4-code.md`](skills/feature-workflow/b4-code.md),
[`b5-verify.md`](skills/feature-workflow/b5-verify.md),
[`b6-review.md`](skills/feature-workflow/b6-review.md),
[`b7-evidence.md`](skills/feature-workflow/b7-evidence.md).

## Long-term first

Feature Workflow and Solution Brainstorm prefer the durable option that follows the standards
over one that copies whatever the repo already does:

- **Source priority**: written project rules (CLAUDE.md, AGENTS.md, docs/adr),
  then platform standards, then general best practice;
  a pattern found only in code comes last ([`standards-lookup.md`](skills/solution-brainstorm/standards-lookup.md)).
- **Weighted score**: Extensibility, Performance, and Maintainability count double,
  for a weighted total out of 50 ([`## Weights` in `templates.md`](skills/solution-brainstorm/templates.md));
  a tie goes to the faster option, and an option that scores below 3 on Performance is never recommended.
  B3 picks among options that score at least 4 on Extensibility and Maintainability and at least 3 on Performance.
- **Touched legacy code**: characterization tests first, then a separate `refactor` commit,
  using the cost ladder in [`legacy-refactoring`](skills/legacy-refactoring/SKILL.md).
  Untouched files are listed as follow-up work, not migrated.
- **Replaced code paths**: a replaced path, including tests that only check it, is deleted in the same commit
  when grep finds no reference ([`legacy-refactoring`](skills/legacy-refactoring/SKILL.md));
  outdated patterns outside the item go to follow-up work tagged `[outdated]`,
  and the final report drafts `cleanup-issue.md`.

## Usage

Each skill takes its input as an argument, for example:

```bash
/solution-brainstorm "<the task or problem to solve>"
/pr-explainer "<PR number or URL>"
/jira-lookup PROJ-123
/grounded-answer docs/ "<question>"
```

Platform standards are detected from [`platforms.md`](skills/solution-brainstorm/platforms.md).
To support a new platform, add a standards skill and point its **Standards** line in `platforms.md` to it.

## Hooks

**Desktop notifications** (macOS and Linux, on by default):
[`hooks/notify.sh`](hooks/notify.sh) alerts you when Claude finishes, asks a question, or needs permission.
Turn it off with `export CLAUDE_WORKFLOW_NOTIFY=0`.
On macOS it uses `terminal-notifier` when installed (clicking an alert returns to the Terminal.app or iTerm2 tab),
otherwise `osascript`; on Linux, `notify-send`.
`jq` is optional and adds the question text to the alert.

**Kotlin formatting** (on by default): after Claude edits a `.kt` file,
[`hooks/ktdelta-format.sh`](hooks/ktdelta-format.sh) formats it with [ktdelta](https://github.com/hungnb94/ktdelta),
which follows the ktlint 1.8.0 standard and your `.editorconfig` without ktlint or a JVM. Install it once:

```bash
curl -fsSL https://github.com/hungnb94/ktdelta/releases/latest/download/install.sh | sh
```

- Only the lines changed since `HEAD` are formatted; a file git does not track yet is formatted whole.
- A syntax error is sent back to Claude and the file stays as it is.
- `.kts` files and files outside a git repo are left alone,
  and violations ktdelta cannot fix, such as wildcard imports, are not reported.
- Without ktdelta nothing is formatted, and you are reminded to install it once per session.

Turn it off with `CLAUDE_WORKFLOW_KTDELTA=off` (or `0`); any other value keeps it on.
`CLAUDE_WORKFLOW_KTLINT=off` from the earlier ktlint hook still turns it off; its `file` mode is gone.
Set it in the `env` of `<project>/.claude/settings.json` and commit that file, so the whole team gets the same setting:

```json
{ "env": { "CLAUDE_WORKFLOW_KTDELTA": "off" } }
```

When the variable is set in several places, the first one wins: managed settings, `--settings`,
`<project>/.claude/settings.local.json`, `<project>/.claude/settings.json`, `~/.claude/settings.json`,
then `export` in the shell that starts Claude Code.

## Subagents

| Subagent | Used by | Model | Tools | Job |
|---|---|---|---|---|
| [`fw-0-blocker`](agents/fw-0-blocker.md) | B3-B6 | Opus | Read, Grep, Glob, Bash, Write, Skill | Traces git history of a blocked item or an `intent change` finding, runs Solution Brainstorm in caller mode, writes `blocker-<n>.md`, and returns the recommendation and whether it clears the auto-decide margin |
| [`fw-3-plan`](agents/fw-3-plan.md) | B3 | Opus | Read, Grep, Glob, Write | Picks the option by the maintainability rule and writes `03-plan.md` with the step table |
| [`fw-4-implement`](agents/fw-4-implement.md) | B4, B5, B6 | Inherit | Read, Edit, Write, Bash, Grep, Glob | Codes a numbered list of items (step rows, review findings, or failed checks) test first and commits each without running tests in between; runs one batch check after the last row or finding; for a failed check it reruns only the red test files |
| [`fw-5-verify`](agents/fw-5-verify.md) | B5, B6 | Sonnet | Read, Bash | Runs every build and test command and `comment-check.sh` once without writing files |
| [`fw-6-review`](agents/fw-6-review.md) | B6 | Opus | Read, Grep, Glob, Bash | Reviews the diff against requirements and standards without the plan; reports Blocker/Major/Minor, each with file:line, the failing scenario, and `clear fix` or `intent change` |
| [`fw-7-evidence`](agents/fw-7-evidence.md) | B7 | Inherit | Read, Bash, Grep, Glob, Write | Records a video or screenshots of the changed UI into the ticket folder's `evidence/`; builds the app variants it records in parallel worktrees; runs no tests |

## Project layout

```text
.claude-plugin/   plugin.json and marketplace.json (versions must match)
agents/           subagents listed above
hooks/            hooks.json, notify.sh, focus-terminal.sh, ktdelta-format.sh
skills/           one folder per skill; solution-brainstorm/ also holds the shared
                  platforms.md, standards-lookup.md, comment-policy.md, performance-policy.md,
                  and comment-check.sh with its comment-added-lines.sh and comment-classify.sh
                  statusline-setup/ also holds statusline.sh and install.sh
                  legacy-refactoring/ holds the shared legacy rules: SKILL.md, techniques.md, references.md
scripts/          bump-version.py, verify-integrity.py
tests/            unit tests for the scripts and hooks
```

## Weekly standards update

[`update-standards.yml`](.github/workflows/update-standards.yml) runs `/update-standards` for one skill every Monday
(`15 2 * * 1`, 09:15 in Vietnam) and opens a PR for a person to review.
The skill is the ISO week number modulo the skills that have a `references.md`, so a new standards skill joins the
rotation with no change to the workflow. Run it by hand from the Actions tab with `workflow_dispatch`;
the optional inputs `skill` and `topic` (a slug of `[a-z0-9-]`) override the weekly pick.

The work is split in two jobs:

- **`run`** has read-only permissions and runs the model with a short tool allowlist.
  The model reads web pages, which cannot be trusted, so this job holds no GitHub App credentials.
  Its commits leave as a git bundle and a PR body in a one-day artifact.
- **`publish`** starts from a clean checkout of the base commit and never runs a model.
  It checks that only `skills/**` changed, bumps the minor version once, verifies the release commit,
  then mints the GitHub App token, pushes the branch, and opens the PR.
  The token lives only here, so a prompt injection in the first job cannot reach it.

Set these in the repository settings; never commit their values:

| Name | Kind | Value |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | secret | Token from `claude setup-token`; expires after 1 year and uses the quota of the person who made it |
| `UPDATE_STANDARDS_APP_ID` | variable | Client ID of your GitHub App (`create-github-app-token` takes a client ID) |
| `UPDATE_STANDARDS_APP_PRIVATE_KEY` | secret | Private key of that App |

The App needs the repository permissions `Contents: write` and `Pull requests: write`, and nothing more.
The PR is opened by the App so that the CI workflows run on it. The workflow never merges or approves a PR;
a person reviews every one. When the OAuth token expires, the `run` job fails; make a new token and replace the secret.

## Releases

Each PR bumps its own version; merging to `main` only tags and releases it.

```bash
git fetch --tags
python3 scripts/bump-version.py --pr-title "feat: add new skill"      # suggest a bump
python3 scripts/bump-version.py --bump-type minor --write-manifests  # write plugin.json and marketplace.json
```

- **Suggested bump** (Conventional Commits): `!` or `BREAKING CHANGE:` is major, `feat` is minor,
  `fix`/`perf`/`refactor`/`revert` is patch, other types need no release; the `skip-release` label skips it.
- **PR version gate**: [`version-check.yml`](.github/workflows/version-check.yml) runs `bump-version.py --check`
  and fails when the manifests differ, the version skips or goes backward, or a releasable PR is not bumped.
- **Release pipeline**: [`release.yml`](.github/workflows/release.yml) runs on every push to `main`;
  if tag `v$VERSION` is new, it runs `verify-integrity.py --check-tag`, tags the commit, and publishes a GitHub Release.

## License

This project is licensed under the MIT License.
