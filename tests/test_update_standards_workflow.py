#!/usr/bin/env python3
"""
Static tests for .github/workflows/update-standards.yml.
The unittest job of CI has no PyYAML, so these read the text of the workflow.
"""

import re
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT_DIR / "skills" / "update-standards" / "templates.md"
WORKFLOW = ROOT_DIR / ".github" / "workflows" / "update-standards.yml"


def workflow_text():
    return WORKFLOW.read_text(encoding="utf-8")


def job_text(name):
    match = re.search(rf"^  {name}:\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)", workflow_text(), re.S | re.M)
    if not match:
        raise AssertionError(f"job '{name}' not found")
    return match.group(1)


def steps(job):
    parts = re.split(r"^      - ", job, flags=re.M)
    return ["      - " + part for part in parts[1:]]


def step_with_id(job, step_id):
    for step in steps(job):
        if re.search(rf"^        id: {step_id}$", step, re.M):
            return step
    raise AssertionError(f"step '{step_id}' not found")


def run_lines(text):
    lines = text.splitlines()
    result = []
    for index, line in enumerate(lines):
        match = re.match(r"^(\s*)(?:- )?run: (.*)$", line)
        if not match:
            continue
        if match.group(2).strip() not in ("|", ">", "|-", ">-"):
            result.append(match.group(2))
            continue
        indent = len(match.group(1))
        for body in lines[index + 1:]:
            if body.strip() and len(body) - len(body.lstrip()) <= indent:
                break
            result.append(body)
    return result


class TestWorkflowFrame(unittest.TestCase):

    def test_header_comment_comes_before_the_triggers(self):
        head = workflow_text().split("\non:\n")[0]
        self.assertGreaterEqual(len([line for line in head.splitlines() if line.startswith("#")]), 3)

    def test_runs_weekly_on_monday_and_by_hand_with_skill_and_topic(self):
        text = workflow_text()
        self.assertRegex(text, r"schedule:\n\s+- cron: '15 2 \* \* 1'")
        dispatch = re.search(r"^  workflow_dispatch:\n((?:    .*\n)+)", text, re.M).group(1)
        self.assertRegex(dispatch, re.compile(r"^      skill:$", re.M))
        self.assertRegex(dispatch, re.compile(r"^      topic:$", re.M))

    def test_only_one_permissions_block_and_it_is_read_only(self):
        text = workflow_text()
        self.assertEqual(len(re.findall(r"^\s*permissions:", text, re.M)), 1)
        self.assertRegex(text, re.compile(r"^permissions:\n  contents: read$", re.M))

    def test_runs_one_at_a_time_without_cancelling(self):
        self.assertRegex(workflow_text(), r"concurrency:\n  group: update-standards\n  cancel-in-progress: false")

    def test_no_pull_request_target(self):
        self.assertNotIn("pull_request_target", workflow_text())

    def test_every_action_is_pinned_to_a_full_sha_with_a_version_comment(self):
        uses = re.findall(r"^\s*(?:- )?uses: (\S+)(.*)$", workflow_text(), re.M)
        self.assertTrue(uses)
        for ref, rest in uses:
            self.assertRegex(ref, r"@[0-9a-f]{40}$", ref)
            self.assertRegex(rest, r"^ # v\d", ref)

    def test_nothing_merges_or_approves(self):
        self.assertIsNone(re.search(r"merge|approve", workflow_text(), re.I))

    def test_no_run_line_interpolates_an_expression(self):
        for line in run_lines(workflow_text()):
            self.assertNotIn("${{", line)


class TestRunJobBeforeClaude(unittest.TestCase):

    def test_run_job_is_limited_to_30_minutes_and_exports_base_and_skill(self):
        job = job_text("run")
        self.assertIn("timeout-minutes: 30", job)
        self.assertIn("base: ${{ steps.base.outputs.sha }}", job)
        self.assertIn("skill: ${{ steps.pick.outputs.skill }}", job)

    def test_checkout_has_full_history_and_keeps_no_credentials(self):
        checkout = steps(job_text("run"))[0]
        self.assertIn("actions/checkout@", checkout)
        self.assertIn("fetch-depth: 0", checkout)
        self.assertIn("persist-credentials: false", checkout)

    def test_base_is_recorded_before_the_pick_step(self):
        job = job_text("run")
        self.assertLess(job.index("id: base"), job.index("id: pick"))
        self.assertIn("git rev-parse HEAD", step_with_id(job, "base"))

    def test_pick_reads_the_inputs_through_env(self):
        pick = step_with_id(job_text("run"), "pick")
        self.assertIn("SKILL: ${{ inputs.skill }}", pick)
        self.assertIn("TOPIC: ${{ inputs.topic }}", pick)
        self.assertIn("python3 scripts/standards_week.py pick", pick)
        self.assertIn('>> "$GITHUB_OUTPUT"', pick)

    def test_git_identity_is_set_before_any_model_step(self):
        job = job_text("run")
        self.assertIn('git config user.name "github-actions[bot]"', job)
        self.assertIn("41898282+github-actions[bot]@users.noreply.github.com", job)

    def test_run_job_does_not_name_the_app_credentials(self):
        self.assertNotIn("UPDATE_STANDARDS_APP", job_text("run"))


def claude_step():
    for step in steps(job_text("run")):
        if "anthropics/claude-code-action@" in step:
            return step
    raise AssertionError("claude-code-action step not found")


def tool_list(flag):
    match = re.search(rf'{flag} "([^"]*)"', claude_step())
    if not match:
        raise AssertionError(f"{flag} not found")
    return match.group(1).split(",")


def template_number(name):
    for line in TEMPLATES.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] == name and cells[1].isdigit():
            return int(cells[1])
    raise AssertionError(f"'{name}' not in templates.md")


class TestClaudeStep(unittest.TestCase):

    def test_pick_runs_before_the_model(self):
        job = job_text("run")
        self.assertLess(job.index("id: pick"), job.index("anthropics/claude-code-action@"))

    def test_login_is_the_subscription_token_only(self):
        step = claude_step()
        self.assertIn("claude_code_oauth_token: ${{ secrets.CLAUDE_CODE_OAUTH_TOKEN }}", step)
        self.assertNotIn("anthropic_api_key", step)

    def test_action_gets_only_the_read_only_workflow_token(self):
        self.assertIn("github_token: ${{ github.token }}", claude_step())

    def test_prompt_calls_the_skill_with_the_picked_values(self):
        self.assertIn(
            "prompt: /workflow:update-standards ${{ steps.pick.outputs.skill }} ${{ steps.pick.outputs.topic }}",
            claude_step(),
        )

    def test_limits_match_templates(self):
        step = claude_step()
        self.assertIn(f"--max-turns {template_number('Suggested max turns')}", step)
        self.assertIn(f"--max-budget-usd {template_number('Suggested max budget USD')}", step)

    def test_plugin_comes_from_the_marketplace_not_from_the_workspace(self):
        step = claude_step()
        self.assertIn("plugin_marketplaces: https://github.com/${{ github.repository }}.git", step)
        self.assertIn("plugins: workflow@claude-workflow", step)
        self.assertNotIn("--plugin-dir", step)

    def test_allowlist_has_no_bare_file_tool(self):
        allowed = tool_list("--allowedTools")
        for bare in ("Read", "Edit", "Write", "Bash"):
            self.assertNotIn(bare, allowed)

    def test_allowlist_writes_only_skills_and_the_pr_body_folder(self):
        allowed = tool_list("--allowedTools")
        self.assertIn("Edit(./skills/**)", allowed)
        self.assertIn("Edit(./.update-standards/**)", allowed)
        self.assertIn("Read(./**)", allowed)
        self.assertEqual([rule for rule in allowed if rule.startswith("Write(")], [])

    def test_allowlist_leaves_out_git_commands_that_can_write_files_or_config(self):
        joined = ",".join(tool_list("--allowedTools"))
        for command in ("git diff", "git log", "git config", "git push", "git fetch"):
            self.assertNotIn(f"Bash({command}", joined)

    def test_deny_blocks_proc_and_every_code_folder_for_both_edit_and_write(self):
        denied = tool_list("--disallowedTools")
        self.assertIn("Read(//proc/**)", denied)
        for folder in ("scripts", ".github", "tests", ".claude"):
            for tool in ("Edit", "Write"):
                self.assertIn(f"{tool}(./{folder}/**)", denied)

    def test_deny_blocks_network_and_push_commands(self):
        denied = tool_list("--disallowedTools")
        for rule in ("Bash(git push:*)", "Bash(gh:*)", "Bash(curl:*)"):
            self.assertIn(rule, denied)


class TestBundleStep(unittest.TestCase):

    def test_bundle_runs_after_the_model_and_upload_after_bundle(self):
        job = job_text("run")
        self.assertLess(job.index("anthropics/claude-code-action@"), job.index("id: bundle"))
        self.assertLess(job.index("id: bundle"), job.index("actions/upload-artifact@"))

    def test_job_exports_has_commits(self):
        self.assertIn("has_commits: ${{ steps.bundle.outputs.has_commits }}", job_text("run"))

    def test_bundle_counts_commits_since_base_and_bundles_only_that_range(self):
        bundle = step_with_id(job_text("run"), "bundle")
        self.assertIn("BASE: ${{ steps.base.outputs.sha }}", bundle)
        self.assertIn('git rev-list --count "$BASE..HEAD"', bundle)
        self.assertIn('"^$BASE"', bundle)
        self.assertIn("has_commits=true", bundle)
        self.assertIn("has_commits=false", bundle)

    def test_bundle_ignores_hooks_and_fsmonitor(self):
        bundle = step_with_id(job_text("run"), "bundle")
        self.assertIn("-c core.hooksPath=/dev/null", bundle)
        self.assertIn("-c core.fsmonitor=false", bundle)

    def test_bundle_copies_the_pr_body_and_fails_early_when_missing(self):
        bundle = step_with_id(job_text("run"), "bundle")
        self.assertIn(".update-standards/PR_BODY.md", bundle)
        self.assertNotIn(".git/", bundle)
        self.assertIn('if [ ! -f "$body" ]', bundle)
        self.assertLess(bundle.index('if [ ! -f "$body" ]'), bundle.index("has_commits=true"))
        self.assertIn('"$RUNNER_TEMP/out/"', bundle)

    def test_upload_only_when_there_are_commits_and_keeps_one_day(self):
        upload = [step for step in steps(job_text("run")) if "actions/upload-artifact@" in step][0]
        self.assertIn("if: steps.bundle.outputs.has_commits == 'true'", upload)
        self.assertIn("retention-days: 1", upload)
        self.assertIn("path: ${{ runner.temp }}/out/", upload)

    def test_run_job_never_names_the_app_credentials(self):
        text = job_text("run")
        self.assertNotIn("UPDATE_STANDARDS_APP", text)
        self.assertNotIn("create-github-app-token", text)


class TestPublishGuard(unittest.TestCase):

    def test_job_waits_for_run_and_needs_commits(self):
        job = job_text("publish")
        self.assertIn("needs: run", job)
        self.assertIn("if: needs.run.outputs.has_commits == 'true'", job)
        self.assertIn("timeout-minutes: 10", job)

    def test_job_never_runs_a_model(self):
        self.assertNotIn("claude-code-action", job_text("publish"))
        self.assertNotIn("CLAUDE_CODE_OAUTH_TOKEN", job_text("publish"))

    def test_checkout_is_the_base_commit_without_credentials(self):
        checkout = steps(job_text("publish"))[0]
        self.assertIn("actions/checkout@", checkout)
        self.assertIn("ref: ${{ needs.run.outputs.base }}", checkout)
        self.assertIn("fetch-depth: 0", checkout)
        self.assertIn("persist-credentials: false", checkout)

    def test_artifact_is_downloaded_into_the_runner_temp_folder(self):
        download = [step for step in steps(job_text("publish")) if "actions/download-artifact@" in step][0]
        self.assertIn("name: update-standards", download)
        self.assertIn("path: ${{ runner.temp }}/in", download)

    def test_fetch_verifies_the_bundle_and_wants_one_update_standards_branch(self):
        fetch = step_with_id(job_text("publish"), "fetch")
        self.assertIn("git bundle verify", fetch)
        self.assertIn("git bundle list-heads", fetch)
        self.assertIn("^refs/heads/update-standards/[a-z0-9-]+$", fetch)
        self.assertIn("PR_BODY.md", fetch)
        self.assertIn("exit 1", fetch)
        self.assertIn('echo "ref=$ref" >> "$GITHUB_OUTPUT"', fetch)

    def test_check_runs_between_fetch_and_switch_with_the_base_scripts(self):
        job = job_text("publish")
        self.assertLess(job.index("id: fetch"), job.index("id: check"))
        self.assertLess(job.index("id: check"), job.index("git switch"))
        check = step_with_id(job, "check")
        self.assertIn('python3 scripts/standards_week.py check --base "$BASE" --head "$REF"', check)
        self.assertNotIn("if:", check)

    def test_switch_only_when_check_says_publish(self):
        switch = [step for step in steps(job_text("publish")) if "git switch" in step][0]
        self.assertIn("if: steps.check.outputs.publish == 'true'", switch)


GATE = "if: steps.check.outputs.publish == 'true'"


def publish_step(marker):
    for step in steps(job_text("publish")):
        if marker in step:
            return step
    raise AssertionError(f"no publish step with '{marker}'")


class TestPublishRelease(unittest.TestCase):

    def test_every_step_after_check_is_gated_on_publish(self):
        job = job_text("publish")
        later = steps(job)[[i for i, step in enumerate(steps(job)) if "id: check" in step][0] + 1:]
        self.assertEqual(len(later), 8)
        for step in later:
            self.assertIn(GATE, step)

    def test_pr_meta_reads_the_skill_from_the_run_job(self):
        meta = step_with_id(job_text("publish"), "meta")
        self.assertIn("SKILL: ${{ needs.run.outputs.skill }}", meta)
        self.assertIn('python3 scripts/standards_week.py pr-meta --skill "$SKILL" >> "$GITHUB_OUTPUT"', meta)

    def test_version_is_bumped_once_in_the_whole_workflow(self):
        self.assertEqual(workflow_text().count("bump-version.py --bump-type minor"), 1)
        self.assertIn("--write-manifests", step_with_id(job_text("publish"), "bump"))

    def test_release_commit_names_the_version_the_bump_reported(self):
        job = job_text("publish")
        commit = [step for step in steps(job) if "git commit -m" in step][0]
        self.assertLess(job.index("id: bump"), job.index("git commit -m"))
        self.assertIn("NEXT_VERSION: ${{ steps.bump.outputs.next_version }}", commit)
        self.assertIn('git commit -m "chore(release): bump version to $NEXT_VERSION"', commit)
        self.assertIn('-z "$NEXT_VERSION"', commit)
        self.assertNotIn("standards_week.py version", workflow_text())

    def test_verify_checks_the_release_commit_and_the_version_gate(self):
        verify = step_with_id(job_text("publish"), "verify")
        self.assertIn('standards_week.py verify-release --base "$BASE" >> "$GITHUB_OUTPUT"', verify)
        self.assertIn('PR_TITLE="$TITLE" python3 scripts/bump-version.py --check', verify)

    def test_app_token_is_minted_after_check_and_verify_with_two_write_scopes(self):
        job = job_text("publish")
        app = step_with_id(job, "app")
        self.assertLess(job.index("id: check"), job.index("id: app"))
        self.assertLess(job.index("id: verify"), job.index("id: app"))
        self.assertIn("actions/create-github-app-token@", app)
        self.assertIn("client-id: ${{ vars.UPDATE_STANDARDS_APP_ID }}", app)
        self.assertIn("private-key: ${{ secrets.UPDATE_STANDARDS_APP_PRIVATE_KEY }}", app)
        self.assertIn("permission-contents: write", app)
        self.assertIn("permission-pull-requests: write", app)
        self.assertEqual(len(re.findall(r"permission-", app)), 2)

    def test_push_follows_the_token_ignores_hooks_and_never_forces(self):
        job = job_text("publish")
        push = publish_step("git -c core.hooksPath=/dev/null push")
        self.assertLess(job.index("id: app"), job.index("core.hooksPath=/dev/null push"))
        self.assertIn("GH_TOKEN: ${{ steps.app.outputs.token }}", push)
        self.assertIn('"HEAD:refs/heads/$BRANCH"', push)
        self.assertNotIn("--force", workflow_text())
        self.assertNotIn("-f ", push)

    def test_pr_uses_the_meta_title_and_adds_the_version_line(self):
        pr = publish_step("gh pr create")
        self.assertIn("TITLE: ${{ steps.meta.outputs.title }}", pr)
        self.assertIn("VERSION: ${{ steps.verify.outputs.version }}", pr)
        self.assertIn("DEFAULT_BRANCH: ${{ github.event.repository.default_branch || github.ref_name }}", pr)
        self.assertIn("GH_TOKEN: ${{ steps.app.outputs.token }}", pr)
        self.assertIn('--body-file "$body"', pr)
        self.assertIn("Version bump: %s (by the workflow)", pr)

    def test_app_credentials_live_only_in_the_publish_job(self):
        self.assertNotIn("UPDATE_STANDARDS_APP", job_text("run"))
        code = "\n".join(line for line in workflow_text().splitlines() if not line.lstrip().startswith("#"))
        self.assertEqual(len(re.findall(r"UPDATE_STANDARDS_APP_(ID|PRIVATE_KEY)", code)), 2)


if __name__ == "__main__":
    unittest.main()
