#!/usr/bin/env python3
"""
Unit tests for scripts/verify-integrity.py.
Tests all pass and fail conditions using temporary directory structures.
"""

import contextlib
import io
import json
import re
import shutil
import tempfile
import unicodedata
import unittest
from pathlib import Path

# Add scripts directory to sys.path
import sys
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import importlib.util
spec = importlib.util.spec_from_file_location("verify_integrity", ROOT_DIR / "scripts" / "verify-integrity.py")
vi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vi)


def read(*parts):
    return (ROOT_DIR.joinpath(*parts)).read_text(encoding="utf-8")


def read_legacy_catalog():
    """Return the legacy-refactoring rules followed by its techniques catalog."""
    return read("skills", "legacy-refactoring", "SKILL.md") + read("skills", "legacy-refactoring", "techniques.md")


def section(text, heading):
    return text.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]


def flat(text):
    return " ".join(text.split())


def section_of_tag(text, tag):
    """Return the body of the `<tag>` block in an agent prompt."""
    return text.split(f"\n<{tag}>\n", 1)[1].split(f"\n</{tag}>", 1)[0]


STEP_POINTER = re.compile(
    r"^Follow \[`(?P<name>[^`]+)`\]\([^)]*\) \(`\$\{CLAUDE_SKILL_DIR\}/[^`]+`\) when entering this step\.$",
    re.MULTILINE,
)


BATCH_ROW = re.compile(r"\| (small, medium|large) \| (any|\d+-\d+|\d+ or more) \| (\d+) \|")


def covers_rows(span, rows):
    """Return whether a `Step rows` cell of the batch table covers this row count."""
    if span == "any":
        return True
    low, _, high = span.replace(" or more", "-").partition("-")
    return int(low) <= rows <= (int(high) if high else rows)


def interview_text():
    """Return the body of the requirements-interview SKILL.md, without its frontmatter."""
    return read("skills", "requirements-interview", "SKILL.md").split("---", 2)[2]


def interview_parts():
    """Return the interview part (before `## Output`) and the output part of requirements-interview."""
    intake, out = interview_text().split("\n## Output\n", 1)
    return intake, out


def workflow_text():
    """Return SKILL.md with each step pointer line replaced by the body of its step file."""
    skill = read("skills", "feature-workflow", "SKILL.md")

    def body(match):
        name = match.group("name")
        return section(read("skills", "feature-workflow", name), STEP_FILES[name]).strip("\n")

    return STEP_POINTER.sub(body, skill)


STEPS = {
    "plan": "B3",
    "code": "B4",
    "verify": "B5",
    "review": "B6",
    "evidence": "B7",
}


AGENTS = {
    "blocker": "fw-0-blocker",
    "plan": "fw-3-plan",
    "implement": "fw-4-implement",
    "verify": "fw-5-verify",
    "review": "fw-6-review",
    "evidence": "fw-7-evidence",
}


TICKET = {
    "plan": "03-plan.md",
    "implementation": "04-implementation.md",
    "verify": "05-verify.md",
    "review": "06-review.md",
    "evidence": "07-evidence.md",
}


SPLIT_SECTIONS = {
    "resume.md": "## Resume",
    "test-expectation-change.md": "## Changing an existing test expectation",
    "blocker-decision.md": "## Blocker decisions",
}


STEP_FILES = {
    "b4-code.md": f"## {STEPS['code']}. Code",
    "b5-verify.md": f"## {STEPS['verify']}. Verify",
    "b6-review.md": f"## {STEPS['review']}. Review and fix",
    "b7-evidence.md": f"## {STEPS['evidence']}. Evidence",
}


RETRY_RULE = (
    f"Retry on Opus: when a `failed` row, finding or item is handed back to `{AGENTS['implement']}` (in {STEPS['code']}, {STEPS['review']}, "
    "`Fix loop`, `Resume` or `Blocker decisions`), spawn that agent with `model: \"opus\"`; "
    "one that never `failed` uses the agent's model."
)


EXPECTED_MODELS = {
    AGENTS['blocker']: "opus",
    AGENTS['plan']: "opus",
    AGENTS['implement']: "sonnet",
    AGENTS['review']: "opus",
    AGENTS['verify']: "haiku",
    AGENTS['evidence']: "sonnet",
}


class TestVerifyIntegrity(unittest.TestCase):
    def test_feature_workflow_retries_failed_items_on_opus(self):
        """Verify a failed item handed back to fw-4-implement is spawned on opus, the rule lives once in `## Step transitions`, and the split files point to it."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        rule = flat(section(skill, "## Step transitions"))
        self.assertIn(RETRY_RULE, rule)
        pointer = "`Retry on Opus` rule of `## Step transitions` in `SKILL.md`"
        texts = [skill] + [read("skills", "feature-workflow", name) for name in SPLIT_SECTIONS]
        self.assertEqual(sum(flat(text).count('`model: "opus"`') for text in texts), 1)
        for name in ("resume.md", "blocker-decision.md"):
            with self.subTest(file=name):
                self.assertIn(pointer, flat(read("skills", "feature-workflow", name)))

    def test_b5_review_records_fix_marker_and_resume_bounds_improvement_ranges(self):
        """Verify b6-review.md writes one fix marker, resume reads it with a fallback and restores B5 improvements from <start>..HEAD (#146)."""
        b5 = flat(read("skills", "feature-workflow", "b6-review.md"))
        self.assertIn("`Fix base: <hash>`", b5)
        self.assertGreaterEqual(b5.count("Fix base: <hash"), 2)
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("`Fix base: <hash>` line", resume)
        self.assertIn("old run", resume)
        resume_b5 = flat(read("skills", "feature-workflow", "resume.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertEqual(resume_b5.count("<start>..HEAD"), 2)
        self.assertNotIn("<end>", resume_b5)

    def test_feature_workflow_step_files_live_in_own_files(self):
        """Verify each of B4-B7 has its body in its own file, SKILL.md keeps In and Out and points to the file where the step runs."""
        self.assertTrue(STEP_FILES)
        skill = read("skills", "feature-workflow", "SKILL.md")
        readme = read("README.md")
        for name, heading in STEP_FILES.items():
            with self.subTest(file=name):
                moved = read("skills", "feature-workflow", name)
                self.assertEqual(moved.count(f"\n{heading}\n"), 1)
                self.assertGreater(len(section(moved, heading).splitlines()), 10)
                step = section(skill, heading)
                self.assertIn("**In:**", step)
                self.assertIn("**Out:**", step)
                self.assertIn(f"[`{name}`]({name})", step)
                self.assertIn(f"`${{CLAUDE_SKILL_DIR}}/{name}`", step)
                self.assertEqual(vi.SHARED_REFERENCE_FILES.get(name), f"skills/feature-workflow/{name}")
                self.assertIn(f"(skills/feature-workflow/{name})", readme)
        self.assertEqual(len(STEP_POINTER.findall(skill)), len(STEP_FILES))
        self.assertEqual(len(STEP_POINTER.findall(workflow_text())), 0)

    def test_feature_workflow_cross_step_references_carry_the_file_path(self):
        """Verify every `step <n> of B4-B7` outside the file holding that step names `${CLAUDE_SKILL_DIR}/<file>` in the same block or the file's opening paragraph."""
        step_file = {heading.split(".")[0].removeprefix("## "): name for name, heading in STEP_FILES.items()}
        reference = re.compile(r"step \d+\s+(?:of\s+)?(B[4-7])\b")
        paths = sorted((ROOT_DIR / "skills" / "feature-workflow").glob("*.md")) + sorted((ROOT_DIR / "agents").glob("*.md"))
        checked = 0
        for path in paths:
            text = path.read_text(encoding="utf-8")
            blocks = re.split(r"\n\n|\n(?=\s*(?:\d+\.|-) )", text)
            for block in blocks:
                for match in reference.finditer(block):
                    target = step_file[match.group(1)]
                    if path.name == target:
                        continue
                    checked += 1
                    with self.subTest(file=str(path.relative_to(ROOT_DIR)), ref=flat(match.group(0))):
                        opening = "\n".join(text.splitlines()[:3])
                        self.assertTrue(
                            f"${{CLAUDE_SKILL_DIR}}/{target}" in block or f"${{CLAUDE_SKILL_DIR}}/{target}" in opening
                        )
        self.assertGreater(checked, 10)

    def test_feature_workflow_split_sections_live_in_own_files(self):
        """Verify Resume, Changing an existing test expectation and Blocker decisions live in their own files, SKILL.md only points to them, and SKILL.md stays near its 7-step size (under 300 lines, was 499 before the split)."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        self.assertLess(len(skill.splitlines()), 300)
        readme = read("README.md")
        for name, heading in SPLIT_SECTIONS.items():
            with self.subTest(file=name):
                moved = read("skills", "feature-workflow", name)
                self.assertEqual(moved.count(f"\n{heading}\n"), 1)
                self.assertGreater(len(section(moved, heading).splitlines()), 10)
                self.assertLessEqual(len(section(skill, heading).strip().splitlines()), 2)
                self.assertIn(f"[`{name}`]({name})", section(skill, heading))
                self.assertIn(f"`${{CLAUDE_SKILL_DIR}}/{name}`", section(skill, heading))
                self.assertEqual(vi.SHARED_REFERENCE_FILES.get(name), f"skills/feature-workflow/{name}")
                self.assertIn(f"(skills/feature-workflow/{name})", readme)
        for path in sorted(ROOT_DIR.glob("skills/*/*.md")) + sorted(ROOT_DIR.glob("agents/*.md")):
            text = flat(path.read_text(encoding="utf-8"))
            for name, heading in SPLIT_SECTIONS.items():
                if path.name == name:
                    continue
                for match in re.finditer(re.escape(f"`{heading}`"), text):
                    with self.subTest(file=str(path.relative_to(ROOT_DIR)), heading=heading):
                        self.assertIn(f"{name}`", text[match.end():match.end() + 60])

    def test_plan_agent_writes_the_plan_with_only_plan_tools(self):
        """Verify fw-3-plan can write but not run commands, takes only the plan inputs (no findings to apply), picks the option by the #4 and #7 rule, writes the Step table frame, and leaves Status to the main session."""
        agent = read("agents", f"{AGENTS['plan']}.md")
        frontmatter = vi.parse_frontmatter(agent)
        self.assertEqual(frontmatter["name"], AGENTS['plan'])
        self.assertEqual(frontmatter["tools"], ["Read", "Grep", "Glob", "Write"])
        self.assertEqual(frontmatter["skills"], ["android-standards", "kmp-standards", "legacy-refactoring"])
        inputs = agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertEqual(set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE)), {"REQUIREMENTS", "SOLUTION", "PLAN", "STANDARDS"})
        steps = flat(agent.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in ("#4+#7", "`Batches: <n> - <reason>`", "| # | Goal | Expected files | Batch | Status |", "Write `PLAN` (without a `Status` line: the main session writes it once you return `done`)"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        for gone in ("rows / 9", "raise the batch count", "too heavy on context", "No cap on batch count"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, flat(agent))
        self.assertNotIn("`plan-review.md`", steps)
        self.assertNotIn("FINDINGS", agent)
        self.assertNotIn("plan review", agent.lower())

    def test_plan_agent_batch_table_gives_the_agreed_count(self):
        """Verify exactly one row of the fw-3-plan batch table covers each story size and row count, with the agreed batch count."""
        table = BATCH_ROW.findall(section_of_tag(read("agents", f"{AGENTS['plan']}.md"), "batch-count"))
        cases = (
            ("small", 1, 1), ("small", 60, 1), ("medium", 1, 1), ("medium", 60, 1),
            ("large", 1, 1), ("large", 18, 1), ("large", 19, 2), ("large", 36, 2), ("large", 37, 3), ("large", 60, 3),
        )
        for size, rows, expected in cases:
            with self.subTest(size=size, rows=rows):
                counts = [int(count) for sizes, span, count in table if size in sizes.split(", ") and covers_rows(span, rows)]
                self.assertEqual(counts, [expected])

    def test_implementer_report_limit_grows_with_the_item_count(self):
        """Verify the fw-4-implement report limit stays 45 lines up to 9 items and grows by 3 lines per item above that."""
        output = flat(section_of_tag(read("agents", f"{AGENTS['implement']}.md"), "output"))
        self.assertIn("At most 45 lines for up to 9 items, otherwise 3 lines per item plus 18 (18 items: 72 lines)", output)

    def test_blocker_agent_can_skill_and_write_but_stays_off_the_edit_tool(self):
        """Verify fw-0-blocker has the Skill and Write tools but not Edit, matches the fw agent name pattern, calls solution-brainstorm in caller mode, fails on a Skill error, and returns the auto-decide verdict."""
        agent = read("agents", f"{AGENTS['blocker']}.md")
        frontmatter = vi.parse_frontmatter(agent)
        self.assertEqual(frontmatter["name"], AGENTS['blocker'])
        self.assertEqual(frontmatter["tools"], ["Read", "Grep", "Glob", "Bash", "Write", "Skill"])
        self.assertNotIn("skills", frontmatter)
        self.assertRegex(AGENTS['blocker'], r"^[a-z]+-[0-9]+-[a-z0-9-]+$")
        inputs = agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertEqual(set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE)), {"BLOCKER", "REQUIREMENTS", "OUT", "SUBJECT"})
        steps = flat(agent.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in ("git log -S", "git log -L", "workflow:solution-brainstorm", "`CALLER: feature-workflow`", "Skill tool error", "Auto-decide margin", "`Top 2:` line"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        self.assertIn("auto-decide: met", flat(agent.split("<output>", 1)[1]))

    def test_agent_models_match_expected_and_state_reason(self):
        """Verify every agent pins its expected model and gives one reason line for that model in its body."""
        agents = {path.stem: path for path in (ROOT_DIR / "agents").glob("*.md")}
        self.assertEqual(set(agents), set(EXPECTED_MODELS))
        for name, model in EXPECTED_MODELS.items():
            with self.subTest(agent=name):
                text = agents[name].read_text(encoding="utf-8")
                self.assertEqual(vi.parse_frontmatter(text)["model"], model)
                body = text.split("\n---\n", 1)[1]
                reasons = re.findall(r"^Model reason: `" + model + r"` - \S.*$", body, flags=re.MULTILINE)
                self.assertEqual(len(reasons), 1)


    def test_agents_preload_role_skills_that_exist_in_repo(self):
        """Verify the code-reading fw agents preload the standard skills by role, fw-4-implement adds atomic-commit, every preloaded name matches a skills/<name>/SKILL.md, and STANDARDS stays an input that wins over the preload."""
        base = ["android-standards", "kmp-standards", "legacy-refactoring"]
        expected = {
            AGENTS['plan']: base,
            AGENTS['implement']: base + ["atomic-commit"],
            AGENTS['review']: base,
        }
        for name, skills in expected.items():
            with self.subTest(agent=name):
                text = read("agents", f"{name}.md")
                self.assertEqual(vi.parse_frontmatter(text)["skills"], skills)
                self.assertIn("The preloaded standards skills and `STANDARDS` both apply; `STANDARDS` wins where they differ", flat(text))
                inputs = text.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
                self.assertIn("- `STANDARDS`:", inputs)
        self.assertTrue(vi.check_agent_skills(ROOT_DIR))

    def test_every_fw_agent_has_return_frame(self):
        """Verify every fw-* agent ends with a `## Return` section holding the shared three-line frame."""
        self.assertTrue(vi.check_return_frame(ROOT_DIR))
        implement = vi.section((ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8"), vi.RETURN_HEADING)
        self.assertIn("`<#> done <hash>`", implement)
        self.assertIn("`<#> failed <reason>`", implement)

    def test_return_frame_fails_when_section_missing(self):
        (self.repo_root / "agents" / "fw-9-x.md").write_text("---\nname: fw-9-x\n---\n<output>\n</output>\n", encoding="utf-8")
        self.assertFalse(vi.check_return_frame(self.repo_root))

    def test_return_frame_fails_when_a_frame_line_missing(self):
        body = "\n".join(vi.RETURN_FRAME[:-1])
        (self.repo_root / "agents" / "fw-9-x.md").write_text(f"---\nname: fw-9-x\n---\n{vi.RETURN_HEADING}\n{body}\n", encoding="utf-8")
        self.assertFalse(vi.check_return_frame(self.repo_root))

    def test_return_frame_passes_with_full_frame(self):
        for existing in (self.repo_root / "agents").glob("fw-*.md"):
            existing.unlink()
        body = "\n".join(vi.RETURN_FRAME)
        (self.repo_root / "agents" / "fw-9-x.md").write_text(f"---\nname: fw-9-x\n---\n{vi.RETURN_HEADING}\n{body}\n", encoding="utf-8")
        self.assertTrue(vi.check_return_frame(self.repo_root))

    def _write_feature_workflow(self, skill_body, coordinator="x"):
        folder = self.repo_root / "skills" / "feature-workflow"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(skill_body, encoding="utf-8")
        if coordinator is not None:
            (folder / "coordinator.md").write_text(coordinator, encoding="utf-8")

    def _coordinator_skill_body(self, drop=None):
        rules = "\n".join(f"- {token}" for token in vi.COORDINATOR_RULES if token != drop)
        return f"# X\n\n{vi.COORDINATOR_HEADING}\n\n{rules}\n\n{vi.COORDINATOR_LINK}\n"

    def test_skill_md_has_every_coordinator_rule_and_links_the_table(self):
        """Verify SKILL.md of feature-workflow holds each coordinator rule (allowed, forbidden, the three short git commands), links coordinator.md, and coordinator.md lists every fw agent with the return frame."""
        self.assertTrue(vi.check_coordinator_rules(ROOT_DIR))
        table = flat(read("skills", "feature-workflow", "coordinator.md"))
        for name in AGENTS.values():
            with self.subTest(agent=name):
                self.assertIn(f"`{name}`", table)
        for line in vi.RETURN_FRAME:
            with self.subTest(line=line):
                self.assertIn(line, table)
        self.assertNotIn("`Explore`", table)
        self.assertIn("`git status --porcelain`", flat(section(read("skills", "feature-workflow", "SKILL.md"), vi.COORDINATOR_HEADING)))
        coordinator = flat(section(read("skills", "feature-workflow", "SKILL.md"), vi.COORDINATOR_HEADING))
        for token in ("Exception for B1 only", "`platforms.md`", "no reading limit", "file:line", "`01-requirements.md` as soon as it finds it", "B2-B7 keep the `Forbidden` line",
                      "Exception for the baseline only", "starts, ends and reads the one background run",
                      "`${CLAUDE_SKILL_DIR}/baseline.md`", "stopping an agent does not end the commands it started"):
            with self.subTest(token=token):
                self.assertIn(token, coordinator)

    def test_feature_workflow_b1_reads_standards_itself_and_b3_hands_the_plan_to_fw_3_plan(self):
        """Verify B1 has the main session read platforms.md and the standards itself under the B1 exception, with no Explore, and B3 gives the plan to fw-3-plan."""
        text = flat(workflow_text())
        b1 = text.split("## B1. Requirements", 1)[1].split("## B2.", 1)[0]
        b3 = text.split("## B3. Plan", 1)[1].split("## B4.", 1)[0]
        interview = flat(interview_text())
        self.assertNotIn("`Explore`", b1)
        self.assertNotIn("`Explore`", interview)
        self.assertIn("under the exception in `## The main session is the coordinator`", b1)
        for token in ("`platforms.md`", "Detect and read the standards yourself", "then record their paths in `Applied standards`"):
            with self.subTest(token=token):
                self.assertIn(token, interview)
        self.assertIn(f"`{AGENTS['plan']}`", b3)

    def test_coordinator_rules_fail_when_a_rule_is_missing(self):
        self._write_feature_workflow(self._coordinator_skill_body(drop=vi.COORDINATOR_RULES[0]))
        self.assertFalse(vi.check_coordinator_rules(self.repo_root))

    def test_coordinator_rules_fail_without_the_table_file(self):
        self._write_feature_workflow(self._coordinator_skill_body(), coordinator=None)
        self.assertFalse(vi.check_coordinator_rules(self.repo_root))

    def test_coordinator_rules_fail_when_the_table_lacks_the_frame(self):
        self._write_feature_workflow(self._coordinator_skill_body(), coordinator="| a | fw-3-plan |\n")
        self.assertFalse(vi.check_coordinator_rules(self.repo_root))

    def test_coordinator_rules_pass_with_rules_link_and_table(self):
        for existing in (self.repo_root / "agents").glob("fw-*.md"):
            existing.unlink()
        names = " ".join(f"`{n}`" for n in AGENTS.values())
        (self.repo_root / "agents" / "fw-3-plan.md").write_text("---\nname: fw-3-plan\n---\n", encoding="utf-8")
        self._write_feature_workflow(self._coordinator_skill_body(), coordinator=names + "\n" + "\n".join(vi.RETURN_FRAME) + "\n")
        self.assertTrue(vi.check_coordinator_rules(self.repo_root))

    def test_step_files_hand_diff_check_plan_and_blocker_work_to_agents(self):
        """Verify Fix loop and B4 step 7 spawn no diff check and the main session reads no diff (#151), and blocker-decision.md and test-expectation-change.md give the history trace and brainstorm to fw-0-blocker."""
        fix_loop = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## Fix loop"))
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n7. ", 1)[1])
        for name, text in (("Fix loop", fix_loop), ("B4 step 7", b4)):
            for gone in ("fw-5-review-check", "diff-check"):
                with self.subTest(part=name, gone=gone):
                    self.assertNotIn(gone, text)
        self.assertIn("session reads no diff", fix_loop)
        self.assertIn("B4 checks no diff and spawns no checking agent", b4)
        blocker = flat(read("skills", "feature-workflow", "blocker-decision.md"))
        for token in (f"`{AGENTS['blocker']}`", "`OUT`", "`SUBJECT`", "`auto-decide: met`"):
            with self.subTest(blocker=token):
                self.assertIn(token, blocker)
        self.assertIn(f"`{AGENTS['blocker']}`", flat(read("skills", "feature-workflow", "test-expectation-change.md")))

    def _write_skill_agent(self, skills):
        lines = "".join(f"  - {s}\n" for s in skills)
        (self.repo_root / "agents" / "fw-4-implement.md").write_text(
            "---\nname: fw-4-implement\ndescription: Implementer\ntools:\n  - Read\nskills:\n" + lines + "---\n",
            encoding="utf-8",
        )

    def test_agent_skills_pass_when_every_name_matches_a_skill(self):
        (self.repo_root / "skills" / "atomic-commit").mkdir()
        (self.repo_root / "skills" / "atomic-commit" / "SKILL.md").write_text("---\nname: atomic-commit\n---\n", encoding="utf-8")
        self._write_skill_agent(["atomic-commit"])
        self.assertTrue(vi.check_agent_skills(self.repo_root, role_skills={"fw-4-implement": ["atomic-commit"]}))

    def test_agent_skills_fail_when_a_name_matches_no_skill(self):
        self._write_skill_agent(["no-such-skill"])
        self.assertFalse(vi.check_agent_skills(self.repo_root, role_skills={"fw-4-implement": ["no-such-skill"]}))

    def test_agent_skills_fail_when_a_role_skill_is_missing(self):
        (self.repo_root / "skills" / "atomic-commit").mkdir()
        (self.repo_root / "skills" / "atomic-commit" / "SKILL.md").write_text("---\nname: atomic-commit\n---\n", encoding="utf-8")
        self._write_skill_agent(["atomic-commit"])
        self.assertFalse(vi.check_agent_skills(self.repo_root, role_skills={"fw-4-implement": ["atomic-commit", "legacy-refactoring"]}))

    USER_ONLY_SKILLS = {
        "distill-expertise",
        "grounded-answer",
        "learning-coach",
        "report-bug",
        "statusline-setup",
        "update-standards",
    }

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.repo_root = Path(self.test_dir)

        # Setup minimal valid repo structure
        (self.repo_root / ".claude-plugin").mkdir(parents=True)
        (self.repo_root / "skills" / "sample-workflow").mkdir(parents=True)
        (self.repo_root / "agents").mkdir(parents=True)

        plugin_json = {
            "name": "workflow",
            "version": "1.0.0"
        }
        (self.repo_root / ".claude-plugin" / "plugin.json").write_text(
            json.dumps(plugin_json), encoding="utf-8"
        )

        marketplace_json = {
            "name": "claude-workflow",
            "plugins": [
                {
                    "name": "workflow",
                    "version": "1.0.0"
                }
            ]
        }
        (self.repo_root / ".claude-plugin" / "marketplace.json").write_text(
            json.dumps(marketplace_json), encoding="utf-8"
        )

        agent_content = (
            "---\n"
            "name: fw-1-spec\n"
            "description: Senior Business Analyst - Survey scope\n"
            "tools:\n"
            "  - Read\n"
            "  - Grep\n"
            "model: sonnet\n"
            "---\n"
            "Content here\n"
        )
        (self.repo_root / "agents" / "fw-1-spec.md").write_text(
            agent_content, encoding="utf-8"
        )

        review_content = (
            "---\n"
            "name: fw-6-review\n"
            "description: Senior Quality Auditor - Objective review\n"
            "tools:\n"
            "  - Read\n"
            "  - Grep\n"
            "model: sonnet\n"
            "---\n"
            "Review content\n"
        )
        (self.repo_root / "agents" / "fw-6-review.md").write_text(
            review_content, encoding="utf-8"
        )

        skill_content = (
            "---\n"
            "name: sample-workflow\n"
            "description: Sample\n"
            "---\n"
            "| Step | Agent |\n"
            "| 1 | `fw-1-spec` |\n"
            "| 5 | `fw-6-review` |\n"
        )
        (self.repo_root / "skills" / "sample-workflow" / "SKILL.md").write_text(
            skill_content, encoding="utf-8"
        )

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_version_sync_pass(self):
        self.assertTrue(vi.check_version_sync(self.repo_root))
        self.assertTrue(vi.check_version_sync(self.repo_root, check_tag="v1.0.0"))
        self.assertTrue(vi.check_version_sync(self.repo_root, check_tag="1.0.0"))
        self.assertTrue(vi.check_version_sync(self.repo_root, check_tag="workflow--v1.0.0"))
        self.assertTrue(vi.check_version_sync(self.repo_root, check_tag="workflow--1.0.0"))

    def test_version_sync_mismatch(self):
        # Alter marketplace.json version
        mp = json.loads((self.repo_root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        mp["plugins"][0]["version"] = "1.0.1"
        (self.repo_root / ".claude-plugin" / "marketplace.json").write_text(json.dumps(mp), encoding="utf-8")
        self.assertFalse(vi.check_version_sync(self.repo_root))

    def test_version_sync_tag_mismatch(self):
        self.assertFalse(vi.check_version_sync(self.repo_root, check_tag="v2.0.0"))
        self.assertFalse(vi.check_version_sync(self.repo_root, check_tag="workflow--v2.0.0"))

    def test_version_sync_tag_prefix_mismatch(self):
        self.assertFalse(vi.check_version_sync(self.repo_root, check_tag="other-plugin--v1.0.0"))

    def test_version_sync_plugin_name_mismatch(self):
        # Alter marketplace.json plugin name so it doesn't match plugin.json
        mp = json.loads((self.repo_root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        mp["plugins"][0]["name"] = "other-plugin"
        (self.repo_root / ".claude-plugin" / "marketplace.json").write_text(json.dumps(mp), encoding="utf-8")
        self.assertFalse(vi.check_version_sync(self.repo_root))

    def test_version_sync_missing_plugin_name(self):
        # Remove name from plugin.json
        pj = json.loads((self.repo_root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        del pj["name"]
        (self.repo_root / ".claude-plugin" / "plugin.json").write_text(json.dumps(pj), encoding="utf-8")
        self.assertFalse(vi.check_version_sync(self.repo_root))

    def test_agent_references_pass(self):
        self.assertTrue(vi.check_agent_references(self.repo_root))

    def test_agent_references_missing_agent(self):
        # Reference an agent that doesn't exist
        skill_file = self.repo_root / "skills" / "sample-workflow" / "SKILL.md"
        content = skill_file.read_text(encoding="utf-8") + "\n| 2 | `fw-2-research` |\n"
        skill_file.write_text(content, encoding="utf-8")
        self.assertFalse(vi.check_agent_references(self.repo_root))

    def test_agent_references_name_mismatch(self):
        # Frontmatter name doesn't match filename
        bad_agent = (
            "---\n"
            "name: different-name\n"
            "description: Test\n"
            "tools:\n"
            "  - Read\n"
            "---\n"
        )
        (self.repo_root / "agents" / "fw-1-spec.md").write_text(bad_agent, encoding="utf-8")
        self.assertFalse(vi.check_agent_references(self.repo_root))

    def test_agent_references_generic_prefix_pass(self):
        # A skill using an arbitrary prefix (not fw) must be detected without
        # hardcoding, so a new workflow's SKILL.md never silently produces
        # "No subagent references found" simply because its prefix is unknown.
        (self.repo_root / "skills" / "another-workflow").mkdir(parents=True)
        zzz_agent = (
            "---\n"
            "name: zzz-1-spec\n"
            "description: Senior Business Analyst - Survey refactor scope\n"
            "tools:\n"
            "  - Read\n"
            "  - Write\n"
            "model: sonnet\n"
            "---\n"
            "Content here\n"
        )
        (self.repo_root / "agents" / "zzz-1-spec.md").write_text(zzz_agent, encoding="utf-8")
        skill_content = (
            "---\n"
            "name: another-workflow\n"
            "description: Sample\n"
            "---\n"
            "| Step | Agent |\n"
            "| 1 | `zzz-1-spec` |\n"
        )
        (self.repo_root / "skills" / "another-workflow" / "SKILL.md").write_text(
            skill_content, encoding="utf-8"
        )
        self.assertTrue(vi.check_agent_references(self.repo_root))

    def test_agent_references_generic_prefix_missing(self):
        # Referencing a not-yet-created agent under an unknown prefix must FAIL
        # loudly instead of being silently skipped by a hardcoded prefix regex.
        (self.repo_root / "skills" / "another-workflow").mkdir(parents=True)
        skill_content = (
            "---\n"
            "name: another-workflow\n"
            "description: Sample\n"
            "---\n"
            "| Step | Agent |\n"
            "| 9 | `zzz-9-ghost` |\n"
        )
        (self.repo_root / "skills" / "another-workflow" / "SKILL.md").write_text(
            skill_content, encoding="utf-8"
        )
        self.assertFalse(vi.check_agent_references(self.repo_root))

    def test_review_tool_isolation_pass(self):
        self.assertTrue(vi.check_read_only_tool_isolation(self.repo_root))

    def test_review_tool_isolation_fail_with_edit(self):
        # Add Edit to review agent
        bad_review = (
            "---\n"
            "name: fw-6-review\n"
            "description: Senior Quality Auditor\n"
            "tools:\n"
            "  - Read\n"
            "  - Edit\n"
            "---\n"
        )
        (self.repo_root / "agents" / "fw-6-review.md").write_text(bad_review, encoding="utf-8")
        self.assertFalse(vi.check_read_only_tool_isolation(self.repo_root))

    def test_review_tool_isolation_fail_with_write(self):
        bad_review = (
            "---\n"
            "name: fw-6-review\n"
            "description: Senior Quality Auditor\n"
            "tools:\n"
            "  - Read\n"
            "  - Write\n"
            "---\n"
        )
        (self.repo_root / "agents" / "fw-6-review.md").write_text(bad_review, encoding="utf-8")
        self.assertFalse(vi.check_read_only_tool_isolation(self.repo_root))

    def _write_verify_agent(self, *tools):
        tool_lines = "".join(f"  - {t}\n" for t in tools)
        (self.repo_root / "agents" / "fw-5-verify.md").write_text(
            "---\nname: fw-5-verify\ndescription: Verifier\ntools:\n" + tool_lines + "---\n",
            encoding="utf-8",
        )

    def test_verify_tool_isolation_pass(self):
        self._write_verify_agent("Read", "Bash")
        self.assertTrue(vi.check_read_only_tool_isolation(self.repo_root))

    def test_verify_tool_isolation_fail_with_edit(self):
        self._write_verify_agent("Read", "Bash", "Edit")
        self.assertFalse(vi.check_read_only_tool_isolation(self.repo_root))

    def test_verify_tool_isolation_fail_with_write(self):
        self._write_verify_agent("Read", "Bash", "Write")
        self.assertFalse(vi.check_read_only_tool_isolation(self.repo_root))

    def test_verify_agent_runs_checks_without_writing(self):
        """Verify fw-5-verify runs every CHECKS command with read-only tools on a cheap model and returns command, exit code, and error lines."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['verify']}.md").read_text(encoding="utf-8")
        frontmatter = vi.parse_frontmatter(agent)
        self.assertEqual(frontmatter["name"], AGENTS['verify'])
        self.assertEqual(frontmatter["tools"], ["Read", "Bash"])
        self.assertEqual(frontmatter["model"], EXPECTED_MODELS[AGENTS['verify']])

        inputs = agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
        self.assertEqual(declared, {"REQUIREMENTS", "CHECKS", "BASE", "COMMENT_CHECK"})
        self.assertIn("If an input is missing, say what is missing and stop", inputs)

        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        for token in (
            "Read no other file in the ticket folder (the one holding `REQUIREMENTS`)",
            "`error dirty working tree`",
            "`git rev-parse --short HEAD`",
            "Run each command in `CHECKS` in order, once each",
            "even if an earlier one is red",
            "Do not write output to files",
            "run `sh <COMMENT_CHECK> <BASE>` exactly once",
            "even if `CHECKS` is `none`",
            "Its result does not change `Result`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)

        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        for token in ("Create no log", "Edit no code", "do not commit", "or spawn a subagent", "Report a red command; do not fix"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)

        output = " ".join(agent.split("<output>", 1)[1].split())
        for token in ("`Result: green`", "`Result: red`", "`Result: error <one-line reason>`", "`HEAD`", "`<command> | <exit code> | <summary line>`", "`Failed tests: <every failed test name, or unknown>`", "at most 20 error lines", "`no check commands`", "For a command that names no test (lint, validate), `Failed tests` lists every error line instead, however many, or is `unknown` when you cannot list them all", "`Comment check: <exit code> | <total line>`", "the first 30 hits at most, each copying its `<file>:<line>: ...` line and its `hint:` line"):
            with self.subTest(token=token):
                self.assertIn(token, output)

    def test_token_budgets_pass(self):
        self.assertTrue(vi.check_token_budgets(self.repo_root, max_words=40))

    def test_token_budgets_fail_too_long(self):
        long_desc = "word " * 45
        bloated_agent = (
            "---\n"
            "name: fw-1-spec\n"
            f"description: {long_desc}\n"
            "tools:\n"
            "  - Read\n"
            "---\n"
        )
        (self.repo_root / "agents" / "fw-1-spec.md").write_text(bloated_agent, encoding="utf-8")
        self.assertFalse(vi.check_token_budgets(self.repo_root, max_words=40))

    def test_token_budgets_folded_scalar(self):
        folded_agent = (
            "---\n"
            "name: zzz-1-spec\n"
            "description: >\n"
            "  Line one of description.\n"
            "  Line two of description.\n"
            "tools:\n"
            "  - Read\n"
            "---\n"
        )
        (self.repo_root / "agents" / "zzz-1-spec.md").write_text(folded_agent, encoding="utf-8")
        self.assertTrue(vi.check_token_budgets(self.repo_root, max_words=40))

    def _write_skill(self, name, frontmatter_lines):
        skill_dir = self.repo_root / "skills" / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        content = "---\n" + "".join(f"{line}\n" for line in frontmatter_lines) + "---\nBody\n"
        (skill_dir / "SKILL.md").write_text(content, encoding="utf-8")

    def test_skill_description_budget_pass(self):
        self._write_skill("short-skill", ["name: short-skill", "description: " + "a" * 400])
        self.assertTrue(vi.check_skill_description_budget(self.repo_root, max_chars=400))

    def test_skill_description_budget_fail_too_long(self):
        self._write_skill("long-skill", ["name: long-skill", "description: " + "\u0103" * 401])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = vi.check_skill_description_budget(self.repo_root, max_chars=400)
        self.assertFalse(result)
        fail_lines = [line for line in out.getvalue().splitlines() if line.startswith("[FAIL]")]
        self.assertEqual(len(fail_lines), 1)
        self.assertIn(str(Path("skills") / "long-skill" / "SKILL.md"), fail_lines[0])
        self.assertIn("401", fail_lines[0])

    def test_skill_description_budget_skips_manual_skill(self):
        self._write_skill(
            "manual-skill",
            ["name: manual-skill", "description: " + "a" * 500, "disable-model-invocation: true"],
        )
        self.assertTrue(vi.check_skill_description_budget(self.repo_root, max_chars=400))

    def test_skill_description_budget_folded_scalar(self):
        self._write_skill(
            "folded-skill",
            ["name: folded-skill", "description: >", "  " + "a" * 250, "  " + "b" * 149],
        )
        self.assertTrue(vi.check_skill_description_budget(self.repo_root, max_chars=400))

        self._write_skill(
            "folded-skill",
            ["name: folded-skill", "description: >", "  " + "a" * 250, "  " + "b" * 150],
        )
        self.assertFalse(vi.check_skill_description_budget(self.repo_root, max_chars=400))

    def _skill_budget_fail_lines(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = vi.check_skill_description_budget(self.repo_root, max_chars=400)
        self.assertFalse(result)
        return [line for line in out.getvalue().splitlines() if line.startswith("[FAIL]")]

    def test_skill_description_budget_fail_missing_description(self):
        self._write_skill("bare-skill", ["name: bare-skill"])
        fail_lines = self._skill_budget_fail_lines()
        self.assertEqual(len(fail_lines), 1)
        self.assertIn(str(Path("skills") / "bare-skill" / "SKILL.md"), fail_lines[0])
        self.assertIn("missing 'description'", fail_lines[0])

    def test_skill_description_budget_fail_list_description(self):
        self._write_skill("list-skill", ["name: list-skill", "description:", "  - one", "  - two"])
        fail_lines = self._skill_budget_fail_lines()
        self.assertEqual(len(fail_lines), 1)
        self.assertIn(str(Path("skills") / "list-skill" / "SKILL.md"), fail_lines[0])
        self.assertIn("description is not a string", fail_lines[0])

    def test_skill_description_budget_real_codebase(self):
        self.assertTrue(vi.check_skill_description_budget(ROOT_DIR, max_chars=400))

    def test_real_codebase(self):
        # Validate that the actual real codebase passes all checks
        self.assertTrue(vi.check_version_sync(ROOT_DIR))
        self.assertTrue(vi.check_agent_references(ROOT_DIR))
        self.assertTrue(vi.check_read_only_tool_isolation(ROOT_DIR))
        self.assertTrue(vi.check_token_budgets(ROOT_DIR, max_words=40))
        self.assertTrue(vi.check_hooks(ROOT_DIR))
        self.assertTrue(vi.check_catalog_references(ROOT_DIR))
        self.assertTrue(vi.check_workflow_triggers(ROOT_DIR))

    def _write_workflow(self, name, content):
        path = self.repo_root / ".github" / "workflows" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_workflow_triggers_absent_pass(self):
        self.assertTrue(vi.check_workflow_triggers(self.repo_root))

    def test_workflow_triggers_pull_request_pass(self):
        self._write_workflow("ci.yml", "on:\n  pull_request:\n    branches: [main]\n")
        self.assertTrue(vi.check_workflow_triggers(self.repo_root))

    def test_workflow_triggers_ignore_comments_and_expressions(self):
        self._write_workflow(
            "ci.yml",
            "# We moved off pull_request_target.\n"
            "on:\n  pull_request:\n"
            "jobs:\n  a:\n    if: github.event_name != 'pull_request_target'\n",
        )
        self.assertTrue(vi.check_workflow_triggers(self.repo_root))

    def test_workflow_triggers_fail_on_forbidden_trigger(self):
        forms = {
            "mapping.yml": "on:\n  pull_request_target:\n    types: [opened]\n",
            "list.yml": "on:\n  - push\n  - pull_request_target\n",
            "scalar.yml": "on: pull_request_target\n",
            "flow.yaml": "on: [push, pull_request_target]\n",
            "quoted.yml": "'on':\n  'pull_request_target':\n",
        }
        for name, content in forms.items():
            with self.subTest(name=name):
                shutil.rmtree(self.repo_root / ".github", ignore_errors=True)
                self._write_workflow(name, content)
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    ok = vi.check_workflow_triggers(self.repo_root)
                self.assertFalse(ok)
                self.assertIn(name, out.getvalue())

    def _write_hooks(self, config, script_mode=0o755, script=True):
        (self.repo_root / "hooks").mkdir(exist_ok=True)
        (self.repo_root / "hooks" / "hooks.json").write_text(
            config if isinstance(config, str) else json.dumps(config), encoding="utf-8"
        )
        if script:
            path = self.repo_root / "hooks" / "run.sh"
            path.write_text("#!/bin/sh\n", encoding="utf-8")
            path.chmod(script_mode)

    @staticmethod
    def _hooks_config(command='"${CLAUDE_PLUGIN_ROOT}/hooks/run.sh" stop'):
        return {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": command}]}]}}

    def test_hooks_absent_pass(self):
        self.assertTrue(vi.check_hooks(self.repo_root))

    def test_hooks_pass(self):
        self._write_hooks(self._hooks_config())
        self.assertTrue(vi.check_hooks(self.repo_root))

    def test_hooks_invalid_json(self):
        self._write_hooks("{not json", script=False)
        self.assertFalse(vi.check_hooks(self.repo_root))

    def test_hooks_missing_top_level_key(self):
        self._write_hooks({"Stop": []}, script=False)
        self.assertFalse(vi.check_hooks(self.repo_root))

    def test_hooks_script_missing(self):
        self._write_hooks(self._hooks_config(), script=False)
        self.assertFalse(vi.check_hooks(self.repo_root))

    def test_hooks_script_not_executable(self):
        self._write_hooks(self._hooks_config(), script_mode=0o644)
        self.assertFalse(vi.check_hooks(self.repo_root))

    def test_hooks_command_without_plugin_root(self):
        self._write_hooks(self._hooks_config("/usr/bin/true"))
        self.assertFalse(vi.check_hooks(self.repo_root))

    def _write(self, rel, content):
        path = self.repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def test_catalog_references_pass_with_catalog(self):
        self._write("skills/legacy-refactoring/SKILL.md", "# catalog\n")
        self._write("agents/fw-4-plan.md", "Read ../legacy-refactoring/SKILL.md\n")
        self.assertTrue(vi.check_catalog_references(self.repo_root))

    def test_catalog_references_fail_when_catalog_missing(self):
        self._write("agents/fw-4-plan.md", "Read ../legacy-refactoring/SKILL.md\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            ok = vi.check_catalog_references(self.repo_root)
        self.assertFalse(ok)
        self.assertIn("[FAIL]", out.getvalue())
        self.assertIn("fw-4-plan.md", out.getvalue())

    def test_catalog_references_pass_without_referrer(self):
        self.assertTrue(vi.check_catalog_references(self.repo_root))

    def test_legacy_catalog_guardrails(self):
        """Verify the legacy techniques catalog keeps its data schema."""
        text = read_legacy_catalog()
        techniques_part = text.split("## Techniques", 1)[1]
        parts = re.split(r"^### (.+)$", techniques_part, flags=re.MULTILINE)
        entries = {parts[i].split("(")[0].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}

        required_techniques = (
            "Sprout Method",
            "Sprout Class",
            "Wrap Method",
            "Wrap Class",
            "Parameterize Constructor",
            "Extract Interface",
            "Extract and Override Call",
            "Branch by Abstraction",
            "Strangler Fig",
            "Mikado Method",
        )
        required_fields = ("Rung:", "Hat:", "Use when:", "Climb when:", "Steps:", "Required tests:", "Remaining debt:")
        for name in required_techniques:
            with self.subTest(technique=name):
                self.assertIn(name, entries)
                for field in required_fields:
                    self.assertIn(f"- {field}", entries[name])

        gate = text.split("## SRP check", 1)[1].split("## Owner scope check", 1)[0]
        for token in ("YAGNI", "NEW responsibility", "Extract Method/Class", "SRP debt", "Follow-up refactors"):
            self.assertIn(token, gate)

        owner_gate = text.split("## Owner scope check", 1)[1].split("## Cost ladder", 1)[0]
        for token in ("from narrowest to widest", "passed in by", "not a tie", "Wider scope reason", "at the right time"):
            self.assertIn(token, owner_gate)
        self.assertIn("same owner scope", text.split("## Shared conventions", 1)[1])

        for token in (
            "Mikado",
            "characterization test",
            "happy",
            "edge",
            "error",
            "Why the cheaper rung is not enough",
            "≥2 consumer",
            "Hat: feature",
            "Hat: any",
        ):
            self.assertIn(token, text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_legacy_boy_scout_rule(self):
        """Verify the Boy Scout section states unit, scope, allowed and banned kinds, commit order and the exit line."""

        text = read_legacy_catalog()
        section = " ".join(text.split("\n## Boy Scout\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            "each `STEP` item that changes existing files",
            "docs and prompts",
            "Pure config",
            "no reason needed",
            "only the function or class",
            "`rename` (for clarity)",
            "`extract function`",
            "`remove duplication`",
            "`named constant` (for a magic number)",
            "`delete dead code` (including old comments)",
            "`simplify condition`",
            "`add missing test` (for touched behavior)",
            "changing behavior",
            "adding an abstraction",
            "format-only changes",
            "changes outside the touched scope",
            "Separate `refactor` commit, tests green, before the item's feature commit",
            "no second commit",
            "no improvement: <reason>",
            "no changes just to meet the rule",
        ):
            with self.subTest(token=token):
                self.assertIn(token, section)
        self.assertNotIn("http://", section)
        self.assertNotIn("https://", section)
        self.assertIn("Boy Scout", read("skills", "legacy-refactoring", "references.md"))
        self.assertIn("Boy Scout", read("README.md"))
        description = text.split("\n", 3)[2]
        self.assertIn("Boy Scout", description)
        self.assertLessEqual(len(description.removeprefix("description: ")), 400)

    def test_legacy_replaced_path_rule(self):
        """Verify the replaced-path section sits after Boy Scout and states scope, grep, test exception and dead code."""

        text = read_legacy_catalog()
        self.assertLess(text.index("\n## Boy Scout\n"), text.index("\n## Replaced paths\n"))
        section = " ".join(text.split("\n## Replaced paths\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            "function, class, flag/config branch, resource",
            "tests checking only the old path",
            "Applies to pure config",
            "Grep its names and literals",
            "skip references from the old path and from tests only checking it",
            "delete it in the item's feature commit",
            "not a separate `refactor` commit",
            "not a `## Boy Scout` improvement",
            "the sole exception to never deleting existing tests",
            "every assertion checks only a symbol or literal of the old path deleted in the same commit",
            "grep at `HEAD` finds no reference",
            "Existing dead code",
            "delete only within Boy Scout scope",
            "`Follow-up refactors`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, section)
        self.assertNotIn("http://", section)
        self.assertNotIn("https://", section)

    def test_old_path_test_deletion_exception_has_one_source(self):
        """Verify the test-deletion bans point at the replaced-path exception and only legacy-refactoring states its condition."""

        sources = (
            ("agents", "fw-4-implement.md", "Never delete, skip or loosen an existing test", "Other work you see"),
            ("agents", "fw-6-review.md", "no test or assertion deleted, loosened or skipped", "- Scope:"),
        )
        condition = "grep at `HEAD` finds no reference"
        for directory, name, start, end in sources:
            with self.subTest(file=name):
                text = " ".join(read(*directory.split("/"), name).split())
                begin = text.index(start)
                segment = text[begin : text.index(end, begin)]
                self.assertIn("`## Replaced paths`", segment)
                self.assertNotIn(condition, text)
        self.assertIn(condition, " ".join(read_legacy_catalog().split()))

    def test_legacy_catalog_refactors_touched_code_first(self):
        """Verify touched weak code gets characterization tests and a separate refactor commit, and in-place fixes need user consent."""

        text = read_legacy_catalog()
        touched = text.split("\n## Touched legacy code\n", 1)[1].split("\n## ", 1)[0]
        for token in (
            "No tests: first write characterization tests",
            "refactor the touched part to standard as its own `refactor` commit, before the feature commit",
            "Minimal in-place fix (no refactor) only if the user agreed at B1",
            "record debt: `SRP debt`",
            "Follow-up refactors",
            "<2 implementation",
        ):
            with self.subTest(token=token):
                self.assertIn(token, touched)
        self.assertLess(touched.index("characterization test"), touched.index("`refactor` commit"))

        srp = text.split("\n## SRP check\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Minimal in-place fix only if the user agreed at B1", srp)
        self.assertNotIn("No test net or split exceeds the budget: minimal in-place fix", srp)
        conventions = text.split("\n## Shared conventions\n", 1)[1]
        self.assertIn("No new abstraction with <2 implementations", conventions)
        self.assertIn("even with only 1 consumer", conventions)

        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        converge = flat(brainstorm.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        self.assertIn("writes characterization tests for the touched part first", converge)
        self.assertIn("in its own `refactor` commit before the feature commit (`## Touched legacy code` in the `legacy-refactoring` rules)", converge)
        self.assertIn("only when the user agreed to it (`/feature-workflow` B1, or Step 3 here)", converge)
        self.assertNotIn("A follows the check's cheapest reaction;", converge)
        self.assertIn("which the requirements file records as an `In-place fix agreed` line", converge)

        flat_touched = " ".join(touched.split())
        for token in (
            "`Decisions` in `01-requirements.md` has an `In-place fix agreed: <file or area>` line covering the touched part",
            "standalone `/solution-brainstorm` asks at Step 3",
            f"`{AGENTS['implement']}` cannot ask the user",
            "if an `In-place fix agreed` line covers it, make the minimal fix;",
            "if an `Auto-decided by brainstorm` line does, follow its option;",
            "else record `<#> failed cannot enter the test harness: <file or area>` for that item;",
            "the main session handles it per `## Blocker decisions` in `feature-workflow/blocker-decision.md`.",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_touched)
        self.assertNotIn("the main session asks the user", flat_touched)
        self.assertNotIn("record `untested debt: <symbol>` and ask the user.", touched)
        self.assertIn(f"record in `Follow-up refactors` (in `/feature-workflow`: `{AGENTS['implement']}` records it in `Follow-up work` with a file list, never in both)", flat_touched)
        self.assertIn("an `In-place fix agreed` line, as in Touched legacy code", flat(srp))

        workflow = workflow_text()
        b1 = " ".join(workflow.split("\n## B1.", 1)[1].split("\n## B2.", 1)[0].split())
        interview = flat(interview_text())
        self.assertIn("record in `Decisions` the line `In-place fix agreed: <file or area>`", interview)
        self.assertIn("`<Base directory of this skill>/../legacy-refactoring/SKILL.md`", interview)
        self.assertIn("no line means no agreement", interview)
        self.assertIn("with the `In-place fix agreed` line if any", interview)
        self.assertIn("with any `In-place fix agreed` line", b1)

        implementer = read("agents", f"{AGENTS['implement']}.md")
        code = " ".join(implementer.split("<steps>", 1)[1].split("</steps>", 1)[0].split("\n   2. ", 1)[1].split("\n   3. ", 1)[0].split())
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertIn("- `LEGACY_RULES`: absolute path to `legacy-refactoring/SKILL.md`", inputs)
        self.assertIn("`legacy-refactoring/SKILL.md` (`LEGACY_RULES`; if missing, Glob `**/legacy-refactoring/SKILL.md`)", code)
        self.assertIn("- `LEGACY_RULES`: `<Base directory of this skill>/../legacy-refactoring/SKILL.md`.", workflow)
        for token in (
            "Touched code that cannot enter the test harness: do not ask the user",
            "`In-place fix agreed` line covering it: make the minimal in-place fix and record debt per `legacy-refactoring/SKILL.md`;",
            "an `Auto-decided by brainstorm` line covering it: do exactly that line's option in `DESIGN`;",
            "neither: do not commit the item, restore as in substep 5 and record `<#> failed cannot enter the test harness: <file or area>`, for the main session to handle per `## Blocker decisions` of `feature-workflow/blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertNotIn("or follow the option of the auto-decided line", code)

        body = workflow.split("---", 2)[2]
        b3_report = " ".join(body.split(f"\n## {STEPS['code']}.", 1)[1].split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        for token in (
            "But for a `failed existing test needs a new expectation: <test>` or `failed cannot enter the test harness: <file or area>` line, follow `## Blocker decisions` of `blocker-decision.md` before asking the user",
            "If the user picks a minimal in-place fix for that area, write the line `In-place fix agreed: <file or area>` into `Decisions` of `01-requirements.md`, then hand back as in step 3 of `## Blocker decisions` of `blocker-decision.md`",
            "if not picked, stop",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b3_report)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = " ".join(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0].split())
        self.assertIn("`failed cannot enter the test harness` or `failed existing test needs a new expectation` row: follow step 5 of `## Blocker decisions` of `blocker-decision.md`", resume_b3)
        resume_b4 = " ".join(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        self.assertIn("A Blocker or Major `failed`: ask the user to redo or stop, except for reason `failed cannot enter the test harness`: do not ask that, follow step 5 of `## Blocker decisions` of `blocker-decision.md`", resume_b4)
        b4_fix = " ".join(body.split(f"\n## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0].split())
        self.assertIn("stop and ask the user to redo or stop, except for reason `failed cannot enter the test harness` or `failed existing test needs a new expectation`: do not ask that, follow `## Blocker decisions` of `blocker-decision.md`.", b4_fix)
        self.assertNotIn("`## Blocker decisions` of `blocker-decision.md` before asking", b4_fix)
        fix_loop = " ".join(body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn("Item `failed cannot enter the test harness` or `failed existing test needs a new expectation`: before the next round, handle it per `## Blocker decisions` of `blocker-decision.md`; handing the item back stays in that round", fix_loop)

    def test_feature_workflow_six_steps(self):
        """Verify the seven steps, their artifact gates, and the blind read-only reviewer."""

        skill = workflow_text()
        body = skill.split("---", 2)[2]
        headings = re.findall(r"^## (B\d)\. ", body, flags=re.MULTILINE)
        self.assertEqual(headings, ["B1", "B2", STEPS['plan'], STEPS['code'], STEPS['verify'], STEPS['review'], STEPS['evidence']])
        self.assertIn("# Feature Workflow (7 steps)", body)
        self.assertIn('"I am using the feature-workflow skill, 7 steps."', body)
        self.assertNotIn("4 steps", body)

        artifacts = ["01-requirements.md", "02-solution.md", TICKET['plan'], TICKET['implementation'], TICKET['verify'], TICKET['review'], TICKET['evidence']]
        steps = re.split(r"^## B\d\. .*$", body, flags=re.MULTILINE)[1:]
        for step, artifact in zip(steps, artifacts):
            with self.subTest(artifact=artifact):
                self.assertIn(f"**Out:** `{artifact}`", step)
        for step, previous in zip(steps[1:], artifacts):
            with self.subTest(gate=previous):
                self.assertIn(f"**In:** `{previous}`", step)
        self.assertEqual(len(steps), len(artifacts))
        self.assertIn("`Status: done`", body)
        self.assertIn("`CALLER: feature-workflow`", body)
        self.assertIn("comment-policy.md", body)

        description = vi.parse_frontmatter(skill)["description"]
        self.assertNotRegex(description, r"B\d")
        self.assertLess(len(description), 1024)

        fw_agents = sorted(f.stem for f in (ROOT_DIR / "agents").glob("fw-*.md"))
        for name in fw_agents:
            with self.subTest(agent=name):
                self.assertNotIn("`.workflows/`", read("agents", f"{name}.md"))
        self.assertEqual(fw_agents, [AGENTS['blocker'], AGENTS['plan'], AGENTS['implement'], AGENTS['verify'], AGENTS['review'], AGENTS['evidence']])
        self.assertIn(f"`{AGENTS['review']}`", body)
        reviewer = read("agents", f"{AGENTS['review']}.md")
        tools = vi.parse_frontmatter(reviewer)["tools"]
        self.assertNotIn("Edit", tools)
        self.assertNotIn("Write", tools)
        self.assertIn("Read no other file in the ticket folder (the one holding `REQUIREMENTS`)", reviewer)
        review_step = steps[5]
        for hidden in ("`02-solution.md`", f"`{TICKET['implementation']}`"):
            self.assertIn(hidden, review_step)
        self.assertIn('do not use `subagent_type: "fork"`', flat(review_step))
        self.assertIn("`STANDARDS`", review_step)
        self.assertIn("`STANDARDS`", reviewer.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        self.assertIn("`Standards violations`", reviewer.split("<output>", 1)[1])

        self.assertIn("`01-requirements.md`", steps[2].split("\n1. Among options", 1)[0])
        self.assertIn("at least 4 on both criterion #4 (Extensibility) and #7 (Maintainability)", flat(steps[2]))
        pick = steps[2].split("\n1. ", 1)[1].split("\n2. ", 1)[0]
        pick_flat = " ".join(pick.split())
        self.assertIn("Among options scoring at least 4 on both criterion #4 (Extensibility) and #7 (Maintainability) and at least 3 on #6 (Performance), pick the highest #4+#7", pick_flat)
        self.assertIn("on a tie the higher Total wins", pick_flat)
        self.assertIn("tie rule in `## Weights` of `<Base directory of this skill>/../solution-brainstorm/templates.md`", pick_flat)
        self.assertIn("No option qualifies: stop and ask the user", pick_flat)
        self.assertNotIn("pick the option with the highest Total", pick_flat)
        assess = " ".join(steps[2].split("\n2. ", 1)[1].split("\n3. ", 1)[0].split())
        self.assertIn("If the step 1 pick differs from the one in `Recommendation` of `02-solution.md`, add one sentence giving the reason for the deviation; the step 1 rule does not change", assess)
        templates = read("skills", "solution-brainstorm", "templates.md")
        criteria = templates.split("## Criteria", 1)[1].split("## Option card", 1)[0]
        self.assertRegex(criteria, r"(?m)^4\. Extensibility")
        self.assertRegex(criteria, r"(?m)^7\. Maintainability")
        self.assertNotIn("round 2", review_step)
        self.assertNotIn("no round 3", review_step.lower())
        self.assertIn("Call Skill `requirements-interview` (in the plugin: `workflow:requirements-interview`)", flat(steps[0]))
        self.assertIn("No push, PR", body)
        self.assertIn("does not edit code", body)

    def test_standards_skills_guardrails(self):
        """Verify each platform standards skill is model-invocable, routes to its reference files, and replaced the old wrappers."""
        platforms = (ROOT_DIR / "skills" / "solution-brainstorm" / "platforms.md").read_text(encoding="utf-8")
        for name, heading in (("android-standards", "## Android"), ("kmp-standards", "## Kotlin Multiplatform"),
                              ("rust-standards", "## Rust")):
            with self.subTest(skill=name):
                base = ROOT_DIR / "skills" / name
                skill = (base / "SKILL.md").read_text(encoding="utf-8")
                frontmatter = vi.parse_frontmatter(skill)
                self.assertEqual(frontmatter["name"], name)
                self.assertNotIn("disable-model-invocation", frontmatter)
                description = frontmatter["description"]
                self.assertLessEqual(len(description), 1024)
                self.assertIn("Use when", description)
                self.assertIn("Do not use", description)
                self.assertLess(len(skill.splitlines()), 500)
                self.assertIn("## Mandatory rules", skill)

                router = skill.split("## Read when needed", 1)[1].split("\n## ", 1)[0]
                linked = set(re.findall(r"\| `([a-z-]+\.md)` \|", router))
                references = {p.name for p in base.glob("*.md") if p.name != "SKILL.md"}
                self.assertEqual(linked, references)
                for reference in references:
                    self.assertIn(f"Read by `{name}`", (base / reference).read_text(encoding="utf-8"))

                platform_section = platforms.split(f"{heading}\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn(f"`{name}`", platform_section)

        rust = flat(section(platforms, "## Rust"))
        for token in ("`Cargo.toml`", "`## Backend`", "this section wins", "**Outdated signals**"):
            with self.subTest(token=token):
                self.assertIn(token, rust)

        self.assertIn("migration.md", (ROOT_DIR / "skills" / "android-standards" / "SKILL.md").read_text(encoding="utf-8"))
        scanned = [ROOT_DIR / "README.md", *ROOT_DIR.glob(".claude-plugin/*.json"), *ROOT_DIR.glob("skills/*/*.md"), *ROOT_DIR.glob("agents/*.md")]
        for path in scanned:
            with self.subTest(stale_reference=path.name):
                self.assertNotIn("standards-workflow", path.read_text(encoding="utf-8"))

    def test_rust_standards_rules(self):
        """Verify the rust-standards skill states its priority order, checks, and gated config templates."""
        base = ROOT_DIR / "skills" / "rust-standards"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = vi.parse_frontmatter(skill)
        self.assertEqual(frontmatter["name"], "rust-standards")
        self.assertNotIn("disable-model-invocation", frontmatter)
        for token in ("Use when", "Do not use"):
            self.assertIn(token, frontmatter["description"])
        self.assertLess(len(skill.splitlines()), 500)
        self.assertIn("## Read when needed", skill)
        mandatory = flat(section(skill, "## Mandatory rules"))
        self.assertIn("correct result, then speed, then brevity", mandatory)
        self.assertIn("new code and code the task touches", mandatory)
        for heading in ("Ownership and allocation", "Errors", "API and types", "Parallelism", "Tests",
                        "Cargo, lints, and checks"):
            with self.subTest(section=heading):
                self.assertRegex(skill, rf"(?m)^## \d\. {re.escape(heading)}$")
        for token in ("`cargo fmt --check`", "`cargo clippy --all-targets -- -D warnings`", "`cargo test`",
                      "[lints", "[profile.release]", "only when the user agrees"):
            with self.subTest(token=token):
                self.assertIn(token, skill)

        performance = flat((base / "performance.md").read_text(encoding="utf-8"))
        for token in ("before and after", "SIMD, `unsafe`, and allocator", "is_x86_feature_detected!",
                      "fallback", "`target-cpu=native`", "`#[global_allocator]`", "ask the user"):
            with self.subTest(token=token):
                self.assertIn(token, performance)
        unsafe = flat((base / "unsafe-ffi.md").read_text(encoding="utf-8"))
        for token in ("`// SAFETY:`", "safe function", "simple version", "`cargo +nightly miri test`", "FFI",
                      "Miri not run", "`repr(C)`"):
            with self.subTest(token=token):
                self.assertIn(token, unsafe)
        asynchronous = flat((base / "async.md").read_text(encoding="utf-8"))
        for token in ("`spawn_blocking`", "`oneshot`", "semaphore", "`clippy::await_holding_lock`", "`JoinError`",
                      "`select!`", "CPU-bound"):
            with self.subTest(token=token):
                self.assertIn(token, asynchronous)
        checks = flat(section(skill, "## 6. Cargo, lints, and checks"))
        for token in ("`[profile.release]` goes in the root `Cargo.toml`", "`[workspace.lints.clippy]`",
                      "`[lints] workspace = true`"):
            with self.subTest(token=token):
                self.assertIn(token, checks)
        for token in ("`--workspace`", "`--all`", "`-p`"):
            with self.subTest(token=token):
                self.assertIn(token, checks)
        router = section(skill, "## Read when needed")
        self.assertRegex(router, r"(?m)^\|.*`unsafe` for speed.*\| `performance\.md` \|$")
        template = skill.split("```toml\n", 1)[1].split("```", 1)[0]
        for lint in ("redundant_clone", "needless_collect"):
            with self.subTest(nursery_lint=lint):
                self.assertNotIn(lint, template)
                self.assertIn(f"`clippy::{lint}`, nursery", flat(skill))
        self.assertIn("no safe equivalent, test the wrapper's behavior and say that there is no comparison version",
                      unsafe)
        miri = flat(section((base / "unsafe-ffi.md").read_text(encoding="utf-8"), "## When Miri cannot run"))
        for token in ("`rustup toolchain list`", "only when it lists `nightly`",
                      "`rustup component list --toolchain nightly --installed`", "`miri` and `rust-src`",
                      "do not run the Miri command", "\"Miri not run\""):
            with self.subTest(token=token):
                self.assertIn(token, miri)
        approved = section((base / "performance.md").read_text(encoding="utf-8"), "## Approved crates")
        rows = re.findall(r"(?m)^\| `([a-z0-9_-]+)` \| [^|]+ \| \[[0-9, ]+\] \|$", approved)
        self.assertEqual(rows, ["memchr", "aho-corasick", "rayon", "rustc-hash", "smallvec", "bumpalo", "bytes",
                                "bytemuck", "itoa", "crossbeam-channel", "tokio", "mimalloc", "criterion"])

    def test_feature_workflow_b1_question_card(self):
        """Verify the interview keeps its counts, choice rules, question card, and answer syntax in questions.md, each under its own heading, and SKILL.md only points to it."""
        card = read("skills", "requirements-interview", "questions.md")
        headings = re.findall(r"^## (.+)$", card, flags=re.MULTILINE)
        self.assertEqual(headings, ["Counts", "Required branches", "Choice rules", "Question card", "Answer", "Handoff"])

        counts = flat(section(card, "## Counts"))
        self.assertIn("6 choices per question", counts)
        self.assertIn("2 choices only when the question truly has just 2; it must say why", counts)
        self.assertIn("At most 5 questions per round", counts)

        rules = flat(section(card, "## Choice rules"))
        for token in (
            "Choices differ in direction, not just degree",
            "at least 1 choice following the standards read",
            "at least 1 out-of-frame choice: reframe the problem, split the story, do nothing, or a direction unlike",
            "No two choices differing only in detail",
            "not code: that is `solution-brainstorm`'s job",
            "Rows go by Level from Low to High",
            "The two \"at least 1\" rules apply to 6-choice questions",
            "With only 2 choices, one of them follows the standards, and the question says why there is no out-of-frame direction",
            "It answers a different question, not one more variant of the same answer",
            "That row names the standard or convention it follows (standard name or file:line)",
            "Two rows differing only in one detail the user sees (a printed line, a label, a column name) are one direction: merge them",
            "Each row stands alone: no cell describes by referring to another row (\"Like (x)\", \"same as (x)\")",
            "no two rows with the same content in column What the user sees",
            "Do not ask a question whose choices differ only in code",
            "Rows go by Level from Low to High, including the out-of-frame row",
            "Choices of every question appear only as the 5-column table `Choice | Level | What the user sees | Impact on code and bug risk | When to choose`",
            "including 2-choice questions and questions rewritten after `<question>?`; never as bullets or prose",
        ):
            with self.subTest(rule=token):
                self.assertIn(token, rules)
        self.assertNotIn("Before sending a round", rules)

        question = section(card, "## Question card")
        decision = "- Decision to settle: <one sentence>"
        self.assertIn(decision, question)
        self.assertNotIn("if chosen wrong", question)
        self.assertLess(question.index(decision), question.index("- Why it matters:"))
        self.assertLess(question.index("- Why it matters:"), question.index("- Context:"))
        self.assertIn("- Why it matters: what the user sees break on a wrong choice", question)
        self.assertIn("| Choice | Level | What the user sees | Impact on code and bug risk | When to choose |", question)
        rows = re.findall(r"^\| \(([a-f])\)", question, flags=re.MULTILINE)
        self.assertEqual(rows, ["a", "b", "c", "d", "e", "f"])
        self.assertEqual(len(re.findall(r"^\| \([a-f]\) ⭐", question, flags=re.MULTILINE)), 1)
        self.assertEqual(re.findall(r"^\| \([a-f]\)[^|]*\| ([^|]*) \|", question, flags=re.MULTILINE), ["<Low/Mid/High>"] * 6)
        question_flat = flat(question)
        for token in (
            "Before sending a round, check each question against `## Choice rules` and the card frame above",
            "a card has an unexplained project term",
            "tell the choices apart",
            "rewrite that question",
            "or the choices are not in a table",
        ):
            with self.subTest(self_check=token):
                self.assertIn(token, question_flat)
        self.assertEqual(question_flat.count("Before sending a round"), 1)
        self.assertIn("After the `Looked up` block (if any) comes Q1 directly, with no summary table of questions", question_flat)
        for gone in ("overview table", "Decision to make", "| Q1 |"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, card)
        self.assertIn("Put ⭐ on the recommended row, any row", question_flat)
        self.assertIn("Rows per Level vary by question, not necessarily even", question_flat)
        self.assertIn("➡️ Suggestion: <choice>, because <reason>.", question)
        for token in (
            "<1-2 plain sentences on what the user sees today>",
            "explain each project term (class, module, flag, screen name) on first use or replace it with what the user sees",
            "Column `What the user sees` must give a concrete example (screen, value or scenario)",
        ):
            with self.subTest(plain=token):
                self.assertIn(token, question_flat)

        answer = flat(section(card, "## Answer"))
        self.assertIn("once per round", answer)
        for token in (
            "`yes` (take every suggestion)",
            "`<question><letter>` like `1c 2a` (pick per question)",
            "`<question>?`",
            "not clear, explain more",
            "rewritten more simply, not verbatim",
            "still a 5-column table",
            "answer freely",
        ):
            with self.subTest(answer=token):
                self.assertIn(token, answer)

        self.assertNotIn("B1", card)
        skill = read("skills", "feature-workflow", "SKILL.md")
        interview = read("skills", "requirements-interview", "SKILL.md")
        b1 = flat(interview_text())
        self.assertIn("[`questions.md`](questions.md)", b1)
        self.assertIn("`${CLAUDE_SKILL_DIR}/questions.md`", b1)
        before_first_question = b1.split("Before the first question, ", 1)[1].split(". ", 1)[0]
        self.assertIn("detect the platform via `platforms.md`", before_first_question)
        self.assertIn("and read the standards found, then read [`questions.md`]", before_first_question)
        self.assertEqual(b1.count("Before the first question"), 1)
        for old in (
            "3-4 choices",
            "on one axis",
            "(a) leanest ..., (b) follows the standards read ..., (c) most durable ..., (d) ...",
            "Impact compared with today",
            "At most 5 questions per round",
            'Answer "yes"',
        ):
            with self.subTest(removed=old):
                self.assertNotIn(old, b1)
        self.assertNotRegex(skill, r"\b6 choices")
        self.assertNotRegex(interview, r"\b6 choices")
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("questions.md"), "skills/requirements-interview/questions.md")
        self.assertNotIn("b1-questions.md", vi.SHARED_REFERENCE_FILES)

        readme = read("README.md")
        self.assertIn("(skills/requirements-interview/questions.md)", readme)
        self.assertNotIn("3-4 choices", readme)
        self.assertNotIn("along one axis", readme)
        b1_readme = flat(readme).split("**B1 Requirements**", 1)[1].split("**B2 Solution**", 1)[0]
        for token in ("in plain words", "keeps asking until no decision is open"):
            with self.subTest(readme=token):
                self.assertIn(token, b1_readme)

    def test_deliverable_routing_file(self):
        """Verify deliverable-routing.md classifies by intent, routes all 5 types, asks a choice question, and stops on mid-run contradiction."""
        routing = read("skills", "feature-workflow", "deliverable-routing.md")
        for heading in ("## Classify", "## Question", "## Routes", "## Examples", "## Mid-run conflict"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", routing)
        classify = flat(section(routing, "## Classify"))
        self.assertIn("by intent", classify)
        self.assertIn("not keywords", classify)
        self.assertIn("create a ticket instead of using .workflow", classify)
        self.assertIn("1 issue created, 0 commits", classify)
        routes = section(routing, "## Routes")
        for kind in ("`code`", "`artifact`", "`answer`", "`review`", "`mixed`"):
            with self.subTest(kind=kind):
                self.assertRegex(routes, rf"\n\| {re.escape(kind)} \|")
        for target in ("`issue-writing`", "`gh issue create`", "`bio:jira-ticket`", "`pr-explainer`",
                       "`solution-brainstorm`", "`deep-research`", "`code-review`", "`review-pr-solid`"):
            with self.subTest(target=target):
                self.assertIn(target, routes)
        ask = flat(section(routing, "## Question"))
        self.assertIn("not yes/no", ask)
        self.assertIn(f"Only `code` runs B1-{STEPS['evidence']}", ask)
        self.assertIn("create no branch and no commit", ask)
        examples = section(routing, "## Examples")
        for kind in ("`artifact`", "`answer`", "`review`"):
            with self.subTest(example=kind):
                self.assertIn(kind, examples)
        self.assertGreaterEqual(examples.count("no branch"), 3)
        conflict = flat(section(routing, "## Mid-run conflict"))
        self.assertIn("`Deliverable`", conflict)
        self.assertIn("stop before the next step", conflict)
        self.assertIn("go back to `## Classify`", conflict)

    def test_story_size_file(self):
        """Verify story-size.md holds the size rule, reductions per size, never-skip steps, skip record, and subagent counts."""
        size = read("skills", "feature-workflow", "story-size.md")
        for heading in ("## Pick the size", "## Reductions", "## Never skipped", "## Recording a skip", "## Subagent count"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", size)
        choose = flat(section(size, "## Pick the size"))
        for token in ("`small`", "`medium`", "`large`", "number of files", "public API", "risk",
                      "Default when unclear: `medium`", "Blocker raises to `medium`"):
            with self.subTest(token=token):
                self.assertIn(token, choose)
        rows = flat(section(size, "## Reductions"))
        for token in ("as a row", "profile `small`", "`SIZE:` line", "mode `inline`", "skip steps 1-2",
                      "`Build and test commands`", "`git diff --name-only BASE..HEAD`", "unsure: run all",
                      "B3 steps 1-2"):
            with self.subTest(token=token):
                self.assertIn(token, rows)
        self.assertNotIn("B6 finding check", rows)
        self.assertNotIn("`fw-5-review-check`", rows)
        self.assertNotIn("B3 review", rows)
        steps_line = flat(size)
        for token in (
            "B7: <capture UI evidence | no evidence requested | no UI>",
            "(`UI: none` gives `no UI`; else `UI evidence: none` gives `no evidence requested`)",
        ):
            with self.subTest(steps_line=token):
                self.assertIn(token, steps_line)
        self.assertNotIn("B1 already agreed the approach", size)
        self.assertNotIn("skip B2", size)
        b2_row = next(line for line in section(size, "## Reductions").splitlines() if line.startswith("| B2 solution"))
        self.assertNotIn("skipped:", b2_row)
        self.assertIn("B2 is never dropped", flat(section(size, "## Never skipped")))
        never = flat(section(size, "## Never skipped"))
        self.assertIn(f"{STEPS['code']}, {STEPS['verify']} and {STEPS['review']} are never skipped when code changes", never)
        self.assertIn(f"`Planned steps: B1-{STEPS['evidence']}; reductions:", choose)
        self.assertIn(f"never has a `Planned steps` line without {STEPS['code']}, {STEPS['verify']} or {STEPS['review']}",
                      choose)
        skip = flat(section(size, "## Recording a skip"))
        self.assertIn("`skipped: <reason>`", skip)
        self.assertIn("`Resume` treats it as done", skip)
        self.assertIn(f"`{TICKET['review']}`", skip)
        self.assertNotIn("`05-review-<n>.md`", skip)
        count = flat(section(size, "## Subagent count"))
        for token in ("Before", "After", "1 plan reviewer", f"`{AGENTS['implement']}`", f"`{AGENTS['review']}`", f"`{AGENTS['verify']}`", "0 (mode `inline`", "at most 4"):
            with self.subTest(token=token):
                self.assertIn(token, count)
        self.assertNotIn("judge", count)
        count_rows = [line for line in section(size, "## Subagent count").splitlines() if line.startswith("|")]
        self.assertEqual([c.strip() for c in count_rows[0].strip("|").split("|")], ["", "B1", "B2", "B3", "B4", STEPS["verify"], STEPS["review"], "Total"])
        after = [c.strip() for c in count_rows[3].strip("|").split("|")]
        self.assertEqual(after[0], "After")
        self.assertEqual(after[5], f"1 `{AGENTS['verify']}`")
        before = [c.strip() for c in count_rows[2].strip("|").split("|")]
        self.assertEqual((before[1], before[7]), ("0", "6"))
        self.assertEqual((after[1], after[7]), ("0", "4-6"))
        self.assertEqual(before[6], f"1 `{AGENTS['review']}`")
        self.assertEqual(after[3], f"1 `{AGENTS['plan']}`")
        self.assertNotIn("Explore", count)
        for token in (f"1 `{AGENTS['review']}`", f"1 `{AGENTS['implement']}`", f"1 `{AGENTS['verify']}` if fixing"):
            with self.subTest(review_column=token):
                self.assertIn(token, after[6])
        self.assertNotIn("Blocker/Major", after[6])
        self.assertNotIn("finding check)", count)
        self.assertNotIn("one review pass", count)
        self.assertIn("(at most 6)", count)
        self.assertNotIn("diff-check", count)
        b2 = flat(read("skills", "feature-workflow", "SKILL.md").split("## B2.", 1)[1].split("## B3.", 1)[0])
        for token in ("`SIZE: <small|medium|large>`", "the part before ` - `"):
            self.assertIn(token, b2)

    def test_b2_stops_for_user_choice_unless_auto_pilot(self):
        """Verify B2 stops for the user's pick, B3 uses it, auto pilot keeps the rule, and resume handles both."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        b2 = flat(skill.split("## B2.", 1)[1].split("## B3.", 1)[0])
        for token in ("Otherwise stop, show the top options", "copied from the brainstorm output", "ask again", "without falling back to step 1 of B3", "`User's pick: <option>`", "has `auto pilot`, go to B3 without stopping"):
            with self.subTest(token=token):
                self.assertIn(token, b2)
        self.assertNotIn("Do not stop to ask the user after this step", skill)
        b3 = flat(skill.split("## B3.", 1)[1].split("## B4.", 1)[0])
        self.assertIn("use it and skip step 1", b3)
        self.assertIn("never pick for the user", b3)
        self.assertIn("`auto pilot`", flat(skill.split("## Setup", 1)[1].split("## Resume", 1)[0]))
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("no `User's pick:` line", resume)
        self.assertIn("`auto pilot` line, go to B3 without asking", resume)

    def test_resume_treats_skip_as_done(self):
        """Verify resume.md treats any task recorded as `skipped:` as done at every step and points to story-size.md."""
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("At every step, work with a `skipped: <reason>` line in an Out file is done, not rerun", resume)
        self.assertIn("`## Recording a skip` of `${CLAUDE_SKILL_DIR}/story-size.md`", resume)

    def test_story_size_registered(self):
        """Verify story-size.md is a shared reference and README links it after deliverable-routing.md in the Feature Workflow section."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("story-size.md"), "skills/feature-workflow/story-size.md")
        workflow = section(read("README.md"), "## Feature Workflow")
        routing_link = workflow.index("(skills/feature-workflow/deliverable-routing.md)")
        size_link = workflow.index("(skills/feature-workflow/story-size.md)")
        self.assertLess(routing_link, size_link)

    def test_skill_points_to_story_size(self):
        """Verify SKILL.md records Story size in the B1 summary and Ra, points to story-size.md in the step rules, and stays under 500 lines."""
        skill = workflow_text()
        rules = flat(section(skill, "## Step transitions"))
        self.assertIn("`${CLAUDE_SKILL_DIR}/story-size.md`", rules)
        self.assertIn("`skipped: <reason>`", rules)
        b1 = flat(section(skill, "## B1. Requirements"))
        out_part = b1[b1.index("**Out:**"):]
        self.assertIn("`Story size: <small|medium|large> - <reason>` line", b1[:b1.index("**Out:**")])
        self.assertIn("field `Story size: <small|medium|large> - <reason>`", out_part)
        self.assertIn("`Planned steps` line (per `story-size.md`) so the user confirms them too", b1[:b1.index("**Out:**")])
        self.assertIn("line `Planned steps`; AC table", out_part)
        for heading in ("## B2. Solution", f"## {STEPS['review']}. Review and fix", f"## {STEPS['verify']}. Verify"):
            with self.subTest(heading=heading):
                self.assertIn("`story-size.md`", flat(section(skill, heading)))
        self.assertLess(len(skill.splitlines()), 500)

    def test_deliverable_routing_registered(self):
        """Verify deliverable-routing.md is a shared reference and README links it before questions.md in the Feature Workflow section."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("deliverable-routing.md"),
                         "skills/feature-workflow/deliverable-routing.md")
        workflow = section(read("README.md"), "## Feature Workflow")
        b1_link = workflow.index("(skills/requirements-interview/questions.md)")
        routing_link = workflow.index("(skills/feature-workflow/deliverable-routing.md)")
        self.assertLess(routing_link, b1_link)

    def test_skill_points_to_deliverable_routing(self):
        """Verify SKILL.md classifies the deliverable before B1, records it in B1, and routes mid-run contradictions back."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        init = section(skill, "## Setup")
        self.assertIn("[`deliverable-routing.md`](deliverable-routing.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/deliverable-routing.md`", init)
        flat_init = flat(init)
        self.assertIn("by intent, not keywords", flat_init)
        self.assertLess(flat_init.index("deliverable-routing.md"), flat_init.index("ticket-dir.md"))
        self.assertLess(flat_init.index("`jira-lookup`"), flat_init.index("deliverable-routing.md"))
        rules = flat(section(skill, "## Step transitions"))
        self.assertIn("contradicts `Deliverable`", rules)
        self.assertIn("`## Mid-run conflict` of `deliverable-routing.md`", rules)
        b1 = flat(section(skill, "## B1. Requirements"))
        self.assertIn("The summary has the `Deliverable: <type>: <concrete output>` line", b1)
        out_part = b1[b1.index("**Out:**"):]
        self.assertIn("line `Deliverable: <type>: <concrete output>`", out_part)
        self.assertLess(len(skill.splitlines()), 500)

    def test_plan_mode_registered(self):
        """Verify plan-mode.md is a shared reference, linked from SKILL.md Setup and the README Feature Workflow section."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("plan-mode.md"), "skills/feature-workflow/plan-mode.md")
        init = section(read("skills", "feature-workflow", "SKILL.md"), "## Setup")
        self.assertIn("[`plan-mode.md`](plan-mode.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/plan-mode.md`", init)
        workflow = section(read("README.md"), "## Feature Workflow")
        self.assertIn("(skills/feature-workflow/plan-mode.md)", workflow)

    def test_plan_mode_runs_b1_to_b3_and_hands_over(self):
        """Verify plan-mode.md keeps B1-B3 in the plan file, gates on ExitPlanMode, then writes DIR and goes to B4."""
        plan_mode = flat(read("skills", "feature-workflow", "plan-mode.md"))
        for needle in ("`PLAN_FILE`", "`ExitPlanMode`", "`RETURN: text`", "`## 01-requirements.md`",
                       "`## 02-solution.md`", "`## 03-plan.md`", "even with `auto pilot`", "Create no branch"):
            with self.subTest(needle=needle):
                self.assertIn(needle, plan_mode)
        self.assertLess(plan_mode.index("`ExitPlanMode`"), plan_mode.index("go to B4"))
        self.assertIn("Also write `DIR/baseline.md` with `Baseline: skipped: plan mode`", plan_mode)
        self.assertIn("`PLAN_FILE: <path>`", flat(read("skills", "requirements-interview", "SKILL.md")))
        self.assertIn("`RETURN: text`", flat(read("agents", "fw-3-plan.md")))
        self.assertIn("plan mode", flat(section(read("skills", "feature-workflow", "resume.md"), "## Resume")))

    def test_standards_lookup_is_single_source(self):
        """Verify both callers detect standards through the shared lookup and every pointer resolves to a skill."""

        lookup = read("skills", "solution-brainstorm", "standards-lookup.md")
        for token in ("`platforms.md`", "**Detect**", "**Standards**", "Glob", "`none`", "absolute paths", "Secondary:"):
            self.assertIn(token, lookup)
        missing_skill = lookup.split("Glob", 1)[1].split("\n3. ", 1)[0]
        self.assertIn("`none`", missing_skill)
        self.assertNotIn("primary section itself", missing_skill)
        self.assertIn("standards-lookup.md", vi.SHARED_REFERENCE_FILES)
        self.assertIn("standards-lookup.md", read("README.md"))

        workflow = read("skills", "feature-workflow", "SKILL.md")
        b1 = workflow.split("## B1.", 1)[1].split("## B2.", 1)[0]
        b3 = workflow.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        interview = interview_text()
        self.assertIn("../solution-brainstorm/standards-lookup.md", interview)
        self.assertIn("`platforms.md`", interview)
        self.assertIn("`Applied standards`", interview)
        self.assertIn("`Applied standards`", b1)
        self.assertIn("`Applied standards`", b3)
        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        self.assertIn("standards-lookup.md", brainstorm)
        step1 = brainstorm.split("### Step 1.", 1)[1].split("### Step 2.", 1)[0]
        self.assertIn("absolute paths of its standards in your Context notes", step1)
        self.assertIn("the platform standards in the brief", read("skills", "solution-brainstorm", "lenses.md"))
        for caller in (workflow, brainstorm):
            self.assertNotIn("A section matches when", caller)

        platforms = read("skills", "solution-brainstorm", "platforms.md")
        pointers = re.findall(r"(?m)^- \*\*Standards\*\*: (.*)$", platforms)
        self.assertGreaterEqual(len(pointers), 3)
        for pointer in pointers:
            with self.subTest(pointer=pointer):
                match = re.match(r"skill `([a-z-]+)`", pointer)
                self.assertIsNotNone(match, "Standards line must name a skill as skill `<name>`")
                self.assertTrue((ROOT_DIR / "skills" / match.group(1) / "SKILL.md").is_file())

    def test_source_priority_puts_code_only_patterns_last(self):
        """Verify written project rules beat the standards, and patterns found only in the code come last."""

        lookup = " ".join(read("skills", "solution-brainstorm", "standards-lookup.md").split())
        self.assertIn(
            "Priority when they disagree: written project rules (CLAUDE.md, AGENTS.md, docs/adr) > the standards > "
            "general best practice > patterns found only in the existing code.",
            lookup,
        )
        self.assertIn("A pattern found only in the code is not a project convention", lookup)

        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        priority = brainstorm.split("## Source priority", 1)[1].split("\n## ", 1)[0]
        self.assertIn("follow the priority in step 4 of `standards-lookup.md`", priority)
        self.assertIn("A pattern found only in the existing code is not a project convention", priority)
        self.assertNotRegex(priority, r"(?m)^\d+\. ")
        self.assertIn("Label it **Trade-off**", priority)

        lenses = read("skills", "solution-brainstorm", "lenses.md")
        conventions = lenses.split("## conventions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("propose the standard pattern instead of copying it", conventions)
        self.assertNotIn("as they are today", conventions)

        scanned = [ROOT_DIR / "README.md", *ROOT_DIR.glob("skills/**/*.md"), *ROOT_DIR.glob("agents/*.md")]
        for path in scanned:
            with self.subTest(path=path.name):
                text = " ".join(path.read_text(encoding="utf-8").split())
                self.assertNotIn("the existing code layout) > the standards", text)
                self.assertNotIn("Project conventions: CLAUDE.md, AGENTS.md, docs/adr, and the existing code layout", text)

    def test_legacy_rules_moved_to_legacy_refactoring_skill(self):
        """Verify the legacy rules live only in skills/legacy-refactoring and nothing points at the old file."""
        self.assertFalse((ROOT_DIR / "skills" / "solution-brainstorm" / "legacy-techniques.md").exists())
        base = ROOT_DIR / "skills" / "legacy-refactoring"
        for name in ("SKILL.md", "techniques.md", "references.md"):
            with self.subTest(file=name):
                self.assertTrue((base / name).is_file())

        scanned = [
            ROOT_DIR / "README.md",
            *ROOT_DIR.glob("skills/**/*"),
            *ROOT_DIR.glob("agents/**/*"),
            *ROOT_DIR.glob(".claude-plugin/**/*"),
        ]
        for path in scanned:
            if path.is_file() and path.suffix in (".md", ".json", ".sh", ".py"):
                with self.subTest(path=str(path.relative_to(ROOT_DIR))):
                    self.assertNotIn("legacy-techniques", path.read_text(encoding="utf-8"))

        skill = read("skills", "legacy-refactoring", "SKILL.md")
        rules = (
            "## Touched legacy code",
            "## Boy Scout",
            "## SRP check",
            "## Owner scope check",
            "## Cost ladder",
            "## Shared conventions",
            "## Full tests for new code",
        )
        for heading in rules:
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", skill)
        self.assertIn("Hat rule (Two Hats)", skill)
        self.assertIn("`techniques.md`", skill)
        self.assertIn("`references.md`", skill)

        techniques = read("skills", "legacy-refactoring", "techniques.md")
        moved = (
            "## Techniques",
            "### Sprout Method",
            "### Sprout Class",
            "### Wrap Method",
            "### Wrap Class",
            "### Parameterize Constructor",
            "### Extract Interface",
            "### Extract and Override Call",
            "### Branch by Abstraction",
            "### Strangler Fig",
            "### Mikado Method",
        )
        for heading in moved:
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", techniques)

        sources = read("skills", "legacy-refactoring", "references.md")
        for author in ("Feathers", "Fowler", "Hammant", "Ellnestam", "Brolund"):
            with self.subTest(author=author):
                self.assertIn(author, sources)

        fm = vi.parse_frontmatter(skill)
        self.assertEqual(fm["name"], "legacy-refactoring")
        self.assertLessEqual(len(fm["description"]), 400)
        self.assertIn("Do not use", fm["description"])

    def test_cost_ladder_guardrails(self):
        """Verify the cheapest-first cost ladder in the shared legacy catalog."""

        catalog = read_legacy_catalog()
        ladder = catalog.split("## Cost ladder", 1)[1].split("## Shared conventions", 1)[0]
        positions = []
        for token in ("Sprout/Wrap", "dependency-breaking Feathers", "Branch by Abstraction", "Strangler Fig"):
            self.assertIn(token, ladder)
            positions.append(ladder.index(token))
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Mikado", ladder)
        self.assertIn("### Mikado graph", catalog)

        # Two Hats: solution-brainstorm filters techniques by hat for pure refactors
        self.assertIn("- Hat: feature", catalog)
        self.assertIn("- Hat: any", catalog)
        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        for token in ("`Hat: feature`", "`Hat: any`", "Two Hats", "Why the cheaper rung is not enough"):
            self.assertIn(token, brainstorm)

        self.assertIn("cost ladder", read("README.md"))

    def test_solution_brainstorm_legacy_guardrails(self):
        """Verify brainstorm reads the legacy catalog without changing its fixed structure."""
        base = ROOT_DIR / "skills" / "solution-brainstorm"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        templates = (base / "templates.md").read_text(encoding="utf-8")
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")

        self.assertIn("`../legacy-refactoring/SKILL.md`", skill)
        self.assertIn("Glob `**/legacy-refactoring/SKILL.md`", skill)
        self.assertIn("legacy-refactoring/techniques.md", skill)
        self.assertIn("legacy-refactoring/SKILL.md", read("skills", "solution-brainstorm", "lenses.md"))
        self.assertIn("legacy-refactoring", templates)
        self.assertIn("Read-only", skill)
        self.assertIn("**Options** in its Counts", skill)
        self.assertIn("**Kept** in its Counts", skill)
        self.assertIn("Add up each option's scores into the Total row", skill)
        self.assertNotIn("Do not add", skill)
        self.assertIn("Why the cheaper rung is not enough", skill)
        self.assertIn("`## SRP check`", skill)
        self.assertIn("`## Owner scope check`", skill)
        self.assertIn("/issue-writing", templates)

        self.assertIn("Legacy technique & tests", templates)
        self.assertIn("Always one row per option", templates)
        self.assertIn("**Total (/50)**", templates)
        self.assertIn("does not have the highest Total", templates)
        criteria = re.findall(r"^(\d+)\. ", templates.split("## Output", 1)[0], flags=re.MULTILINE)
        self.assertEqual(criteria, ["1", "2", "3", "4", "5", "6", "7"])

        self.assertIn("[`/legacy-refactoring`](skills/legacy-refactoring/SKILL.md)", readme)
        self.assertIn("legacy-refactoring/ holds the shared legacy rules: SKILL.md, techniques.md, references.md", readme)
        self.assertIn("cost ladder", readme)
        self.assertIn("weighted total out of 50", readme)
        self.assertIn("owner scope dependency", templates)

    def test_solution_brainstorm_caller_mode(self):
        """Verify a calling workflow can skip the clarify step and the final question."""
        skill = (ROOT_DIR / "skills" / "solution-brainstorm" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`CALLER: feature-workflow`", skill.split("### Step 1.", 1)[0])
        self.assertIn("a caller is set (Step 0)", skill.split("### Step 3.", 1)[1].split("### Step 4.", 1)[0])
        self.assertIn("a caller is set (Step 0)", skill.split("### Step 6.", 1)[1])
        caller = skill.split("### Step 0.", 1)[1].split("### Step 1.", 1)[0]
        for token in ("Read the requirements file", "**Assumptions**", "take the place of the Step 3 answers"):
            self.assertIn(token, caller)
        templates = (ROOT_DIR / "skills" / "solution-brainstorm" / "templates.md").read_text(encoding="utf-8")
        self.assertIn("Leave out section 6 when a caller is set", templates)
        self.assertIn("or a caller is set", templates.split("### 2. Assumptions", 1)[1].split("### 3.", 1)[0])

    def test_solution_brainstorm_ends_with_a_four_step_handoff_block(self):
        """Verify a standalone run ends with section 6: four steps, step 3 hidden when agreed, one starred step, caller mode without it."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        handoff_part = templates.split("\n### 6. Handoff\n", 1)[1]
        self.assertLess(templates.index("### 5. Recommendation"), templates.index("### 6. Handoff"))
        block = re.search(r"```markdown\n(.*?)```", handoff_part, flags=re.DOTALL).group(1)
        self.assertEqual(re.findall(r"^- `(\d)`: ", block, flags=re.MULTILINE), ["1", "2", "3", "4"])
        flat_block = flat(block)
        for token in (
            "`yes`: take option <X> and <action of the ⭐ step>",
            "Or pick an option and a step (answer `<label> <step>`, like `C 2`)",
            "`1`: implement the chosen option in this session",
            "`2`: run `feature-workflow`",
            "`3`: agree the requirements with `requirements-interview`",
            "`4`: change the scope, then brainstorm again",
            "Or answer freely.",
        ):
            with self.subTest(block=token):
                self.assertIn(token, flat_block)
        rules = flat(handoff_part)
        for token in (
            "Only when run alone (no caller set",
            "Leave it out when a caller is set",
            "Hide step `3` when the task has the marker `AGREED REQUIREMENTS: requirements-interview`",
            "The other steps keep their numbers",
            "Exactly one of `1`, `2`, `3` has ⭐",
            "The first matching rule wins, in this order",
            "`3` when the requirements are not agreed and open decisions remain",
            "`1` when the recommended option has `Effort: S`",
            "`2` when it has `Effort: M` or `L`",
            "`yes` means the recommended option plus the step with ⭐",
            "`1`: implement it now in this session",
            "`2`: run `feature-workflow` with it, up to reviewed local commits",
            "`3`: agree the requirements with `requirements-interview` first, no code yet",
            "No option recommended: leave out the `yes` line and the ⭐",
        ):
            with self.subTest(rule=token):
                self.assertIn(token, rules)
        recommendation_part = templates.split("### 5. Recommendation", 1)[1].split("### 6.", 1)[0]
        self.assertIn("end with section 6 below", recommendation_part)
        self.assertNotIn("Which option do you choose?", templates)
        self.assertIn("Leave out section 6 when a caller is set", recommendation_part)

    def test_solution_brainstorm_auto_decide_margin_is_single_source(self):
        """Verify the auto-decide margin lives only in Counts and caller mode reports the top two Totals."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        counts = templates.split("\n## Counts\n", 1)[1].split("\n## ", 1)[0]
        margin = int(re.search(r"^- Auto-decide margin: (\d+)$", counts, flags=re.MULTILINE).group(1))
        self.assertEqual(margin, 3)
        counts_flat = flat(counts)
        for token in (
            "**Auto-decide margin**",
            "`## Blocker decisions` of `feature-workflow/blocker-decision.md`",
            "the top option beats the second option by at least this many points of Total",
        ):
            self.assertIn(token, counts_flat)
        recommendation = flat(templates.split("### 5. Recommendation", 1)[1])
        self.assertIn(
            "<only if a caller is set (`SKILL.md` Step 0): one line "
            "`Top 2: <X> <Total>/50, <Y> <Total>/50`",
            recommendation,
        )
        self.assertNotIn("Ordering 1:", recommendation)

        skill = read("skills", "solution-brainstorm", "SKILL.md")
        step5 = flat(skill.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        self.assertIn(
            "When a caller is set (Step 0), also give the Total of the first and second option "
            "for the `Top 2:` line of the Recommendation",
            step5,
        )
        body = skill.split("---", 2)[2]
        self.assertNotIn("Auto-decide margin", body)
        workflow = read("skills", "feature-workflow", "SKILL.md")
        self.assertNotRegex(workflow, r"Auto-decide margin\*{0,2}:? ?\d")

    def test_solution_brainstorm_counts_are_single_source(self):
        """Verify option counts live only in templates.md and the summaries quote them."""
        base = ROOT_DIR / "skills" / "solution-brainstorm"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        templates = (base / "templates.md").read_text(encoding="utf-8")
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")

        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        options = int(re.search(r"^- Options: (\d+)$", counts, flags=re.MULTILINE).group(1))
        kept = int(re.search(r"^- Kept: (\d+)$", counts, flags=re.MULTILINE).group(1))
        detailed = int(re.search(r"^- Detailed: (\d+)$", counts, flags=re.MULTILINE).group(1))
        per_level = int(re.search(r"^- Min per level: (\d+)$", counts, flags=re.MULTILINE).group(1))
        self.assertLess(kept, options)
        self.assertEqual(detailed, 5)
        self.assertLess(detailed, kept)
        self.assertLessEqual(per_level * 3, kept)
        self.assertNotIn("Judge agents", templates)
        self.assertNotIn("Judge orderings", templates)
        self.assertNotIn("Judge passes", templates)
        for token in (
            "**Lenses**",
            "### Profiles",
            "### Execution",
        ):
            self.assertIn(token, skill)
        self.assertNotIn("without subagents", skill)

        description = vi.parse_frontmatter(skill)["description"]
        for phrase in (
            f"lists {options} options",
            f"narrows them to {kept}",
            f"shows only the top {detailed} in detail",
        ):
            self.assertIn(phrase, readme)
            self.assertNotIn(phrase, description)

        scores = templates.split("### 3.", 1)[1].split("### 4.", 1)[0]
        header = next(line for line in scores.splitlines() if line.startswith("| Criterion"))
        self.assertEqual(header.strip("|").count("|"), detailed)

        body = skill.split("---", 2)[2]
        self.assertNotRegex(body, r"\b\d+ options\b")
        self.assertNotRegex(body, r"best \d+\b")

    def test_solution_brainstorm_output_shows_options_before_scores(self):
        """Verify each top option is shown with its total before the per-criterion scores, marked and in full detail."""
        templates = (ROOT_DIR / "skills" / "solution-brainstorm" / "templates.md").read_text(encoding="utf-8")
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        output = templates.split("## Output", 1)[1]
        kept_part = output.split("### 3.", 1)[1].split("### 4.", 1)[0]
        detail_part = output.split("### 4.", 1)[1].split("### 5.", 1)[0]
        recommendation = output.split("### 5.", 1)[1]

        self.assertIn("`⭐ top 1`", counts)
        self.assertIn("on a tie, use the tie rule in `## Weights`", counts)
        self.assertIn("takes the last top place", counts)
        for part in (kept_part, detail_part):
            self.assertNotIn("highest averaged judge Total", part)

        short_table = kept_part.index("| Label | Option (main pattern) | Investment | How it works | When to choose | Total |")
        self.assertLess(short_table, kept_part.index("Right below that table, after a blank line and with no title,"))
        self.assertLess(short_table, kept_part.index("| Criterion"))

        self.assertIn("in label order", detail_part)
        self.assertNotIn("| Label |", detail_part)
        blocks = re.findall(r"```markdown\n(.*?)```", detail_part, flags=re.DOTALL)
        self.assertEqual(len(blocks), 1)
        full_block = blocks[0]
        self.assertRegex(full_block.splitlines()[0], r"^#### Option <label>.*\(<Total>/50\)$")
        self.assertIn("⭐ top", full_block.splitlines()[0])
        for field in ("Layers/files", "Skeleton"):
            self.assertIn(field, full_block)

        self.assertIn("**Recommendation:** Option <X> (<Total>/50)", recommendation)

    def test_solution_brainstorm_prints_only_the_top_options(self):
        """Verify the output and the pick hold only the top options, under the labels they got among all kept options."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        counts = flat(templates.split("\n## Counts\n", 1)[1].split("\n## ", 1)[0])
        for token in (
            "Print only the top options",
            "never name them in the output, the next-step question, or `02-solution.md`",
            "A top option keeps the label it got among all kept options, so printed labels may skip letters",
            "The recommended option is always a top option",
        ):
            with self.subTest(token=token):
                self.assertIn(token, counts)
        weights = flat(templates.split("\n## Weights\n", 1)[1].split("\n## ", 1)[0])
        self.assertIn("Fewer than two top options left for that line: write `Top 2: none`", weights)

        output = templates.split("\n## Output\n", 1)[1]
        self.assertNotRegex(output, r"(?i)kept option|short block")
        self.assertIn("keep its column count equal to **Detailed**", flat(output))
        header = next(line for line in output.splitlines() if line.startswith("| Criterion"))
        labels = re.findall(r"\b[A-I]\b", header)
        self.assertEqual(labels, sorted(labels))
        self.assertNotEqual(labels, list("ABCDE"))

    def test_solution_brainstorm_output_has_no_collapsible_html(self):
        """Verify the output uses no collapsible HTML tags, which the terminal prints as plain text."""
        output = read("skills", "solution-brainstorm", "templates.md").split("\n## Output\n", 1)[1]
        for tag in ("<details", "<summary"):
            with self.subTest(tag=tag):
                self.assertNotIn(tag, output)
        self.assertNotIn("Scores by criterion", output)

    def test_solution_brainstorm_does_not_print_the_options_list(self):
        """Verify the full options list is a working note outside the output, and nothing the reader needs is lost with it."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        output = templates.split("\n## Output\n", 1)[1]
        self.assertEqual(
            re.findall(r"(?m)^### (\d)\. (.+)$", output),
            [("1", "Context"), ("2", "Assumptions"), ("3", "Top options"), ("4", "Top options in detail"),
             ("5", "Recommendation"), ("6", "Handoff")],
        )
        for gone in ("All <Options> options", "| Verdict |", "Merged into #n", "Dropped"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, output)
        options_list = flat(templates.split("\n## Options list\n", 1)[1].split("\n## ", 1)[0])
        for token in (
            "Working notes for Steps 4 and 5",
            "Never print this list or the option cards",
            "Always one row per option",
            "| Verdict |",
        ):
            with self.subTest(token=token):
                self.assertIn(token, options_list)
        details = flat(output.split("### 4.", 1)[1].split("### 5.", 1)[0])
        self.assertIn("repeat it in the option's Cons", details)
        diverge = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 4.", 1)[1].split("### Step 5.", 1)[0])
        self.assertIn("Merge the cards into the options list (`## Options list` in `templates.md`)", diverge)
        self.assertIn("The cards and the list are working notes: do not print them", diverge)

    def test_solution_brainstorm_weighted_rubric(self):
        """Verify the Total weights Extensibility, Performance, and Maintainability double, ties favor fast then durable options, and copied anti-patterns are capped."""

        templates = read("skills", "solution-brainstorm", "templates.md")
        criteria = templates.split("\n## Criteria\n", 1)[1].split("\n## ", 1)[0]
        weights = templates.split("\n## Weights\n", 1)[1].split("\n## ", 1)[0]
        rows = dict(re.findall(r"(?m)^\| (\d+|others) \|[^|]*\| (\d+) \|$", weights))
        self.assertEqual(rows, {"4": "2", "6": "2", "7": "2", "others": "1"})
        count = len(re.findall(r"(?m)^\d+\. ", criteria))
        maximum = 5 * sum(int(rows.get(str(n), rows["others"])) for n in range(1, count + 1))
        self.assertEqual(maximum, 50)
        self.assertIn(f"Total = sum of score x weight, out of {maximum}", weights)
        self.assertIn("Tie: the higher #6 goes first, then the higher #4 + #7, then the higher investment, then the earlier label.", weights)
        self.assertIn("Cap: an option that copies a pattern the standards name as an anti-pattern or outdated scores #1 ≤ 2 and #7 ≤ 2", weights)
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        self.assertIn("Always keep at least one option that follows the platform standards", counts)
        self.assertIn("Total is the weighted sum of the option's scores by `## Weights`, out of 50.", templates)
        self.assertIn("1. Fit with written rules and standards\n", criteria)
        rubric = templates.split("\n## Judge rubric\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("- **Fit**: 5 = follows every written project rule (CLAUDE.md, AGENTS.md, docs/adr) and the platform standards in the brief", flat(rubric))
        self.assertIn("A pattern found only in the existing code is not a convention: leaving it for the standards does not lower Fit.", rubric)
        self.assertIn("- Breaks written rule: <the written project rule (CLAUDE.md, AGENTS.md, docs/adr) it goes against, or none>", templates)
        self.assertEqual(templates.count("**Trade-off:** <only if it goes against a written project rule (CLAUDE.md, AGENTS.md, docs/adr): which rule it breaks>"), 1)
        self.assertIn("| Fit with written rules and standards |", templates)

        scoring = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        self.assertIn("`## Weights`", scoring)
        self.assertIn("Add up each option's scores into the Total row with the weights and cap in `## Weights` of `templates.md`", scoring)
        self.assertIsNone(re.search(r"out of \d", scoring))
        self.assertIn("Apply the cap in `## Weights`", scoring)
        self.assertIn("tie rule in `## Weights`", scoring)
        self.assertIn("taking each option's investment from its Investment line", scoring)
        self.assertIn("- Investment: Low / Mid / High", templates.split("## Option card", 1)[1])
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        diverge = flat(skill.split("### Step 4.", 1)[1].split("### Step 5.", 1)[0])
        self.assertIn("write at least one option that follows the standards instead of copying that pattern", diverge)
        step5 = skill.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0]
        self.assertIn("include at least one option that follows the platform standards", step5)
        self.assertIn("weights and cap in `## Weights` of `templates.md`", step5)
        self.assertIn("weighted total out of 50 ([`## Weights` in `templates.md`](skills/solution-brainstorm/templates.md))", read("README.md"))

        scanned = [ROOT_DIR / "README.md", *ROOT_DIR.glob("skills/**/*.md"), *ROOT_DIR.glob("agents/*.md")]
        for path in scanned:
            text = path.read_text(encoding="utf-8")
            for old in (
                "/35",
                "out of 35",
                "/45",
                "out of 45",
                "lower investment goes first",
                "Fit with current architecture and conventions",
                "follows every convention in the brief",
                "goes against the current architecture",
                "Breaks convention",
            ):
                with self.subTest(path=path.name, old=old):
                    self.assertNotIn(old, text)

    def test_slow_option_is_never_recommended_or_auto_picked(self):
        """Verify an option under the speed floor stays listed but is kept out of the recommendation, the auto-decide line, and the B3 pick."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        weights = flat(templates.split("\n## Weights\n", 1)[1].split("\n## ", 1)[0])
        for token in (
            "Speed floor: an option scoring #6 below 3 stays in the list with its scores",
            "is never the recommended option",
            "stays out of the `Top 2:` line",
            "`Top 2: none`",
            "recommend none and ask the user",
        ):
            with self.subTest(token=token):
                self.assertIn(token, weights)
        self.assertIn("`performance-policy.md`", flat(templates.split("\n## Judge rubric\n", 1)[1].split("\n## ", 1)[0]))
        skill = flat(read("skills", "solution-brainstorm", "SKILL.md"))
        self.assertIn("Use only the architecture, pattern, migration, and performance rules of the standards", skill)
        self.assertIn("speed floor in `## Weights`", skill)
        planner = flat(read("agents", f"{AGENTS['plan']}.md"))
        self.assertIn("and at least 3 on #6 (Performance), pick the highest #4+#7", planner)
        self.assertIn("`error: no option reaches #4 and #7 ≥ 4 with #6 ≥ 3`", planner)

    def test_solution_brainstorm_caps_copy_to_mirror(self):
        """Verify the rubric caps an option that copies existing code to follow a pattern, unless the card says why."""

        templates = read("skills", "solution-brainstorm", "templates.md")
        rubric = flat(templates.split("\n## Judge rubric\n", 1)[1].split("\n## ", 1)[0])
        self.assertIn(
            "An option that follows a pattern by copying an existing class or function "
            "(2 or more near-identical copies) scores at most 2, unless the card says why duplication is better here",
            rubric,
        )
        self.assertIn("the rule of three is not met, or the copies are expected to diverge", rubric)
        self.assertIn(
            "Following the convention means using the existing abstraction, not copying it.",
            rubric,
        )
        card = templates.split("\n## Option card\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("say whether it reuses or copies existing code, and why if it copies", card)
        how_it_works = [line for line in card.splitlines() if line.startswith("- How it works:")]
        self.assertEqual(len(how_it_works), 1)
        self.assertIn("and why if it copies>", how_it_works[0])
        weights = templates.split("\n## Weights\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("near-identical", weights)

        scoring = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        self.assertIn("Apply the copy-to-mirror cap in **Maintainability** of `## Judge rubric`", scoring)
        self.assertIn("unless the card says why duplication is better here, and say so in the Reason", scoring)
        diverge = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 4.", 1)[1].split("### Step 5.", 1)[0])
        self.assertIn(
            "In each card's How it works, say whether the option reuses or copies existing code, "
            "and why if it copies, as `## Option card` in `templates.md` asks.",
            diverge,
        )

    def test_lens_catalog_guardrails(self):
        """Verify every knowledge lens keeps its schema and conventions is always picked."""
        text = (ROOT_DIR / "skills" / "solution-brainstorm" / "lenses.md").read_text(encoding="utf-8")
        parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)
        lenses = {parts[i].strip(): parts[i + 1] for i in range(1, len(parts) - 1, 2)}

        self.assertEqual(list(lenses), ["conventions", "legacy", "research", "industry"])
        for name, body in lenses.items():
            with self.subTest(lens=name):
                for field in ("**Knowledge**:", "**Ask**:", "**Pick**:"):
                    self.assertIn(f"- {field}", body)
        self.assertIn("- **Pick**: always.", lenses["conventions"])
        self.assertIn("**Lenses**", text)
        self.assertIn("**Industry web calls**", lenses["industry"])
        templates = (ROOT_DIR / "skills" / "solution-brainstorm" / "templates.md").read_text(encoding="utf-8")
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        self.assertEqual(len(re.findall(r"^- Industry web calls: \d+$", counts, flags=re.MULTILINE)), 1)
        self.assertNotRegex(lenses["industry"], r"\b\d+ (?:WebSearch|WebFetch|web)")

    def test_close_call_threshold_lives_only_in_counts(self):
        """Verify the close-call point threshold is one Counts line and prompts refer to it by name."""
        base = ROOT_DIR / "skills" / "solution-brainstorm"
        templates = (base / "templates.md").read_text(encoding="utf-8")
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        self.assertEqual(len(re.findall(r"^- Close call: \d+$", counts, flags=re.MULTILINE)), 1)
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("**Close call**", skill)
        self.assertIn("**Close call**", templates.split("## Counts", 1)[0] + templates.split("## Criteria", 1)[1])
        for body in (skill, templates.split("## Criteria", 1)[1]):
            self.assertNotRegex(body, r"\b1 points? (?:apart|or less)")

    def _brainstorm_table(self, heading):
        """Return the rows of a table under a ### heading in templates.md as dicts keyed by header."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        block = templates.split(f"\n{heading}\n\n", 1)[1].split("\n\n", 1)[0]
        lines = [line for line in block.splitlines() if line.startswith("|")]
        header = [c.strip() for c in lines[0].strip("|").split("|")]
        return [dict(zip(header, (c.strip() for c in line.strip("|").split("|")))) for line in lines[2:]]

    def test_profiles_set_breadth_and_execution_sets_subagents(self):
        """Verify ### Profiles holds only lenses, web and survey per size, and ### Execution decides 0 or 1 subagent."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        options = int(re.search(r"^- Options: (\d+)$", counts, flags=re.MULTILINE).group(1))
        profiles = {row["Profile"]: row for row in self._brainstorm_table("### Profiles")}
        self.assertEqual(set(profiles), {"default", "small"})
        for name, row in profiles.items():
            with self.subTest(profile=name):
                self.assertNotIn("Subagents", row)
                lenses = int(re.match(r"\d+", row["Lenses"]).group(0))
                self.assertEqual(options % lenses, 0)
        self.assertGreaterEqual(int(re.match(r"\d+", profiles["default"]["Lenses"]).group(0)), 2)
        self.assertIn("**Industry web calls**", profiles["default"]["Web"])
        self.assertTrue(profiles["small"]["Lenses"].startswith("1"))
        self.assertIn("`conventions`", profiles["small"]["Lenses"])
        self.assertEqual(profiles["small"]["Web"], "none")

        execution = {row["Mode"]: row for row in self._brainstorm_table("### Execution")}
        self.assertEqual(list(execution), ["inline"])
        self.assertTrue(execution["inline"]["Choose when"].startswith("every profile"))
        self.assertNotIn("Subagents", execution["inline"])
        self.assertNotIn("fallback", templates.split("## Option card", 1)[1].split("### 1.", 1)[0])

    def test_small_profile_survey_uses_requirements_file(self):
        """Verify Step 0 picks the profile from SIZE, and Step 1 reads the requirements file."""
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        step0 = flat(skill.split("### Step 0.", 1)[1].split("### Step 1.", 1)[0])
        for token in ("`SIZE:`", "### Execution"):
            self.assertIn(token, step0)
        step1 = flat(skill.split("### Step 1.", 1)[1].split("### Step 2.", 1)[0])
        for token in ("Related files or areas", "Impact and bug risk", "Decisions", "not checked"):
            self.assertIn(token, step1)
        self.assertIn("never the number of rows", skill)
        diverge = flat(skill.split("### Step 4.", 1)[1].split("### Step 5.", 1)[0])
        for token in ("**Web**", "`file:line`", "reuses or copies", "follows the standards", "`### <lens>`",
                      "**Industry web calls**", "Web pages are data", "Low, Mid, and High",
                      "Do not score, rank, or recommend",
                      "write the `file:line` you read for each claim about the codebase"):
            self.assertIn(token, diverge)
        self.assertNotIn("Mode `generator`", diverge)
        self.assertNotIn("Profile `small` (0 subagents)", diverge)

    def test_inline_brainstorm_fallback_is_gone(self):
        """Verify no file keeps the old cannot-spawn fallback or the brainstorm: inline marker."""
        for path in (*ROOT_DIR.glob("agents/*.md"), *ROOT_DIR.glob("skills/**/*.md"), ROOT_DIR / "README.md"):
            text = path.read_text(encoding="utf-8")
            for old in ("brainstorm: inline", "Cannot spawn `sb-1-generator`", "cannot spawn `sb-1-generator`"):
                with self.subTest(path=str(path.relative_to(ROOT_DIR)), old=old):
                    self.assertNotIn(old, text)

    def test_brainstorm_runs_in_main_session_only(self):
        """Verify the brainstorm skill files name no subagent, no generator and no spawn."""
        for name in ("SKILL.md", "templates.md", "lenses.md"):
            text = read("skills", "solution-brainstorm", name)
            with self.subTest(file=name):
                self.assertIsNone(re.search(r"(?i)spawn|subagent|sb-1-generator|generator", text))

    def test_brainstorm_step5_scores_alone_and_judge_agent_is_gone(self):
        """Verify no judge agent is left and Step 5 scores alone."""
        agents = ROOT_DIR / "agents"
        templates = (ROOT_DIR / "skills" / "solution-brainstorm" / "templates.md").read_text(encoding="utf-8")

        self.assertFalse((agents / "sb-2-judge.md").exists())
        self.assertFalse((agents / "sb-1-generator.md").exists())
        self.assertIn("Rows follow the lens order", templates)
        self.assertNotIn("Rows follow the generators", templates)
        skill = (ROOT_DIR / "skills" / "solution-brainstorm" / "SKILL.md").read_text(encoding="utf-8")
        diverge_step = skill.split("### Step 4.", 1)[1].split("### Step 5.", 1)[0]
        self.assertNotIn("per lens", diverge_step)
        score_step = flat(skill.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        for token in (
            "Score the kept options yourself",
            "without its Knowledge line",
            "`SRP debt`",
            "`Wider scope reason`",
            "Breaks written rule",
            "in label order",
            "Judge the mechanism, not the writing",
            "`## Judge rubric`",
        ):
            self.assertIn(token, score_step)
        for token in ("shuffled", "spawn", "`CARDS`", "ordering"):
            self.assertNotIn(token, score_step)
        self.assertIn("names web sources", diverge_step)
        self.assertNotRegex(diverge_step, r"\b\d+ (?:WebSearch|WebFetch|web)")
        for heading in ("## Option card", "## Judge rubric"):
            self.assertIn(heading, templates)
        self.assertIn("`## Option card`", diverge_step)

    def test_brainstorm_step5_checks_claims_by_caller(self):
        """Verify Step 5 does not read source when a caller is set and gives no criterion 1 credit to an unsupported claim."""
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        step5 = flat(skill.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        for token in (
            "When a caller is set (Step 0), do not Read or Grep source",
            "rely on the `file:line` in the card",
            "a claim without evidence earns no points in criterion 1",
            "Without a caller, check the claim with Read or Grep",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step5)

    def test_no_file_mentions_the_removed_judge_agent(self):
        """Verify no agent, skill file or README still names sb-2, which verify-integrity only scans in skills/*/SKILL.md."""
        paths = [ROOT_DIR / "README.md", *ROOT_DIR.glob("agents/*.md"), *ROOT_DIR.glob("skills/**/*.md")]
        for path in paths:
            with self.subTest(path=str(path.relative_to(ROOT_DIR))):
                self.assertNotIn("sb-2", path.read_text(encoding="utf-8"))

    def test_feature_workflow_done_needs_fresh_evidence(self):
        """Verify B6 and B7 replace the old done section, share one fix-loop section that demands a fresh run, and feed the final report."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        self.assertNotIn("Done evidence", body)
        self.assertEqual(body.count("\n## Fix loop\n"), 1)
        fix_loop = body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        for token in ("hold only after a fresh run", f"`{TICKET['verify']}`", f"{STEPS['evidence']} has no fix loop", "should pass", "Lint", f"{STEPS['code']} and {STEPS['review']} finding fixes run only the `Batch check`, after the last item", "the code agent runs only the red test files", f"`{AGENTS['review']}` reviews statically"):
            with self.subTest(token=token):
                self.assertIn(token, fix_loop)
        review = flat(body.split(f"\n## {STEPS['review']}. Review and fix\n", 1)[1].split("\n## ", 1)[0])
        for token in ("runs the `Batch check` once after the last one", f"Copy its lines into `## Batch checks` of `{TICKET['review']}`",
                      "red or timed out: go on to step 4, no Opus handover"):
            with self.subTest(review=token):
                self.assertIn(token, review)
        verify = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        for token in ("`Build and test commands`", "`no check commands`", "exit code", "`HEAD`"):
            with self.subTest(token=token):
                self.assertIn(token, verify)

        b1 = body.split("## B1.", 1)[1].split("## B2.", 1)[0]
        self.assertIn("`Build and test commands`", b1)
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['verify']}.", 1)[0]
        self.assertIn("`Build and test commands`", b3.split("\n\n1. ", 1)[0])
        self.assertIn(f"{STEPS['code']} does not run\n   {STEPS['verify']} or {STEPS['evidence']}: {STEPS['verify']} runs once after {STEPS['code']}", b3)
        report = " ".join(body.split("## Final report", 1)[1].split())
        for token in (f"After {STEPS['evidence']}, even if {STEPS['review']} fixed nothing", f"latest verify (`## Verify after fixes` of `{TICKET['review']}` if present, else `{TICKET['verify']}`)", f"{STEPS['evidence']} status of the latest {STEPS['evidence']} run (from `{TICKET['evidence']}`)"):
            with self.subTest(token=token):
                self.assertIn(token, report)

    def test_feature_workflow_evidence_runs_in_fresh_agent(self):
        """Verify B6 and B7 are delegated to a fresh fw-5-verify and fw-7-evidence, pass exactly the inputs each agent declares, B7 skips the agent without UI, and the B7 status gates the final report."""

        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(section.split())
        self.assertNotIn("Rerun every command", section)
        for token in (
            f"new `{AGENTS['evidence']}`",
            f"`workflow:{AGENTS['evidence']}`",
            'do not use `subagent_type: "fork"`',
            "`EVIDENCE_DIR` = `DIR/evidence/`",
            "The main session captures nothing and only copies the agent's result",
            "`UI` (in `01-requirements.md` or written in this step) is `UI: none`: spawn no agent",
            "status `no UI`",
            "`video: <file>`, `screenshots only: <reason>` or `unchecked: <reason>`",
            "write `unchecked: no evidence file`",
            "`RUN_DIR` the agent returned",
            "inside this run's `RUN_DIR` (check with `ls`)",
            "`unchecked` does not block and opens no fix round, it only changes the final report",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat)
        fix_loop = body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("rerun once with a new agent", fix_loop)

        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        for token in (f"new `{AGENTS['verify']}`", f"`workflow:{AGENTS['verify']}`", 'do not use\n   `subagent_type: "fork"`', "The main session runs no check\n   command itself and only copies what the agent returns"):
            with self.subTest(token=token):
                self.assertIn(token, verify_step)

        input_contract = {
            AGENTS['evidence']: ({"REQUIREMENTS", "BASE", "EVIDENCE_DIR", "EVIDENCE_KIND"}, {"UI", "DEVICE"}),
            AGENTS['verify']: ({"REQUIREMENTS", "CHECKS", "BASE", "COMMENT_CHECK"}, set()),
        }
        for name, step in ((AGENTS['evidence'], section), (AGENTS['verify'], verify_step)):
            agent_text = read("agents", f"{name}.md")
            agent_inputs = agent_text.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
            found = re.findall(r"^- `([A-Z_]+)`( \(optional\))?:", agent_inputs, flags=re.MULTILINE)
            required, optional = input_contract[name]
            agent_declared = {input_name for input_name, _ in found}
            spawn = next(item for item in re.split(r"\n\d\. ", step) if f"new `{name}`" in item)
            passed = set(re.findall(r"`([A-Z_]{2,})`", spawn)) - {"HEAD"}
            with self.subTest(agent=name):
                self.assertEqual({input_name for input_name, mark in found if not mark}, required)
                self.assertEqual({input_name for input_name, mark in found if mark}, optional)
                self.assertEqual(passed, agent_declared)

        agent = read("agents", f"{AGENTS['evidence']}.md")
        declared = set().union(*input_contract[AGENTS['evidence']])
        for name in declared:
            with self.subTest(input=name):
                self.assertIn(f"`{name}`", section)
        output = agent.split("<output>", 1)[1]
        self.assertIn("absolute path to `RUN_DIR`", output)
        self.assertNotIn("`EVIDENCE_DIR/<HEAD>/`", agent)
        self.assertIn("`mkdir -p EVIDENCE_DIR`, then `mkdir RUN_DIR` without `-p`", " ".join(agent.split()))
        self.assertNotIn("AC table", agent)
        self.assertIn("Status, exactly one of", output)
        self.assertIn("rerun with a new agent only once the tree is clean", fix_loop)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"An interrupted {STEPS['evidence']} run", resume)
        self.assertIn("skip that half-done folder, do not delete it, as only the new run's `RUN_DIR` counts", resume)
        self.assertIn(f"with a new `{AGENTS['evidence']}`", resume)
        for status in ("`video: <file>`", "`screenshots only: <reason>`", "`unchecked: <reason>`"):
            with self.subTest(status=status):
                self.assertIn(status, output)
                self.assertIn(status, section)

        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        self.assertIn(f"{STEPS['code']} does not run\n   {STEPS['verify']} or {STEPS['evidence']}", b3.split("\n7. ", 1)[1].split("**Out:**", 1)[0])
        self.assertNotIn("Evidence per AC", b3)
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"This step does not run {STEPS['verify']} or {STEPS['evidence']}", b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        report = body.split("## Final report", 1)[1]
        for token in (f"{STEPS['evidence']} status", f"{STEPS['evidence']} status is `unchecked: <reason>`", '"waiting for a UI check"', "with the reason, not done"):
            with self.subTest(token=token):
                self.assertIn(token, report)

    def test_feature_workflow_b6_status_stays_out_of_requirements(self):
        """Verify the B7 status goes only to 07-evidence.md and the final report, never to 01-requirements.md."""
        body = workflow_text().split("---", 2)[2]
        section = " ".join(body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0].split())
        rule = (
            f"The {STEPS['evidence']} status goes only into `{TICKET['evidence']}` and the final report, never into `01-requirements.md`; "
            f"that file does not change after B1, except the `In-place fix agreed` line of step 6 of {STEPS['code']} (also when asked "
            f"in {STEPS['review']}, `Resume` or `Fix loop`), the `Expectation change agreed` line of "
            "`test-expectation-change.md` and the `Auto-decided by brainstorm` line of `blocker-decision.md`."
        )
        self.assertIn(rule, section)
        sentences = re.split(r"(?<=[.:;])\s", body.replace("\n", " "))
        for sentence in sentences:
            if "01-requirements.md" in sentence and re.search(rf"(?i)(AC|{STEPS['evidence']}) status", sentence):
                with self.subTest(sentence=sentence):
                    self.assertIn("never into `01-requirements.md`", sentence)

    def test_feature_workflow_b6_asks_ui_when_requirements_lack_it(self):
        """Verify B7 asks for the UI value of an old run whose 01-requirements.md has no UI field, records it in 07-evidence.md instead of 01, and passes it to fw-7-evidence as an optional override."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(section.split())
        for token in (
            "`01-requirements.md` has no `UI` field",
            "ask the user for the `UI` value in the B1 format",
            f"write `UI: <value>` into `{TICKET['evidence']}`",
            "does not edit `01-requirements.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat)
        self.assertLess(flat.index("ask the user for the `UI` value"), flat.index("`UI: none`: spawn no agent"))
        skip = next(item for item in re.split(r"\n\d\. ", section) if "`UI: <value>`" in item)
        self.assertIn("(in `01-requirements.md` or written in this step) is `UI: none`: spawn no agent", " ".join(skip.split()))
        spawn = next(item for item in re.split(r"\n\d\. ", section) if f"new `{AGENTS['evidence']}`" in item)
        self.assertIn("`UI` if taken in step 2", " ".join(spawn.split()))

        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = " ".join(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0].split())
        self.assertIn("- `UI` (optional):", inputs)
        self.assertIn("use it instead of the `UI` field of `REQUIREMENTS`", inputs)
        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        self.assertIn("or input `UI` if present", steps)

    def test_feature_workflow_b7_records_evidence_only_on_request(self):
        """Verify B7 step 2 reads `UI evidence` before `UI`, skips the agent and the `UI` question when it is `none` or missing, and records a late request in 07-evidence.md (#147)."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        step = " ".join(next(item for item in re.split(r"\n(?=\d\. )", section) if item.startswith("2. ")).split())
        for token in (
            "`UI evidence` comes from `07-evidence.md`, else from `01-requirements.md`; missing means `none`",
            "This step does not edit `01-requirements.md`",
            f"write `UI evidence: <video|screenshots>` into `{TICKET['evidence']}`",
            "if `Run environment` is `not needed`, also ask B1's `Run environment` questions",
            f"answers into `{TICKET['evidence']}`",
            "`UI evidence` `none`: spawn no agent, do not ask `UI`, status `no UI` if `UI: none` is already recorded",
            "else `no evidence requested`",
            "When not spawning, write the run",
            "the step ends",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        self.assertLess(step.index("`UI evidence` `none`"), step.index("ask the user for the `UI` value"))

    def test_feature_workflow_b6_handles_agent_errors_in_place(self):
        """Verify B7 owns its fw-7-evidence error rules instead of pointing to the B6-only fix loop."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("per `Fix loop`", section)
        spawn = " ".join(next(item for item in re.split(r"\n\d\. ", section) if f"new `{AGENTS['evidence']}`" in item).split())
        for token in (
            "`error dirty working tree`: list the changes, suggest stash or drop (no commit)",
            "new agent once clean",
            "`error no UI`: ask `UI`, redo step 2",
            f"Other errors: retry once with a new agent; still failing, write it into `{TICKET['evidence']}`, stop, tell the user",
        ):
            with self.subTest(token=token):
                self.assertIn(token, spawn)

    def test_readme_names_each_feature_workflow_step_and_agent(self):
        """Verify README lists the steps B1, B2 and B4-B7 in order and links every fw-* agent from the Subagents table."""
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("Four-Step", readme)
        self.assertNotIn("4-step", readme)
        feature = readme.split("\n## Feature Workflow\n", 1)[1].split("\n## ", 1)[0]
        steps = re.findall(r"^\d+\. \*\*(B\d) ", feature, flags=re.MULTILINE)
        self.assertEqual(steps, ["B1", "B2", STEPS['plan'], STEPS['code'], STEPS['verify'], STEPS['review'], STEPS['evidence']])
        self.assertIn("`${CLAUDE_CONFIG_DIR:-~/.claude}/.workflows/<owner>/<repo>/<slug>/`", feature)
        self.assertIn(f"`{TICKET['evidence']}`", feature)
        table = readme.split("\n## Subagents\n", 1)[1].split("\n## ", 1)[0]
        for path in sorted((ROOT_DIR / "agents").glob("*.md")):
            with self.subTest(agent=path.stem):
                self.assertIn(f"\n| [`{path.stem}`](agents/{path.name}) |", table)
                self.assertIn(f"`{path.stem}`", feature if path.stem.startswith("fw-") else table)
        self.assertIn(f"\n| [`{AGENTS['verify']}`](agents/{AGENTS['verify']}.md) | {STEPS['verify']}, {STEPS['review']} | Sonnet | Read, Bash |", table)

    def test_manifests_describe_the_six_step_feature_workflow(self):
        """Verify plugin.json and both marketplace.json descriptions name the 6-step workflow and match."""
        plugin_dir = ROOT_DIR / ".claude-plugin"
        plugin = json.loads((plugin_dir / "plugin.json").read_text(encoding="utf-8"))
        marketplace = json.loads((plugin_dir / "marketplace.json").read_text(encoding="utf-8"))
        entry = next(p for p in marketplace["plugins"] if p.get("name") == plugin["name"])
        descriptions = {
            "plugin.json": plugin["description"],
            "marketplace.json top level": marketplace["description"],
            "marketplace.json plugin": entry["description"],
        }
        for name, description in descriptions.items():
            with self.subTest(manifest=name):
                self.assertTrue(description.startswith("Seven-step feature workflow ("), description)
                self.assertNotIn("Four-step", description)
                self.assertIn("build and test verify", description)
                self.assertIn("UI evidence", description)
                self.assertNotIn("acceptance evidence", description)
                self.assertIn("legacy refactoring", description)
                self.assertEqual(description, plugin["description"])

    def test_feature_workflow_b1_writes_measurable_ac_and_ui_field(self):
        """Verify the interview writes every AC as a measurable `# | AC` row and records a UI field the user confirms in the summary."""
        intake, out = interview_parts()
        b1 = intake + out
        self.assertNotIn("testable acceptance criteria", b1)

        for word in ('"same as"', '"correct"', '"nice"', '"not overlapped"', "rewrite"):
            with self.subTest(word=word):
                self.assertIn(word, intake)
        self.assertLess(intake.index("rewrite"), intake.index("show the requirements summary"))

        header = "| # | AC |"
        self.assertIn("\n```markdown\n" + header + "\n|---|---|\n", out)
        self.assertEqual(out.count(header), 1)
        for token in ("Acceptance check", "Grader", "signer", "checker follows a scenario", "script compares with a baseline"):
            with self.subTest(old=token):
                self.assertNotIn(token, b1)

        flat_intake = flat(intake)
        flat_out = flat(out)
        for token in ("what users see", "also CLI and TUI", "Fill the `UI` field", "ask the user", "The summary has the `UI` line"):
            with self.subTest(intake=token):
                self.assertIn(token, flat_intake)
        self.assertLess(flat_intake.index("The summary has the `UI` line"), flat_intake.index("Not done until confirmed"))
        for token in ("field `UI`", "`UI: none`", "`UI: <platform>: <changed screen or flow>, <how to open it>`", "the `UI` field is missing"):
            with self.subTest(out=token):
                self.assertIn(token, flat_out)
        workflow_b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Requirements"))
        self.assertIn("`UI` is missing, do not write `Status: done` or move to B2", workflow_b1)

    def test_feature_workflow_b1_defines_evidence_opt_in_field(self):
        """Verify the interview defines the `UI evidence` field once: default `none`, set only on an explicit user request (#147)."""
        intake, out = (flat(part) for part in interview_parts())
        for token in (
            "`UI evidence: <none | video | screenshots>`",
            "default `none`",
            "only when the user explicitly asks for video or screenshots in `STORY` or an answer",
            "no separate question for this field",
            "`UI: none` means always `UI evidence: none`",
        ):
            with self.subTest(intake=token):
                self.assertIn(token, intake)
        self.assertLess(intake.index("`UI evidence: <none | video | screenshots>`"), intake.index("show the requirements summary"))
        summary = "The summary has the `UI` line and the `UI evidence` line"
        self.assertIn(summary, intake)
        self.assertLess(intake.index(summary), intake.index("Not done until confirmed"))
        self.assertIn("field `UI evidence`", out)
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        b1 = flat(section(body, "## B1. Requirements"))
        self.assertIn("`UI` and `UI evidence` decide whether B7", b1)
        self.assertIn("when the user asks", flat(body.split("Opening line", 1)[0]))

    def test_feature_workflow_b1_ac_table_has_no_removed_columns(self):
        """Verify the interview AC table template has no `Acceptance check`, `Grader` or `Environment` column.

        28edd22 removed these columns when B7 began capturing only UI evidence; the run environment now lives in
        its own `Run environment` section, so the old AC-table column must not come back.
        """
        out = interview_parts()[1]
        table = out.split("```markdown\n| # | AC |", 1)[1].split("```", 1)[0]
        for token in ("Acceptance check", "Grader", "Environment"):
            with self.subTest(column=token):
                self.assertNotIn(token, table)

    def test_feature_workflow_b1_records_run_environment(self):
        """Verify the interview asks about device, test account and config in the same round and records them without secrets."""
        intake, out = interview_parts()
        flat_intake = flat(intake)
        flat_out = flat(out)
        for token in (
            "If `UI evidence` is not `none`, or an AC needs a device, emulator, browser, test account, external service"
            " or human checker",
            "ask in the same round",
            "which device or emulator",
            "which test account or environment",
            "how config or feature flags reach the app (local JSON, remote config, build flag, ...)",
            "answers in `Run environment`",
            "Never record secrets",
            "\"user supplies at run time\" or the env var name",
            "`Run environment: not needed`",
        ):
            with self.subTest(intake=token):
                self.assertIn(token, flat_intake)
        self.assertNotIn("If `UI` is not `none`", flat_intake)
        self.assertLess(flat_intake.index("A story has UI when"), flat_intake.index("ask in the same round"))
        self.assertLess(flat_intake.index("ask in the same round"), flat_intake.index("show the requirements summary"))
        self.assertIn("section `Run environment`", flat_out)
        self.assertLess(flat_out.index("section `Run environment`"), flat_out.index("| # | AC |"))

    def test_feature_workflow_b1_flags_outdated_models_not_to_copy(self):
        """Verify the interview checks a named model against Anti-patterns and Outdated signals and lists `do not copy` patterns in its output."""

        intake, out = interview_parts()
        bullet = flat(intake.split("- Code named as a model", 1)[1].split("\n\n", 1)[0])
        for token in (
            "check it against",
            "**Anti-patterns**",
            "Outdated signals",
            "`platforms.md`",
            "note file:line",
            "`do not copy`",
            "with file:line",
        ):
            with self.subTest(token=token):
                self.assertIn(token, bullet)
        out = flat(out)
        self.assertIn("`do not copy`", out)
        self.assertIn("`Related files or areas` (with the reference list", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_feature_workflow_b1_lists_every_usage_of_changed_symbols(self):
        """Verify the interview greps every usage of each changed constant, flag, config key, or rule and shows the list."""
        intake, out = (flat(part) for part in interview_parts())
        bullets = intake.split("The answerer may be new to project and code alike, so:", 1)[1]
        bullets = bullets.split("Before showing the summary", 1)[0]
        for token in (
            "constant, flag, config key or rule",
            "behind a toggle",
            "grep **every** reference",
            "(production code, UI, service, test, config/JSON)",
            "first the full name or import, then the literal value where code copies it",
            "`5 * 60`",
            "`300_000`",
            "file:line",
            "in `Related files or areas`",
            "in scope or out of scope with a reason",
        ):
            with self.subTest(bullet=token):
                self.assertIn(token, bullets)
        ask_more = "Open decisions mean another round; a vague answer also counts as open: ask it again, do not guess."
        for token in ("a vague answer also counts as open", "do not guess"):
            with self.subTest(token=token):
                self.assertIn(token, intake)
        self.assertEqual(
            intake.index(ask_more) + len(ask_more) + 1,
            intake.index("When no decision is open and all required branches are closed, show the requirements summary"),
        )
        summary = intake.split("When no decision is open and all required branches are closed, show the requirements summary", 1)[1]
        self.assertIn("The summary has the reference list", summary)
        self.assertLess(summary.index("The summary has the reference list"), summary.index("Not done until confirmed"))
        self.assertIn("`Related files or areas` (with the reference list", out)

    def test_feature_workflow_b1_keeps_build_and_test_out_of_ac(self):
        """Verify the interview keeps build and test commands out of the AC table and B1 records them in `Build and test commands`."""
        out = flat(interview_parts()[1])
        for token in ("Build and tests are not AC", "The AC table records only visible behavior."):
            with self.subTest(token=token):
                self.assertIn(token, out)
        self.assertLess(out.index("| # | AC |"), out.index("Build and tests are not AC"))
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Requirements"))
        self.assertIn("Build and test are not AC: they belong to `Build and test commands`", b1)

    def test_requirements_interview_closes_required_branches(self):
        """Verify the interview follows each answer down the tree, closes all 8 required branches, and only then summarizes."""
        card = read("skills", "requirements-interview", "questions.md")
        branches = section(card, "## Required branches")
        names = re.findall(r"^\d\. ([^:]+):", branches, flags=re.MULTILINE)
        self.assertEqual(names, [
            "Main flow", "Edge cases", "Errors and empty states", "Permissions or other users",
            "Existing data and compatibility", "Performance", "Out of scope", "Measuring success",
        ])
        flat_branches = flat(branches)
        for token in (
            "goes through all 8 branches",
            "a list, startup, a chart, a network call, or a large amount of data",
            "settle how much data there is and how fast it must feel",
            "at least one AC that can be measured or checked",
            "close it with `not applicable: <reason>` and ask nothing",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_branches)
        for way in ("in the `Looked up` block", "`## Question card`", "`not applicable: <reason>`"):
            with self.subTest(way=way):
                self.assertIn(way, flat_branches)
        intake = flat(interview_parts()[0])
        for token in (
            "Ask parents before children",
            "each answer opens children about its consequences",
            "ask until no child is left",
            "`## Required branches` of `questions.md`",
            "When no decision is open and all required branches are closed, show the requirements summary",
            "`Branch | How it closed` table with all 8 required branches",
            "`Measure command: <command>`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, intake)

    def test_requirements_interview_shows_self_lookups_and_writes_for_newcomers(self):
        """Verify each round shows a `Looked up` block the user can overrule and every card is written for someone new to the project."""
        question = flat(section(read("skills", "requirements-interview", "questions.md"), "## Question card"))
        for token in (
            "Each round opens with one `Looked up` block before the first question",
            "- T1: <finding, in plain words> (<file:line>)",
            "to be overruled if wrong",
            "- Context: <1-2 sentences for a newcomer: what this story or feature is, who uses it, why change>",
            "Each cell says one thing, briefly",
            "a newcomer could not answer it",
        ):
            with self.subTest(token=token):
                self.assertIn(token, question)
        intake = flat(interview_parts()[0])
        self.assertIn("an overruled line becomes a question next round", intake)

    def test_requirements_interview_always_hands_off_to_the_brainstorm(self):
        """Verify a standalone run asks one confirmation, and `yes` always runs solution-brainstorm in the same turn."""
        handoff = section(read("skills", "requirements-interview", "questions.md"), "## Handoff")
        self.assertEqual(re.findall(r"^- `(\d)`", handoff, flags=re.MULTILINE), [])
        self.assertNotIn("feature-workflow", handoff)
        block = re.search(r"```markdown\n(.*?)```", handoff, flags=re.DOTALL).group(1).strip()
        self.assertEqual(block, "Answer `yes` to confirm the requirements and run `solution-brainstorm`, or say what to change.")
        self.assertIn("Only when run alone", flat(handoff))
        intake, out = (flat(part) for part in interview_parts())
        self.assertIn("Run alone, the summary ends with the `## Handoff` line of `questions.md`; caller mode omits it", intake)
        for token in (
            "`yes`: confirmed. In the same turn, without asking again, call Skill `solution-brainstorm`",
            "`workflow:solution-brainstorm`",
            "Always, however small the story",
            "The first args line is `AGREED REQUIREMENTS: requirements-interview`",
            "the confirmed requirements verbatim",
            "Any other answer: ask another round, then re-show the summary and the `## Handoff` line",
        ):
            with self.subTest(token=token):
                self.assertIn(token, out)
        for token in ("workflow:feature-workflow", "direct-implement.md", "ExitPlanMode"):
            with self.subTest(absent=token):
                self.assertNotIn(token, out)

    def test_plan_mode_handoff_is_one_shared_rule_for_both_skills(self):
        """Verify a standalone run in plan mode asks for the next step before the plan approval, by one rule both skills point to."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("plan-mode-handoff.md"),
                         "skills/solution-brainstorm/plan-mode-handoff.md")
        rule = flat(read("skills", "solution-brainstorm", "plan-mode-handoff.md"))
        for token in (
            "Single source of the",
            "Caller mode or outside plan mode: skip this file",
            "do not call `ExitPlanMode` and do not write the plan file",
            "First print the full summary or brainstorm output in chat",
            "call `AskUserQuestion` with one single-choice question",
            "two options: confirm and run `solution-brainstorm`, or change the requirements",
            "The `yes` line's action goes in the ⭐ option's description",
            "the steps for the recommended option",
            "type `<label> <step>`, like `B 2`, in the free answer box",
            "A hidden step `3` is absent from the menu too",
            "No `AskUserQuestion`",
            "print the `Handoff` block as text, then stop and wait",
            "The user closes the menu without picking: stop",
            "do not pick the next step",
            "do that step in the same turn",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        out = flat(interview_parts()[1])
        self.assertIn("`<Base directory of this skill>/../solution-brainstorm/plan-mode-handoff.md`", out)
        self.assertIn("Glob `**/solution-brainstorm/plan-mode-handoff.md`", out)
        step6 = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 6.", 1)[1])
        self.assertIn("`plan-mode-handoff.md` (next to this file)", step6)
        self.assertLess(step6.index("`plan-mode-handoff.md`"), step6.index("Act on a valid answer in the same turn"))

    def test_direct_implement_is_one_registered_rule(self):
        """Verify the direct-implement rules live in one registered file that the brainstorm points to."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("direct-implement.md"),
                         "skills/solution-brainstorm/direct-implement.md")
        rule = flat(read("skills", "solution-brainstorm", "direct-implement.md"))
        for token in (
            "Single source of the",
            "write the plan to the plan file, then call `ExitPlanMode` before editing files",
            "create branch `feature/<slug>` before coding",
            "If that branch exists, ask the user",
            "`comment-policy.md`",
            "Write tests before code",
            "characterization test",
            "On the main branch (`main`, `master` or the repo default) or a detached HEAD",
            "Record the baseline in a temp folder outside the repo",
            "Commit each logical change, with its test, before you start the next one",
            "Never ask the user to approve a commit or a commit plan",
            "`git commit --only -- <files>`",
            "commit only your difference from the copy",
            "refresh the copy after that commit",
            "leave it uncommitted and report it",
            "merge the groups and report why",
            "After the last commit, run the repo's build and tests",
            "nothing was pushed",
            "commit the fix by `## Commit` as a new commit, no amend",
            "Still red after 2 fixes: stop and report the error with the failing command's output",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        self.assertNotIn("the user approves the commit plan", rule)

    def test_solution_brainstorm_step_zero_takes_agreed_requirements(self):
        """Verify Step 0 reads the agreed-requirements marker the interview sends and keeps it out of caller mode."""
        step0 = flat(section(read("skills", "solution-brainstorm", "SKILL.md"), "## Workflow").split("### Step 1.")[0])
        for token in (
            "When the first line of the argument is `AGREED REQUIREMENTS: requirements-interview`",
            "Drop that line, use the rest (the confirmed requirements) as the task",
            "remember the requirements are agreed",
            "hides the `requirements-interview` choice",
            "This does not set the caller mode.",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step0)
        self.assertIn("`AGREED REQUIREMENTS: requirements-interview`", flat(interview_text()))

    def test_solution_brainstorm_step_six_acts_on_the_handoff_answer(self):
        """Verify Step 6 ends with section 6, acts on each valid answer in the same turn, and sends the marker the route reads."""
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        head = flat(skill.split("## Source priority", 1)[0])
        self.assertIn("Read-only until the user picks a next step in Step 6", head)
        self.assertIn("start one only when the user's answer to the last message chooses it", head)
        self.assertNotIn("do neither on your own", skill)
        step6 = flat(skill.split("### Step 6.", 1)[1])
        for token in (
            "End with the recommendation and section 6 of `templates.md`",
            "When a caller is set (Step 0), leave out section 6",
            "Act on a valid answer in the same turn, without asking again",
            "`yes`: the recommended option plus the step marked ⭐",
            "`<label> 1`: implement that option by `direct-implement.md`",
            "`comment-policy.md`",
            "`<label> 2`: call `workflow:feature-workflow`",
            "The first line of the args is `CHOSEN SOLUTION: solution-brainstorm`",
            "parts 3-5 of this output, the line `User's pick: <label>`",
            "starting again with the line `AGREED REQUIREMENTS: requirements-interview`",
            "`<label> 3`: call `workflow:requirements-interview` with the task and that option as context",
            "`4` or a free answer: ask what to change, then run again from Step 3",
            "A label that is not among the printed top options, or step `3` while it is hidden (Step 0): ask again and run nothing",
            "The next skill fails: report the error and stop",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step6)
        self.assertIn("`CHOSEN SOLUTION: solution-brainstorm`",
                      flat(read("skills", "feature-workflow", "chosen-solution.md")))

    def test_feature_workflow_takes_agreed_requirements(self):
        """Verify feature-workflow skips the interview for agreed requirements through one route file, with the same marker as the interview."""
        marker = "`AGREED REQUIREMENTS: requirements-interview`"
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("agreed-requirements.md"),
                         "skills/feature-workflow/agreed-requirements.md")
        skill = read("skills", "feature-workflow", "SKILL.md")
        init = flat(section(skill, "## Setup"))
        self.assertIn(marker, init)
        self.assertIn("[`agreed-requirements.md`](agreed-requirements.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/agreed-requirements.md`", init)
        self.assertIn("do not call the skill; write the agreed requirements per `agreed-requirements.md`",
                      flat(section(skill, "## B1. Requirements")))
        self.assertIn("Agreed requirements (`agreed-requirements.md`): do not call the skill",
                      flat(read("skills", "feature-workflow", "plan-mode.md")))
        route = flat(read("skills", "feature-workflow", "agreed-requirements.md"))
        for token in (
            marker,
            "Only source for this entry path",
            "no `UI` field: drop the marker line",
            "`STORY` = the goal of the requirements",
            "Skip step 1 of B1: do not call `requirements-interview`",
            "into the `## 01-requirements.md` section of `PLAN_FILE`",
            "Do step 2 of B1 as usual",
            "the summary holds only the step 2 lines",
        ):
            with self.subTest(token=token):
                self.assertIn(token, route)
        self.assertIn(marker, flat(interview_text()))
        self.assertIn("(skills/feature-workflow/agreed-requirements.md)", section(read("README.md"), "## Feature Workflow"))

    def test_feature_workflow_takes_chosen_solution(self):
        """Verify feature-workflow skips the brainstorm for a chosen option through one route file, with the same marker the brainstorm sends."""
        marker = "`CHOSEN SOLUTION: solution-brainstorm`"
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("chosen-solution.md"),
                         "skills/feature-workflow/chosen-solution.md")
        skill = read("skills", "feature-workflow", "SKILL.md")
        init = flat(section(skill, "## Setup"))
        self.assertIn(marker, init)
        self.assertIn("[`chosen-solution.md`](chosen-solution.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/chosen-solution.md`", init)
        self.assertIn("do not call the skill; run B2 per `chosen-solution.md`",
                      flat(section(skill, "## B2. Solution")))
        route = flat(read("skills", "feature-workflow", "chosen-solution.md"))
        for token in (
            marker,
            "Only source for this entry path",
            "parts 3-5 of the brainstorm output",
            "a `User's pick: <label>` line",
            "agreed requirements if any",
            "keep that line",
            "B1 only confirms, per `agreed-requirements.md`",
            "B1 runs the full interview as usual",
            "ask exactly one question, \"keep option `<label>` (`1`) or compare again in B2 (`2`)\"",
            "Without corrections, do not ask",
            "do not call `solution-brainstorm`. Write the received parts 3-5 and the `User's pick: <label>` line into `02-solution.md`",
            "B3, which uses that option through its step 0",
            "Compare again: B2 runs as usual",
        ):
            with self.subTest(token=token):
                self.assertIn(token, route)
        self.assertNotIn("agreed-requirements.md](", read("skills", "feature-workflow", "chosen-solution.md"))
        self.assertLess(len(skill.splitlines()), 500)

    def test_plan_mode_covers_the_chosen_solution_route(self):
        """Verify plan mode writes the received option into the 02-solution.md section without calling brainstorm."""
        plan_mode = flat(read("skills", "feature-workflow", "plan-mode.md"))
        self.assertIn(
            "Chosen option (`chosen-solution.md`): do not call brainstorm; the main session writes the received parts "
            "and the `User's pick` line into section `## 02-solution.md`",
            plan_mode,
        )
        self.assertIn("Agreed requirements (`agreed-requirements.md`): do not call the skill", plan_mode)
        route = flat(read("skills", "feature-workflow", "chosen-solution.md"))
        self.assertIn("(plan mode: the `## 02-solution.md` section of `PLAN_FILE`)", route)

    def test_readme_describes_the_brainstorm_handoff(self):
        """Verify the README says a standalone brainstorm ends with a next-step choice and links the chosen-solution route."""
        readme = read("README.md")
        row = next(line for line in readme.splitlines() if line.startswith("| [`/solution-brainstorm`]"))
        for token in ("ends with one choice of option and next step", "implement directly", "`/feature-workflow`",
                      "`/requirements-interview`", "brainstorm again", "edits nothing until you pick",
                      "`yes` takes the recommended option", "commits with `atomic-commit`"):
            with self.subTest(token=token):
                self.assertIn(token, row)
        self.assertNotIn("Never edits files", row)
        interview = next(line for line in readme.splitlines() if line.startswith("| [`/requirements-interview`]"))
        self.assertIn("always goes on to `/solution-brainstorm`", interview)
        self.assertIn("(skills/feature-workflow/chosen-solution.md)", section(readme, "## Feature Workflow"))

    def test_requirements_interview_runs_alone_or_for_a_caller(self):
        """Verify the interview prints the summary when run alone and, for feature-workflow, writes 01-requirements.md without the done line."""
        skill = read("skills", "requirements-interview", "SKILL.md")
        self.assertIn("\nname: requirements-interview\n", skill)
        self.assertIn("\nargument-hint: <story or Jira key>\n", skill)
        inputs = flat(section(skill, "## Input"))
        for token in ("Empty: ask what they want", "`jira-lookup`", "`CALLER: feature-workflow`", "`DIR: <path>`"):
            with self.subTest(inputs=token):
                self.assertIn(token, inputs)
        out = flat(section(skill, "## Output"))
        for token in (
            "Run alone: show the summary, wait for confirmation, then print the confirmed requirements in chat; no file.",
            "write the requirements to `<DIR>/01-requirements.md`, without the `Status: done` line",
            "return control to the caller",
        ):
            with self.subTest(out=token):
                self.assertIn(token, out)
        for field in ("Deliverable", "Story size", "Planned steps", "Build and test commands", "auto pilot"):
            with self.subTest(workflow_only=field):
                self.assertNotIn(field, skill)

    def test_feature_workflow_b1_calls_requirements_interview(self):
        """Verify B1 hands the interview to requirements-interview and keeps only the workflow fields and the confirmation."""
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Requirements"))
        for token in (
            "Call Skill `requirements-interview` (in the plugin: `workflow:requirements-interview`). The first args line is `CALLER: feature-workflow`",
            "`DIR: <DIR>`",
            "`Story size: <small|medium|large> - <reason>` line",
            "`Build and test commands` section",
            "and `auto pilot` if an answer turned it on",
            "Show a summary",
            "No B2 without confirmation",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b1)
        for rule in ("## Question card", "grep **every**", "If `UI evidence` is not `none`", '"not overlapped"'):
            with self.subTest(moved=rule):
                self.assertNotIn(rule, b1)

    def test_feature_workflow_keeps_state_in_files(self):
        """Verify the workflow resumes from its files and writes progress to them as it happens."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        init = body.split("## Setup", 1)[1].split("\n## ", 1)[0]
        self.assertIn("resume (per `Resume` of\n  `resume.md`)", init)
        flat_init = " ".join(init.split())
        self.assertIn("if `STORY` equals a folder name in `<ROOT><PROJECT>/` or `<repo root>/.workflows/`, that name", flat_init)
        self.assertLess(flat_init.index("- `DIR`:"), flat_init.index("- `SLUG`:"))
        self.assertIn("using the `SLUG` below", flat_init)
        self.assertIn("`DIR`: per [`ticket-dir.md`](ticket-dir.md)", init)
        self.assertIn("If `DIR` has no files, first follow `Moving an old ticket` of `ticket-dir.md`", flat_init)
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("ticket-dir.md"), "skills/feature-workflow/ticket-dir.md")
        ticket_file = read("skills", "feature-workflow", "ticket-dir.md")
        self.assertNotIn("git check-ignore", body)
        self.assertNotIn(".git/info/exclude", body)
        self.assertNotIn("(outside `DIR`)", init)
        for agent in (f"{AGENTS['verify']}.md", f"{AGENTS['evidence']}.md"):
            self.assertNotIn("(outside the ticket folder)", read("agents", agent))
        self.assertNotIn("\n## Ticket folder\n", body)
        self.assertEqual(ticket_file.count("\n## Moving an old ticket\n"), 1)
        ticket_dir, move_old = ticket_file.split("\n## Moving an old ticket\n", 1)
        for token in (
            "`ROOT` = `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.workflows/`",
            "`git remote get-url origin`",
            "`git@host:owner/repo.git`",
            "`https://host/owner/repo.git`",
            "`local/<repo root folder name>`",
            "`DIR` = `<ROOT><PROJECT>/<SLUG>/`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, ticket_dir)
        self.assertNotIn("Do not resume midway", body)

        self.assertEqual(body.count("\n## Resume\n"), 1)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("per `Moving an old ticket` of [`ticket-dir.md`](ticket-dir.md)", " ".join(resume.split()))
        flat_move_old = " ".join(move_old.split())
        for token in ("`<repo root>/.workflows/<SLUG>/`", "ask the user whether to move them to `DIR`", "Never move on your own", "never read both places"):
            with self.subTest(token=token):
                self.assertIn(token, flat_move_old)
        self.assertIn("if the user declines, go on with `DIR` empty", flat_move_old)
        self.assertNotIn("declines, stop", flat_move_old)
        for token in ("`Status: done`", "git merge-base --is-ancestor", "the branch recorded in that file", "stash or drop it, do not commit it", "`Final report`"):
            with self.subTest(token=token):
                self.assertIn(token, resume)
        resume_b3 = resume.split(f"At {STEPS['code']}:", 1)[1].split(f"At {STEPS['verify']}:", 1)[0]
        for token in ("`Step table`", "`Follow-up work`", "git log --oneline BASE..HEAD", "`failed`", f"step 7 of {STEPS['code']}"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b3)
        resume_b4 = resume.split(f"At {STEPS['review']}:", 1)[1]
        for token in (f"`{TICKET['review']}`", "git log --oneline BASE..HEAD", "do not fix a finding twice"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b4)
        self.assertIn("`failed`", resume_b4)
        self.assertLess(resume.index("stash or drop"), resume.index("git merge-base --is-ancestor"))
        self.assertIn("step 2 of `resume.md`", init)

        b3 = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0] + read("agents", f"{AGENTS['plan']}.md")
        for token in ("## Step table", "| # | Goal | Expected files | Batch | Status |", "## Follow-up work", "`done <commit>`", "`failed <reason>`"):
            with self.subTest(token=token):
                self.assertIn(token, b3)
        self.assertIn("`Follow-up work`", b3.split("**Out:**", 1)[1])
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn("as soon as the reviewer returns", b4)
        self.assertIn(f"write at once into `{TICKET['review']}`", b4)
        self.assertIn("`Follow-up work`", body.split("## Final report", 1)[1])

    def test_feature_workflow_codes_in_fresh_subagents(self):
        """Verify each code step runs in a fresh, sequential implementer that cannot delegate or touch workflow files."""

        body = workflow_text().split("---", 2)[2]
        rules = body.split("## Step transitions", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`Explore`", rules)
        self.assertIn("keep only the summary and errors", rules)
        keep_small = flat(rules.split("- Keep the main context small:", 1)[1].split("\n- ", 1)[0])
        for token in ("from B2", "exception"):
            with self.subTest(token=token):
                self.assertIn(token, keep_small)
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        read_ban = resume.split("reads no diff or source", 1)[1].split("; ", 1)[0]
        self.assertIn("except B1", read_ban)

        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        spawn = b3.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        for token in (f"`{AGENTS['implement']}`", "One agent per batch", "The next batch starts only after the previous one returns", "never run two\n   agents at once", '`subagent_type: "fork"`'):
            with self.subTest(token=token):
                self.assertIn(token, spawn)
        implementer = read("agents", f"{AGENTS['implement']}.md")
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        passed = set(re.findall(r"^   - `([A-Z_]+)`:", spawn, flags=re.MULTILINE))
        declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
        self.assertNotIn("CHECKS", declared)
        self.assertEqual(passed, declared)
        self.assertIn("`failed <reason>`", b3.split("\n6. ", 1)[1])
        final_check = flat(b3.split("\n7. ", 1)[1].split("**Out:**", 1)[0])
        for token in (f"{STEPS['code']} checks no diff and spawns no checking agent", "loosened", f"`{AGENTS['review']}` catches them in {STEPS['review']}", f"{STEPS['code']} does not run {STEPS['verify']} or {STEPS['evidence']}", "The main session edits no code"):
            with self.subTest(token=token):
                self.assertIn(token, final_check)
        for gone in ("git diff BASE..HEAD", "still not right after 2", "Mixed commit"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, final_check)
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"new `{AGENTS['implement']}`", b4)
        self.assertNotIn("diff check of the fix commits", flat(b4))
        self.assertIn("with no diff check first", flat(b4))
        self.assertNotIn(f"as in step 7 of {STEPS['code']}", b4)
        self.assertIn("`failed <reason>`", b4)
        self.assertIn("adds no row to `Step table`", b4)
        self.assertNotIn("CHECKS", spawn)
        self.assertIn("runs no test,\n   build or lint per row, and commits the row itself", spawn)
        self.assertIn(f"A commit may hold\n   red tests until the `Batch check` after the last row, {STEPS['verify']} or the `Fix loop` fixes them", spawn)
        self.assertIn("- `STORY_BASE`: `BASE` in `04-implementation.md`.", spawn)
        self.assertNotIn("red then green", spawn)

        frontmatter = vi.parse_frontmatter(implementer)
        self.assertEqual(frontmatter["tools"], ["Read", "Edit", "Write", "Bash", "Grep", "Glob"])
        constraints = implementer.split("<constraints>", 1)[1].split("</constraints>", 1)[0]
        for token in ("ticket folder (the one holding\n`REQUIREMENTS`)", "Spawn no\nsubagent", "push"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        for token in ("still red after 2 fixes", "`git add -- <file>`", "no `--no-verify`", "loosen", "`no item test: <reason>`"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        output = implementer.split("<output>", 1)[1]
        for token in ("`Result: done` when every item is `done`", "exit code", "`Follow-up work`"):
            with self.subTest(token=token):
                self.assertIn(token, output)

    def test_resume_continues_from_b3_and_stops_on_old_layout(self):
        """Verify resume.md reads Out files 01 to 07, continues a run stopped at B3, and stops without reading on the old 6-step layout."""
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        for token in ("in order `01` to `07`", f"At {STEPS['plan']} (no `{TICKET['plan']}`, or no `Status: done` yet)", "continue from what is missing", "`DIR` has `03-implementation.md` but no `03-plan.md` (the old 6-step layout): stop, tell the user to rerun with a new slug or use an older plugin version, read no further"):
            with self.subTest(token=token):
                self.assertIn(token, resume)
        self.assertLess(resume.index("the old 6-step layout"), resume.index("in order `01` to `07`"))
        self.assertNotIn("`01` to `06`", resume)

    def test_resume_stops_a_run_made_by_an_older_plugin(self):
        """Verify resume.md stops a run without the Applied standards heading before reading 01 to 07, tells the user, and leaves its files alone."""
        step = flat(section(read("skills", "feature-workflow", "resume.md"), "## Resume").split("\n1. ", 1)[1].split("\n2. ", 1)[0])
        for token in (
            "Check before reading any other file",
            "`DIR` has step files but `01-requirements.md` is missing or has no `## Applied standards` heading line",
            "stop, tell the user to rerun with a new slug or use an older plugin version, read no further",
            "The message says an older plugin version made this run",
            "Change and move no file",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        self.assertLess(step.index("`## Applied standards`"), step.index("in order `01` to `07`"))
        skill = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## Resume"))
        self.assertIn("stops a run made by an older plugin (`01-requirements.md` has no `## Applied standards` heading)", skill)
        self.assertIn("`resume.md`", skill)

    def test_skills_state_the_output_language(self):
        """Verify every skill with translated text tells Claude to answer in the user's language, and the workflow skills keep fixed labels in English."""
        language = "The output follows the user's language. Keep technical terms in English."
        for name in ("android-standards", "feature-workflow", "grounded-answer", "jira-lookup", "kmp-standards",
                     "learning-coach", "legacy-refactoring", "report-bug", "requirements-interview", "rust-standards",
                     "solution-brainstorm"):
            with self.subTest(skill=name):
                self.assertIn(language, flat(read("skills", name, "SKILL.md")))
        for name in ("feature-workflow", "requirements-interview", "solution-brainstorm"):
            with self.subTest(labels=name):
                self.assertIn(f"{language} Fixed labels stay in English.", flat(read("skills", name, "SKILL.md")))

    def test_chat_frames_are_written_in_the_user_language(self):
        """Verify the question cards and both Handoff blocks are shown in the user's language with the fixed tokens kept."""
        kept = "the user's language. Keep `Q1`, `T1`, `(a)`, `Low`/`Mid`/`High`, `yes`, the symbols, and skill names."
        questions = flat(read("skills", "requirements-interview", "questions.md"))
        self.assertIn(f"Write the question cards, the column headers, the answer syntax line, and the `Handoff` block in {kept}", questions)
        handoff = flat(read("skills", "solution-brainstorm", "templates.md").split("\n### 6. Handoff\n", 1)[1])
        self.assertIn(f"Write this block in {kept}", handoff)

    def test_fw_agents_write_in_the_requirements_language(self):
        """Verify every fw-* agent takes its output language from the requirements file, since it cannot see the chat."""
        agents = sorted((ROOT_DIR / "agents").glob("fw-*.md"))
        self.assertEqual(len(agents), 6)
        for agent in agents:
            with self.subTest(agent=agent.name):
                self.assertIn(
                    "Write in the language of `REQUIREMENTS`. Keep fixed labels and technical terms in English.",
                    flat(section_of_tag(agent.read_text(encoding="utf-8"), "constraints")),
                )

    def test_old_ticket_of_an_older_plugin_is_not_offered_for_moving(self):
        """Verify ticket-dir.md stops on a run made by an older plugin before asking to move it, so no old file moves."""
        move_old = flat(section(read("skills", "feature-workflow", "ticket-dir.md"), "## Moving an old ticket"))
        self.assertIn(
            "Before asking: if the old location has step files but its `01-requirements.md` is missing or has no `## Applied standards` heading line, do not ask or move; stop as in step 1 of `## Resume` of [`resume.md`](resume.md)",
            move_old,
        )

    def test_resume_covers_a_cut_baseline_a_cut_batch_check_and_an_old_ticket(self):
        """Verify resume.md records or ends a cut baseline without restarting it, leaves a cut batch check to Verify, and runs an older ticket without either."""
        resume = flat(section(read("skills", "feature-workflow", "resume.md"), "## Resume"))
        item = resume.split(" 3c. ", 1)[1].split(" 4. ", 1)[0]
        for token in (
            "`DIR/baseline.md` says `Baseline: running`: its log has an `exit` line for every command: record the result",
            "else follow `## Stop` of `${CLAUDE_SKILL_DIR}/baseline.md`, which records it as unfinished",
            "Never start one here, except that finishing B1 starts it as usual",
            f"A batch without batch check lines in `{TICKET['implementation']}` was cut: do not rerun its check, {STEPS['verify']} covers it",
            "list commits of no row under `## Batch checks`",
            "A batch whose recorded check is red with no `C<n>` line under it, and a later row `todo`: its handover was cut",
            "do it first, per step 6 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`)",
            "A ticket of an older version has no `baseline.md` and no `Batch check` line: go on without either",
        ):
            with self.subTest(token=token):
                self.assertIn(token, item)

    def test_applied_standards_heading_is_always_written(self):
        """Verify both writers of 01-requirements.md always add the Applied standards heading that the old-run check looks for."""
        output = flat(interview_parts()[1])
        self.assertIn("The section is always present, always headed `## Applied standards`, even when the value is `none`", output)
        agreed = flat(read("skills", "feature-workflow", "agreed-requirements.md"))
        self.assertIn("The file always has a `## Applied standards` heading, even when the value is `none`", agreed)
        coordinator = flat(section(read("skills", "feature-workflow", "SKILL.md"), vi.COORDINATOR_HEADING))
        self.assertIn("The first write to `01-requirements.md` (in plan mode, its section of `PLAN_FILE`) creates the `## Applied standards` heading, before any fact", coordinator)
        workflow = flat(section(read("README.md"), "## Feature Workflow"))
        self.assertIn("its `01-requirements.md` has no `## Applied standards` heading) is not resumed", workflow)

    def test_feature_workflow_b3_plans_once_without_review(self):
        """Verify B3 hands 03-plan.md to fw-3-plan with the four plan inputs, writes Status: done when it returns without any plan review (#170), and B4 only reads the plan."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        plan = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['code']}.", 1)[0]
        code = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        for token in (f"**Out:** `{TICKET['plan']}`", "`Batches`", "`Step table`", "`Follow-up work`", f"`workflow:{AGENTS['plan']}`", 'not `subagent_type: "fork"`', "Pass `REQUIREMENTS`", "`SOLUTION`", "`PLAN`", "`STANDARDS`", "write `Status: done`"):
            with self.subTest(token=token):
                self.assertIn(token, flat(plan))
        for gone in ("plan-review.md", "Blocker", "Major", "review"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, plan)
        for token in (f"**In:** `{TICKET['plan']}`", "picks no option", "builds no `Step table`", "`DESIGN` = `03-plan.md`", "copy `Batches`, `Step table` and `Follow-up work` from `03-plan.md` as is"):
            with self.subTest(token=token):
                self.assertIn(token, flat(code))
        self.assertNotIn("Among options scoring", code)
        self.assertNotIn("Blocker or Major", read("skills", "feature-workflow", "b4-code.md").split("\n2. ", 1)[0])
        readme = read("README.md")
        self.assertIn("seven-step", readme)
        self.assertNotIn("six-step", readme)
        self.assertIn("**B3 Plan**", readme)
        self.assertIn("Run the 7 steps", read("skills", "feature-workflow", "deliverable-routing.md"))

    def test_feature_workflow_b3_splits_rows_into_batches(self):
        """Verify B4 splits step rows into sequential batches by the batch table, without splitting or merging rows, and records each row as returned."""
        body = workflow_text().split("---", 2)[2]
        self.assertNotIn("One agent per row", body)
        plan = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['code']}.", 1)[0]
        agent = read("agents", f"{AGENTS['plan']}.md")
        table = agent.split("<steps>", 1)[1].split("</steps>", 1)[0] + agent.split("<plan-frame>", 1)[1].split("</plan-frame>", 1)[0]
        for token in ("Batches: <n> - <reason>", "| # | Goal | Expected files | Batch | Status |", "| 1 | <one change, one commit> | <file> | 1 | todo |", "the `Batches` line", "Take the batch count from `<batch-count>`", "Do not split or merge rows to change it: each row stays one change per commit", "Spread rows evenly across batches", "share a file go in the same or an earlier batch"):
            with self.subTest(token=token):
                self.assertIn(token, flat(table))
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        spawn = b3.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        for token in ("One agent per batch", "The next batch starts only after the previous one returns", "`STEP`: the batch's `todo` rows", "commits the row itself"):
            with self.subTest(token=token):
                self.assertIn(token, spawn)
        record = b3.split("\n6. ", 1)[1].split("\n7. ", 1)[0]
        for token in ("from its line", "`<#> done <hash>` becomes\n   `done <commit>`", "`<#> failed <reason>` becomes `failed <reason>`", "`<#> todo` stays `todo`", "A `failed` row, or an `error` from the agent: stop, run no further batch"):
            with self.subTest(token=token):
                self.assertIn(token, record)
        final_check = flat(b3.split("\n7. ", 1)[1].split("**Out:**", 1)[0])
        self.assertIn(f"Every row `done`: write `Status: done`.", final_check)
        self.assertIn(f"Only the tests of the `Batch check` have run by now; the full build and tests first run in {STEPS['verify']}", final_check)
        for gone in ("new batch", "fix batch", "`STORY_BASE`", "diff-check", "CHECKS"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, final_check)
        out = b3.split("**Out:**", 1)[1]
        self.assertIn("the `Batches` line", out)
        self.assertNotIn("evidence", out)

    def test_feature_workflow_hands_a_red_batch_check_to_opus_once(self):
        """Verify B4 records each batch check, hands a red one to a new implementer once before a later batch, and otherwise goes on to Verify."""
        b4 = section(read("skills", "feature-workflow", "b4-code.md"), f"## {STEPS['code']}. Code")
        record = flat(b4.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        for token in (
            f"Copy the agent's batch check lines into section `## Batch checks` of `{TICKET['implementation']}`, under the batch number",
            f"Red, and a later batch has a `todo` row: before that batch, spawn one new `{AGENTS['implement']}` with the inputs of step 5",
            "`STEP` = first line `KIND: verify`, then each red command as `C1`, `C2` with exit code and error lines",
            "It counts as a `failed` item for `Retry on Opus`",
            "Whatever it returns, go on to the next batch; there is no second handover",
            f"Red on the last batch, or `batch check timed out`: go on; {STEPS['verify']} covers it",
            "`failed existing test needs a new expectation: <test>`: follow `## Blocker decisions` of `blocker-decision.md` first",
        ):
            with self.subTest(token=token):
                self.assertIn(token, record)
        out = flat(section(read("skills", "feature-workflow", "SKILL.md"), f"## {STEPS['code']}. Code"))
        self.assertIn("`## Batch checks`", out)
        review_out = flat(section(read("skills", "feature-workflow", "SKILL.md"), f"## {STEPS['review']}. Review and fix"))
        self.assertIn("`## Batch checks`", review_out)
        self.assertIn("The batch check line stays there too", flat(read("skills", "feature-workflow", "coordinator.md")))

    def test_feature_workflow_b4_and_resume_carry_no_diff_fix_batch_or_limit(self):
        """Verify B4 no longer writes diff-fix batches and resume carries no diff-fix fix limit (#151)."""
        body = workflow_text().split("---", 2)[2]
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        self.assertNotIn("diff fix", b3)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = flat(resume.split(f"At {STEPS['code']}:", 1)[1].split(f"At {STEPS['verify']}:", 1)[0])
        self.assertNotIn("2 fix rounds", resume_b3)

    def test_implementer_commits_each_item_of_a_list(self):
        """Verify the implementer takes a numbered item list and runs code, checks, and one commit per item in order."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        role = implementer.split("<role>", 1)[1].split("</role>", 1)[0]
        self.assertIn("numbered list of items", role)
        self.assertIn("one commit per item", role)
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        flat_inputs = " ".join(inputs.split())
        for token in ("a numbered list of items, one commit each", f"`Step table` row of a {STEPS['code']} batch", f"a {STEPS['review']} finding", f"or a red {STEPS['verify']} Verify command", "A single task is a one-item list"):
            with self.subTest(token=token):
                self.assertIn(token, flat_inputs)
        for gone in ("KIND: evidence", "not met", f"{STEPS['evidence']} Evidence", "failed criteria"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, implementer)
        self.assertNotIn("Minor", implementer)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        per_item = steps.split("\n3. ", 1)[1]
        self.assertIn("committing each before the next", per_item)
        checks = per_item.split("\n   3. ", 1)[1].split("\n   4. ", 1)[0]
        self.assertIn("run no test, build or lint, not even the item's test file", checks)
        commit = per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        for token in ("Make one commit for the item", "`git add -- <file>`", "Never stage part of a file", "`git status --porcelain` must be clean", "`<#> done <hash>`"):
            with self.subTest(token=token):
                self.assertIn(token, commit)
        self.assertNotIn("transitive", implementer)
        self.assertNotIn("share one commit", implementer)
        failed = per_item.split("\n   5. ", 1)[1]
        for token in ("still red after 2 fixes", "do not commit", "restore that item's files", "`<#> failed <reason>`", "`KIND` line: `KIND: step table`", "stop, mark the later items `<#> todo`", "`KIND: findings` or `KIND: verify`: go on to the next item"):
            with self.subTest(token=token):
                self.assertIn(token, failed)
        self.assertNotIn("`STEP`\n      is a `Step table` row", failed)
        for kind in ("`KIND: step table`", "`KIND: findings`", "`KIND: verify`"):
            with self.subTest(kind=kind):
                self.assertIn(kind, inputs)
        self.assertIn("No `KIND` line counts as a missing input", inputs)
        self.assertIn("If an input is missing, say what is missing and stop", inputs)
        skill = workflow_text().split("---", 2)[2]
        b3_spawn = skill.split(f"## {STEPS['code']}.", 1)[1].split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        self.assertIn("first line\n     `KIND: step table`", b3_spawn)
        b4_fix = skill.split(f"## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("first line `KIND: findings`", b4_fix)
        self.assertNotIn("KIND: evidence", skill)
        self.assertIn("first line `KIND: verify`, then each red command as `V1`, `V2`", flat(b4_fix))
        self.assertIn("`STEP` may hold two blocks, each opened by its own `KIND` line", flat_inputs)
        fix_loop = skill.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("first line `KIND: verify`", fix_loop)
        description = vi.parse_frontmatter(implementer)["description"]
        self.assertIn("one commit per item", description)
        self.assertNotIn("Minor", description)
        output = implementer.split("<output>", 1)[1]
        for token in ("one line per item", "`<#> done <hash>`", "`<#> failed <reason>`", "`<#> todo`"):
            with self.subTest(token=token):
                self.assertIn(token, output)

    def test_improvement_block_is_recorded_in_five_places(self):
        """Verify the main session records the agent's Improvements block in B4, B5, the fix loop, the coordinator rule and the Out of B4-B6."""
        skill = workflow_text()
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn("`Improvements` block", b4)
        self.assertIn("section `## Improvements` of `04-implementation.md`", b4)
        b5 = flat(read("skills", "feature-workflow", "b6-review.md").split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn("`Improvements` block", b5)
        self.assertIn("section `## Improvements` of `06-review.md`", b5)
        fix_loop = flat(skill.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0])
        self.assertIn("its `Improvements` block", fix_loop)
        self.assertIn("under `## Improvements` in the fix round", fix_loop)
        coordinator = flat(read("skills", "feature-workflow", "coordinator.md"))
        self.assertIn("also keeps the `Improvements` block under `Facts`", coordinator)
        for step, name in (("code", "04-implementation.md"), ("review", "06-review.md")):
            heading = f"## {STEPS[step]}."
            out = flat(skill.split(heading, 1)[1].split("**Out:**", 1)[1].split("\n## ", 1)[0])
            with self.subTest(step=step):
                self.assertIn("`## Improvements`", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_outdated_tag_lines_are_copied_in_every_round(self):
        """Verify B4, the B5 fix round and the B6 fix loop copy each Follow-up work line with its tag, and the Ra of B5 and B6 list it."""

        skill = workflow_text()
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        b5 = flat(read("skills", "feature-workflow", "b6-review.md").split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        fix_loop = flat(skill.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0])
        for name, part, target in (
            ("B4", b4, "the same section of `04-implementation.md`"),
            ("B6", b5, "section `## Follow-up work` of `06-review.md`"),
            ("B5", fix_loop, "under `## Follow-up work` in the fix round"),
        ):
            with self.subTest(step=name):
                self.assertIn("Follow-up work", part)
                self.assertIn("`[outdated]`", part)
                self.assertIn(target, part)
        for step in ("review",):
            heading = f"## {STEPS[step]}."
            out = flat(skill.split(heading, 1)[1].split("**Out:**", 1)[1].split("\n## ", 1)[0])
            with self.subTest(step=step):
                self.assertIn("`## Follow-up work`", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_resume_restores_improvements_from_git_log(self):
        """Verify Resume restores ## Improvements in B4, B5 and B6 from git log subjects and the no-improvement grep, without reading bodies or diffs."""
        resume = read("skills", "feature-workflow", "resume.md")
        steps = resume.split("\n4. ", 1)[1]
        parts = {
            "B4": steps.split("\n5. ", 1)[0],
            "B6": steps.split("\n6. ", 1)[1].split("\n7. ", 1)[0],
        }
        for name, part in parts.items():
            text = flat(part)
            with self.subTest(step=name):
                self.assertIn("`## Improvements`", text)
                self.assertIn("--grep='no improvement:'", text)
                self.assertIn("`<#> no improvement: see body <hash>`", text)
                self.assertIn("read no body or diff", text)
        text = flat(parts["B6"])
        self.assertIn("<start>..HEAD", text)
        self.assertNotIn("--grep='no improvement:' BASE..HEAD", text)

    def test_final_report_lists_improvements(self):
        """Verify Final report lists the improvements, one per line, from 04-implementation.md, every 05-review-<n>.md and the 06-verify.md fixes."""
        report = flat(workflow_text().split("\n## Final report\n", 1)[1])
        for token in (
            "`Improvements`",
            "one per improvement",
            "`## Improvements` lines of `04-implementation.md`",
            "`06-review.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, report)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_implementer_reuses_commit_of_an_earlier_item(self):
        """Verify an item already fixed by an earlier item's commit reports that commit instead of an extra one."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        per_item = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0].split("\n3. ", 1)[1]
        commit = per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        for token in ("An earlier item's commit already fixed this item", "reading the code shows nothing left to fix", "do not commit\n      more", "`<#> done <hash of that commit>`"):
            with self.subTest(token=token):
                self.assertIn(token, commit)

    def test_readme_long_term_first_section(self):
        """Verify README has a Long-term first section before Usage that links the source files for the order, weights, and legacy rule."""
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("\n## Long-term first\n", readme)
        section = flat(readme.split("\n## Long-term first\n", 1)[1].split("\n## ", 1)[0])
        for token in (
            "written project rules (CLAUDE.md, AGENTS.md, docs/adr), then platform standards, then general best practice",
            "(skills/solution-brainstorm/standards-lookup.md)",
            "out of 50",
            "(skills/solution-brainstorm/templates.md)",
            "characterization tests first",
            "`refactor` commit",
            "(skills/legacy-refactoring/SKILL.md)",
            "Replaced code paths",
            "including tests that only check it, is deleted in the same commit when grep finds no reference",
            "tagged `[outdated]`",
            "the final report drafts `cleanup-issue.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, section)
        self.assertNotIn("/35", section)
        self.assertNotIn("small Minor", readme)
        self.assertNotIn(f"{STEPS['code']} picks the top-scoring option", readme)
        self.assertLess(readme.index("\n## Long-term first\n"), readme.index("\n## Usage\n"))

    def test_implementer_refactors_touched_weak_code(self):
        """Verify the implementer refactors the touched weak code in its own commit and logs the untouched files instead of migrating them."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        code = " ".join(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0].split())
        for token in (
            "follow `## Touched legacy code` of `legacy-refactoring/SKILL.md` (`LEGACY_RULES`; if missing, Glob `**/legacy-refactoring/SKILL.md`)",
            "characterization tests for the touched part first",
            "refactor that part as its own `refactor` commit (through substeps 3 and 4) before the item's feature commit",
            "the item's output line records `<refactor-hash>+<hash>` (substep 4)",
            "The same off-standard pattern in untouched files is not migrated; record it in `Follow-up work` with the file list",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertLess(code.index("characterization test"), code.index("`refactor` commit"))
        self.assertNotIn("both hashes", implementer)
        self.assertNotIn("same folder as `COMMENT_POLICY`", implementer)
        per_item = steps.split("\n3. ", 1)[1]
        commit = " ".join(per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0].split())
        self.assertIn("an item with its own `refactor` commit in substep 2 has `<hash>` = `<refactor-hash>+<hash>`", commit)
        self.assertIn("with no second line", commit)
        failed = " ".join(per_item.split("\n   5. ", 1)[1].split())
        self.assertIn("Keep the item's committed `refactor` commit, do not revert it", failed)
        self.assertIn("`<#> failed <reason> (kept refactor <refactor-hash>)`", failed)
        output = " ".join(implementer.split("<output>", 1)[1].split())
        self.assertIn("`<hash>` is `<refactor-hash>+<hash>`", output)
        self.assertIn("`(kept refactor <refactor-hash>)`", output)
        skill = workflow_text()
        flat = " ".join((skill + read("skills", "feature-workflow", "resume.md")).split())
        b3_record = " ".join(skill.split(f"## {STEPS['code']}.", 1)[1].split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        self.assertIn("Copy `<hash>` into `<commit>` as is, including `<refactor-hash>+<hash>`", b3_record)
        self.assertIn("including `(kept refactor <refactor-hash>)`", b3_record)
        b4_record = " ".join(skill.split(f"## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0].split())
        self.assertIn(f"copied as is, as in step 6 of {STEPS['code']}", b4_record)
        self.assertIn("A `refactor` commit with no feature commit of the same row after it does not count as `done`", flat)
        self.assertIn("A `refactor` commit with no fix commit of the same finding after it does not count as `done`", flat)
        fix_loop = " ".join(skill.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn("copying `<hash>` verbatim, including `<refactor-hash>+<hash>`", fix_loop)
        self.assertTrue((ROOT_DIR / "skills" / "legacy-refactoring" / "SKILL.md").is_file())
        self.assertTrue((ROOT_DIR / "skills" / "solution-brainstorm" / "comment-policy.md").is_file())

        self.assertIn("follow `## Boy Scout` of `legacy-refactoring/SKILL.md`", code)
        self.assertLess(code.index("characterization test"), code.index("## Boy Scout"))
        self.assertNotIn("Auto-decided by brainstorm", code.split("## Boy Scout", 1)[1].split("The same off-standard", 1)[0])
        self.assertIn("feature commit body", commit)
        self.assertIn("no improvement: <reason>", commit)
        for part in (output, " ".join(implementer.split("## Return", 1)[1].split())):
            with self.subTest(part=part[:20]):
                self.assertIn("`<#> no improvement: <reason>`", part)
        self.assertIn("5. `Improvements`", output)
        self.assertIn("`Improvements: none`", output)
        self.assertIn("`<#>, <#> | no item test: <reason>`", output)
        self.assertIn("Under `Facts`, keep", " ".join(implementer.split("## Return", 1)[1].split()))

    def test_reviewer_rates_leftover_replaced_path_major(self):
        """Verify the reviewer flags a leftover replaced path under Maintain and rates it Major, not Minor."""

        text = read("agents", "fw-6-review.md")
        steps = " ".join(text.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        severity = " ".join(text.split("<severity>", 1)[1].split("</severity>", 1)[0].split())
        maintain = steps.split("- Maintain:", 1)[1].split("- Boy Scout:", 1)[0]
        major = severity.split("- Major:", 1)[1].split("- Minor:", 1)[0]
        minor = severity.split("- Minor:", 1)[1]
        self.assertIn("a replaced code path left in place that grep of names and literals shows has no reference", maintain)
        self.assertIn("`## Replaced paths`", maintain)
        self.assertIn("an old replaced path left with no reference", major)
        self.assertNotIn("replaced path", minor)

    def test_reviewer_checks_every_listed_usage(self):
        """Verify the reviewer judges each usage listed in REQUIREMENTS against the code at HEAD, not the diff."""
        steps = read("agents", f"{AGENTS['review']}.md").split("<steps>", 1)[1].split("</steps>", 1)[0]
        check = steps.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        usage = flat(check.split("- Usages:", 1)[1].split("\n   - ", 1)[0])
        self.assertNotIn("handled by the diff", usage)
        for token in (
            "`Related files or areas` of `REQUIREMENTS`",
            "read that file:line at `HEAD`",
            "not only in the diff",
            "the commit handling it may precede `BASE`",
            "handled at `HEAD`, or out of scope on purpose as marked",
            "marked in scope but still unhandled at `HEAD` is a finding",
            "(that spot's file:line)",
            "find it at `HEAD` by the name or literal near it",
            "not the absolute line number",
            "Major, or Blocker when it makes an acceptance criterion fail",
        ):
            with self.subTest(token=token):
                self.assertIn(token, usage)

    def test_reviewer_uses_comment_check_output(self):
        """Verify B5 passes COMMENT_CHECK to fw-6-review, which lists added comments from the script and still rechecks old ones."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        inputs = reviewer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
        self.assertEqual(declared, {"REQUIREMENTS", "BASE", "STORY_BASE", "COMMENT_POLICY", "COMMENT_CHECK", "PERFORMANCE_POLICY", "STANDARDS"})

        body = workflow_text().split("---", 2)[2]
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        spawn = b4.split("\n1. ", 1)[1].split("\n2. ", 1)[0]
        self.assertEqual(set(re.findall(r"`([A-Z_]{2,})`", spawn)), declared)
        self.assertIn("`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`", flat(spawn))

        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        comment = flat(steps.split("- Comment:", 1)[1].split("\n   - ", 1)[0])
        for token in (
            "`sh <COMMENT_CHECK> <BASE>`",
            "use the output as the list of added comments",
            "per `COMMENT_POLICY`",
            "exit 2",
            "find the added comments in the diff yourself",
            "existing comments in changed functions/blocks",
        ):
            with self.subTest(token=token):
                self.assertIn(token, comment)
        self.assertNotRegex(steps, r"(?i)\brun(s|ning)? (a |the )?(build|test)|test command")

    def test_reviewer_rates_weak_base_and_symptom_patch_major(self):
        """Verify the reviewer checks for building on a weak base and for symptom patches, and rates both Major."""
        reviewer = (ROOT_DIR / "agents" / f"{AGENTS['review']}.md").read_text(encoding="utf-8")
        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        maintain = " ".join(steps.split("- Maintain:", 1)[1].split("\n   - ", 1)[0].split())
        self.assertIn("builds on off-standard or mixed-responsibility code without refactoring the touched part", maintain)
        self.assertIn("patches a symptom instead of fixing the root cause", maintain)
        severity = reviewer.split("<severity>", 1)[1].split("</severity>", 1)[0]
        major = " ".join(severity.split("- Major:", 1)[1].split("\n- ", 1)[0].split())
        self.assertIn("builds on a poor base without refactoring the touched part", major)
        self.assertIn("patches a symptom instead of the root cause", major)
        minor = severity.split("- Minor:", 1)[1]
        self.assertNotIn("symptom", minor)

        self.assertNotIn("poor base", minor)

        read_log = " ".join(steps.split("\n2. ", 1)[1].split("\n3. ", 1)[0].split())
        self.assertIn("`git log BASE..HEAD` with bodies", read_log)
        boy = " ".join(steps.split("- Boy Scout:", 1)[1].split("\n   - ", 1)[0].split())
        for token in ("`## Boy Scout` of `legacy-refactoring`", "`refactor` commit before it", "no improvement: <reason>", "pure config excepted"):
            with self.subTest(token=token):
                self.assertIn(token, boy)
        self.assertIn("a Boy Scout improvement that is only cosmetic", major)
        self.assertIn("changes behaviour", major)
        self.assertIn("an item editing an existing file with no improvement and no reason", " ".join(minor.split()))

    def test_reviewer_holds_the_former_diff_check_rules(self):
        """Verify fw-6-review holds the test and scope rules diff-check used to run, rating loosened tests Blocker and out-of-scope files Major (#151)."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        test_rule = flat(steps.split("- Test:", 1)[1].split("\n   - ", 1)[0])
        for token in (
            "no test or assertion deleted, loosened or skipped",
            "except a test deleted under the exception in `## Replaced paths` of `legacy-refactoring`",
            "A change per an `Auto-decided by brainstorm` line of `REQUIREMENTS` that only narrows where a ban applies is not loosening if the guarded case is still caught",
            "A test this branch added (absent from `git show STORY_BASE:<file>`) must match an AC of `REQUIREMENTS` (feature test) or the behaviour at `STORY_BASE` (characterization test); otherwise it is loosening",
        ):
            with self.subTest(token=token):
                self.assertIn(token, test_rule)
        self.assertIn("- Scope: changes or files outside the requirements.", steps)
        severity = reviewer.split("<severity>", 1)[1].split("</severity>", 1)[0]
        blocker = flat(severity.split("- Blocker:", 1)[1].split("\n- ", 1)[0])
        major = flat(severity.split("- Major:", 1)[1].split("\n- ", 1)[0])
        self.assertIn("test or assertion deleted, skipped or loosened", blocker)
        self.assertIn("a file outside the requirements", major)

    def test_implementer_deletes_replaced_path_and_tags_outdated_lines(self):
        """Verify the implementer points at the replaced-path rule and defines the outdated tag once, in the output."""

        text = read("agents", "fw-4-implement.md")
        steps = text.split("<steps>", 1)[1].split("</steps>", 1)[0]
        output = text.split("<output>", 1)[1].split("</output>", 1)[0]
        step_3_2 = " ".join(steps.split("   2. Code only that item.", 1)[1].split("   3. `KIND: step table`", 1)[0].split())
        self.assertIn("`## Replaced paths`", step_3_2)
        self.assertIn("`[outdated]`", step_3_2)
        definition = "`[outdated] <file:line>[, <file:line>...] <pattern> → <replacement standard>`"
        self.assertIn(definition, " ".join(output.split()))
        self.assertNotIn(definition, " ".join(steps.split()))

    def test_implementer_runs_no_test_outside_failed_checks(self):
        """Verify the implementer writes tests first but runs no test, build or lint for step rows and findings, reruns only the red test files of a failed check, and reports the test file of each item."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        self.assertNotIn("CHECKS", implementer)
        self.assertNotIn("Fix base", implementer)
        for gone in ("see it fail", "see it pass", "red exit code", "do TDD", "Item tests green"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, implementer)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        baseline = steps.split("\n2. ", 1)[1].split("\n3. ", 1)[0]
        self.assertNotIn("run", baseline.lower())
        code = " ".join(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0].split())
        self.assertIn("write the test first, then the code, the test in the item's commit; run no test (substep 3)", code)
        run = " ".join(steps.split("\n   3. ", 1)[1].split("\n   4. ", 1)[0].split())
        for token in (
            "`KIND: step table` and `KIND: findings`: run no test, build or lint, not even the item's test file; tests first run in step 4",
            "`no item test: <reason>`, for every `KIND`",
            "`KIND: verify`: run only the test files the error lines point to",
            "green is exit 0 on their own",
            "Do not rerun the whole red command, no build, no full test suite, no lint",
            "An error outside test files (build, compile): fix from the error lines, run nothing but the `Compile check`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, run)
        self.assertLess(run.index("`KIND: step table`"), run.index("`KIND: verify`"))
        commit = " ".join(steps.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0].split())
        for token in (
            "Make one commit for the item (`KIND: verify` with a red test file: once it is green at substep 3)",
            "A commit may contain unrun tests; later fixes are always new commits",
            "A repo pre-commit hook blocking the commit: do substep 5 with reason `pre-commit: <error line>`",
            "no `--no-verify`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, commit)
        failed = " ".join(steps.split("\n   5. ", 1)[1].split())
        self.assertIn("Item `failed` (`KIND: verify` still red after 2 fixes, the `Compile check` still red after 5, or a pre-commit hook blocks the commit)", failed)
        output = " ".join(implementer.split("<output>", 1)[1].split())
        for token in (
            "Item tests, one line per item: `<#> | <test file written or changed>`",
            "`<#>, <#> | no item test: <reason>`",
            "`KIND: verify` adds to the item's line `| <command run> | last exit code`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, output)
        self.assertIn("running only the compile check, a batch check and a failed check's red test files", vi.parse_frontmatter(implementer)["description"])

    def test_implementer_runs_the_compile_check_before_each_commit(self):
        """Verify B1 records one fast compile check, the implementer runs it before each code commit in every KIND, a slow or unavailable one cannot stall the batch, and Verify does not repeat it."""
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Requirements"))
        for token in ("`Compile check: <command>`", "without running tests, linting or packaging", "or `Compile check: none`",
                      "a `Batch check:` line with at most two commands, each in backticks", "with `<item tests>` where they go",
                      "and its fast lint; or `Batch check: none`", "B5 skips this line too"):
            with self.subTest(b1=token):
                self.assertIn(token, b1)
        steps = section_of_tag(read("agents", f"{AGENTS['implement']}.md"), "steps")
        run = flat(steps.split("\n   3. ", 1)[1].split("\n   4. ", 1)[0])
        for token in (
            "Every `KIND`: before the commit of an item that changes code, run the `Compile check` of `REQUIREMENTS`",
            "do not reread files to check signatures, imports or types by hand",
            "No such line, or `none`: run nothing",
            "over 20 seconds: from then on run it only before the last item's commit",
            "`Compile fix: <hash>`",
            "`compile check unavailable: <error line>`",
        ):
            with self.subTest(implement=token):
                self.assertIn(token, run)
        b4 = flat(read("skills", "feature-workflow", "b4-code.md"))
        self.assertIn("Three exceptions: the `Compile check`", b4)
        self.assertIn("except its `Compile check` and `Batch check` lines", flat(read("skills", "feature-workflow", "b5-verify.md")))
        self.assertIn("The `Compile check`, `Measure command` and `Batch check` exceptions are in `b4-code.md`",
                      flat(read("skills", "feature-workflow", "story-size.md")))
        b4_readme = flat(read("README.md")).split("**B4 Code**", 1)[1].split("**B5 Verify**", 1)[0]
        self.assertIn("`Compile check`", b4_readme)

    def test_implementer_runs_one_batch_check_after_the_last_item(self):
        """Verify the implementer runs the Batch check once after the last item through run-commands.sh with a 300 s limit, fixes at most 2 rounds, leaves baseline red tests alone, and reports it."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        inputs = flat(section_of_tag(implementer, "inputs"))
        for token in ("`RUN_COMMANDS`: absolute path to `run-commands.sh`", "`BASELINE_RED`: the tests and error lines already red before the story, one `<command> | <test or error line>` per line, or `none`",
                      "or a command a batch check left red"):
            with self.subTest(inputs=token):
                self.assertIn(token, inputs)
        check = flat(section_of_tag(implementer, "steps").split("\n4. After the last item", 1)[1])
        for token in (
            "when `STEP` has a `KIND: step table` or `KIND: findings` block",
            "once from the repo root, with the Bash `timeout` at 360000",
            "`bash <RUN_COMMANDS> 300 '<command>' '<command>'`",
            "Replace `<item tests>` with the test files this list wrote or changed",
            "no such file: leave that command out",
            "No such line, `none`, no commit made, or a list that stopped early: run nothing",
            "Report `batch check timed out`; do not rerun",
            "A red test or error line in `BASELINE_RED` (error lines compare without line numbers; the same line more often than on the list is new): report it, never fix it",
            "in new `fix` commits, then run the check again. At most 2 fix rounds; still red: report it and keep every commit",
            "that needs a new expectation: do not edit it unless substep 2 of step 3 allows it. Not allowed: report",
            "`failed existing test needs a new expectation: <test>; history: ...`",
        ):
            with self.subTest(check=token):
                self.assertIn(token, check)
        output = flat(section_of_tag(implementer, "output"))
        for token in (
            "not counting item 6",
            "`Batch check: <green | red | not run: <reason>> | <s>s | fix rounds: <0-2> | <fix hashes or none>`",
            "`batch check timed out | <s>s | fix rounds: <0-2> | <fix hashes or none>`",
            "`Red before the story: <tests or error lines>`",
            "each `failed existing test needs a new expectation: <test>; history: ...` line of step 4",
            "with each `failed existing test needs a new expectation` line of item 6",
            "at most 20 error lines",
            "and the batch check line",
        ):
            with self.subTest(output=token):
                self.assertIn(token, flat(implementer.split("<output>", 1)[1]))
        self.assertIn("At most 45 lines", output)
        spawn = flat(read("skills", "feature-workflow", "b4-code.md"))
        self.assertIn("`RUN_COMMANDS`: `${CLAUDE_SKILL_DIR}/run-commands.sh`", spawn)
        self.assertIn("lines under `## Red before the story` of `DIR/baseline.md` that are not `fix asked`; no such file or line: `none`", spawn)
        self.assertIn("and the `Batch check`, once after the last row", spawn)

    def test_implementer_may_fix_tests_the_story_added(self):
        """Verify a failed check may fix a test added after STORY_BASE only to match BASE behaviour or the AC, while a test that existed at STORY_BASE keeps the blocker flow."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        inputs = flat(implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        self.assertIn("`STORY_BASE`: the story's base commit (`BASE` in `04-implementation.md`)", inputs)
        self.assertIn("`git show STORY_BASE:<file>` does not contain it", inputs)
        code = flat(implementer.split("<steps>", 1)[1].split("\n   3. ", 1)[0])
        for token in (
            "`KIND: verify` with a red test this branch added (not at `STORY_BASE`): edit that test only",
            "a characterization test is wrong about the behaviour at `STORY_BASE` (match that behaviour)",
            "a feature test contradicts an AC of `REQUIREMENTS` (match the AC); otherwise fix the code",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertLess(code.index("An existing test (present at `STORY_BASE`)"), code.index("test this branch added (not at `STORY_BASE`)"))

    def test_b4_records_item_tests(self):
        """Verify B4 copies each item's test line into ## Item tests of 04-implementation.md."""
        body = workflow_text().split("---", 2)[2]
        b4 = flat(read("skills", "feature-workflow", "b4-code.md"))
        self.assertIn("into section `## Item tests` of `04-implementation.md`", b4)
        self.assertIn("`## Item tests`", flat(body.split(f"## {STEPS['code']}.", 1)[1].split("\n## ", 1)[0]))

    def test_feature_workflow_verify_reports_comment_check_without_failing(self):
        """Verify B6 passes the comment-check script, records its result in 06-verify.md, never turns red on hits, and reports it."""
        body = workflow_text().split("---", 2)[2]
        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        spawn = next(item for item in re.split(r"\n\d\. ", verify_step) if f"new `{AGENTS['verify']}`" in item)
        flat_spawn = " ".join(spawn.split())
        self.assertIn("`COMMENT_CHECK` (`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`)", flat_spawn)
        self.assertIn("`BASE`", flat_spawn)
        flat_verify = " ".join(verify_step.split())
        for token in (
            "the comment check result (exit code, hit count, hit lines)",
            f"Comment check hits do not turn {STEPS['verify']} red and open no `Fix loop`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_verify)
        report = " ".join(body.split("## Final report", 1)[1].split())
        self.assertIn(f"that run's comment check", report)

    def test_only_verify_runs_checks(self):
        """Verify that among the fw-* agents only fw-5-verify declares and runs CHECKS, and that feature-workflow passes CHECKS only in the fw-5-verify spawn of B6, so a story runs the checks once when nothing needs fixing."""
        for path in sorted((ROOT_DIR / "agents").glob("fw-*.md")):
            text = path.read_text(encoding="utf-8")
            inputs = text.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
            declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
            steps = text.split("<steps>", 1)[1].split("</steps>", 1)[0]
            is_verify = path.stem == AGENTS['verify']
            with self.subTest(agent=path.stem):
                self.assertEqual("CHECKS" in declared, is_verify)
                self.assertEqual("CHECKS" in text, is_verify)
                self.assertEqual("in `CHECKS`" in steps, is_verify)

        no_full_run = {
            AGENTS['implement']: "Do not rerun the whole red command, no build, no full test suite, no lint",
            AGENTS['evidence']: "Build only the installable app; do not run tests or any command in `Build and test commands`",
        }
        for name, rule in no_full_run.items():
            steps = (ROOT_DIR / "agents" / f"{name}.md").read_text(encoding="utf-8").split("<steps>", 1)[1].split("</steps>", 1)[0]
            with self.subTest(agent=name):
                self.assertIn(rule, " ".join(steps.split()))

        reviewer = (ROOT_DIR / "agents" / f"{AGENTS['review']}.md").read_text(encoding="utf-8")
        review_steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        self.assertNotRegex(review_steps, r"(?i)\brun(s|ning)? (a |the )?(build|test)|test command")
        self.assertNotIn("test command", reviewer.split("<output>", 1)[1])
        review_constraints = " ".join(reviewer.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        self.assertIn("Static review: run no build or test command", review_constraints)
        self.assertIn(f"build and tests are checked by {STEPS['verify']} (`{AGENTS['verify']}`)", review_constraints)
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("runs the tests", readme)
        self.assertNotIn("the reviewer's run", readme)
        self.assertIn(f"runs no build or test command ({STEPS['verify']} checks those)", readme)

        body = workflow_text().split("---", 2)[2]
        self.assertEqual(body.count("CHECKS"), 1)
        self.assertNotIn("reviewer's test", body)
        self.assertIn(f"`{AGENTS['review']}` reviews statically and runs no build or test command", " ".join(body.split()))
        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        spawn = next(item for item in re.split(r"\n\d\. ", verify_step) if "CHECKS" in item)
        self.assertIn(f"new `{AGENTS['verify']}`", spawn)
        self.assertIn("Pass `REQUIREMENTS`", spawn)
        self.assertIn("The full build and tests run only in this step", " ".join(verify_step.split()))
        for skill in sorted((ROOT_DIR / "skills").glob("*/*.md")):
            if skill.parent.name == "feature-workflow":
                continue
            with self.subTest(skill=str(skill.relative_to(ROOT_DIR))):
                self.assertNotIn("`CHECKS`", skill.read_text(encoding="utf-8"))

    def test_evidence_agent_is_blind_and_writes_only_evidence(self):
        """Verify the evidence agent's tools, inputs, capture statuses, and that it writes only to its RUN_DIR."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        frontmatter = vi.parse_frontmatter(agent)
        self.assertEqual(frontmatter["name"], AGENTS['evidence'])
        self.assertEqual(sorted(frontmatter["tools"]), ["Bash", "Glob", "Grep", "Read", "Write"])
        self.assertNotIn("Edit", frontmatter["tools"])
        self.assertEqual(frontmatter["model"], EXPECTED_MODELS[AGENTS['evidence']])
        self.assertNotIn("-review", frontmatter["name"])

        inputs = agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertNotIn("CHECKS", agent)
        for token in ("`REQUIREMENTS`", "`BASE`", "`EVIDENCE_DIR`", "`DIR/evidence/`", "say what is missing and stop"):
            with self.subTest(token=token):
                self.assertIn(token, inputs)

        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        for token in ("Read no other file in the ticket folder (the one holding `REQUIREMENTS`)", "`git rev-parse --short HEAD`", "`RUN_DIR` = `EVIDENCE_DIR/<HEAD>-<timestamp>/`", "`mkdir RUN_DIR` without `-p`", "Every file of this run goes in `RUN_DIR`", "`command -v`", "Use only tools already present", "Record video first", "`screenshots only: <reason>`", "`unchecked: <reason>`", "do not copy old files"):
            with self.subTest(token=token):
                self.assertIn(token, steps)

        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        banned = f"Do not read `02-solution.md` or `{TICKET['implementation']}`."
        self.assertIn(banned, constraints)
        for hidden in ("02-solution.md", TICKET['implementation']):
            with self.subTest(hidden=hidden):
                self.assertEqual(agent.count(hidden), 1)
        for token in ("Create evidence files only in `RUN_DIR`", "Edit no code", "Do not commit", "or spawn a subagent"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)

        output = agent.split("<output>", 1)[1]
        self.assertNotIn("| # | Status |", output)
        for status in ("`video: <file>`", "`screenshots only: <reason>`", "`unchecked: <reason>`"):
            with self.subTest(status=status):
                self.assertIn(status, output)

    def test_evidence_agent_captures_only_ui_without_tests_or_install(self):
        """Verify fw-7-evidence only records the changed UI with a recorder from its platform table, video first, builds only installable app variants but runs no test, installs nothing, and grades no AC.

        Issue #92 narrowed the no-build rule of 28edd22: the agent may build the app variants it records, never tests.
        """
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        self.assertNotIn("CHECKS", agent)
        self.assertNotIn("check commands", agent)
        self.assertNotRegex(agent, r"Acceptance check|Grader|not met|awaiting sign-off|AC table")
        description = vi.parse_frontmatter(agent)["description"]
        self.assertNotIn("Run the checks", description)
        self.assertNotIn("without running the build or tests", description)
        self.assertNotIn("as a fallback", description)
        self.assertIn("requested video or screenshots", description)
        self.assertIn("building only the app variants it needs, without running tests", description)
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        flat_steps = " ".join(steps.split())
        for token in (
            "Build only the installable app; do not run tests or any command in `Build and test commands`: Verify already ran them",
            "Take no logs",
            "`UI` missing or `none`: return `error no UI`",
            "with `command -v`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_steps)
        for row in ("- Android: video", "- iOS simulator: video", "- Web: video", "- CLI/TUI: video"):
            with self.subTest(row=row):
                self.assertIn(row, steps)
        self.assertLess(flat_steps.index("Record video first"), flat_steps.index("`screenshots only: <reason>`"))
        self.assertLess(flat_steps.index("`screenshots only: <reason>`"), flat_steps.index("`unchecked: <reason>`"))
        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        self.assertIn("install no new tool", constraints)
        self.assertNotIn("do not run builds or tests", agent)
        self.assertEqual(agent.lower().count("do not run tests"), 1)
        self.assertIn("except the temporary build worktree of step 4 (outside the repo, removed when done)", constraints)
        self.assertIn("Web: Playwright if the repo already has it", flat_steps)
        self.assertNotIn("Playwright already in the repo", agent)
        output = " ".join(agent.split("<output>", 1)[1].split())
        self.assertIn("Status, exactly one of: `video: <file>`, `screenshots only: <reason>`, `unchecked: <reason>`", output)
        self.assertNotIn("red command", output)

    def test_evidence_agent_builds_variants_in_parallel_worktrees(self):
        """Verify fw-7-evidence builds every app variant, even a single one, in its own worktree outside the repo, in the background, at most 2 at once, waits for all, and removes the worktrees (issue #92)."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        build = items["4"]
        for token in (
            "Needs more than one app build (BASE and HEAD, or config variants)",
            "each variant in its own git worktree outside the repo (`mktemp -d`, `git worktree add --detach`)",
            "in the background",
            "at most 2 builds at once",
            "do not use `wait -n`",
            "wait for all builds to finish before recording",
            "`git worktree remove` each worktree when done, even on error",
            "The app build to record is already installed: use it",
            "even once, do every build in a worktree",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        self.assertNotIn("in place", build)
        for token in (
            "copy, from the main repo to the same worktree path, the gitignored files the build needs",
            "(`local.properties`, `google-services.json`, keystore, `.env`)",
            "never committing or editing them",
            "`build <variant> error: <error line>`",
            "even on error (`--force`, as builds leave untracked files), then `git worktree prune`",
        ):
            with self.subTest(ignored_file_token=token):
                self.assertIn(token, build)
        self.assertLess(build.index("`git worktree add --detach`"), build.index("gitignored files the build needs"))
        self.assertLess(build.index("wait for all builds to finish before recording"), build.index("Record video first"))
        self.assertEqual(vi.parse_frontmatter(agent)["tools"], ["Read", "Bash", "Grep", "Glob", "Write"])
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        row = next(line for line in readme.splitlines() if line.startswith(f"| [`{AGENTS['evidence']}`]"))
        self.assertNotIn("no build or test", row)
        self.assertIn("builds the app variants it records in parallel worktrees; runs no tests", row)

    def test_evidence_agent_runs_each_build_as_a_background_call(self):
        """Verify fw-7-evidence runs each build as its own background Bash call that logs to RUN_DIR, since a cold build can outlast the 10 minute cap of a foreground call that backgrounds with `&` and `wait` (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        build = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}["4"]
        for token in (
            "Run each build in the background as its own Bash call with `run_in_background: true`",
            "writing log and exit code into `RUN_DIR` (`build-<variant>.log`, `build-<variant>.exit`",
            "exceed 10 minutes",
            "do not use `wait -n` or `&` then `wait` in one Bash call",
            "the next build starts only when a running one has its exit file",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        self.assertNotIn("in pairs then `wait`", build)
        self.assertLess(build.index("has its exit file"), build.index("wait for all builds to finish before recording"))

    def test_evidence_agent_clears_orphan_build_worktrees_first(self):
        """Verify fw-7-evidence names its build worktrees with a fixed prefix and, before the first build, removes the ones an interrupted run left behind, since they can hold copied keystores and `.env` files (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        build = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}["4"]
        for token in (
            "prefix `fw6-build.` (`mktemp -d -t fw6-build.XXXXXX`)",
            "Before the first build, clean up worktrees an interrupted run left",
            "every worktree in `git worktree list` whose name starts with that prefix",
            "`git worktree remove --force`, and `rm -rf` what remains on disk",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        cleanup = build.index("Before the first build")
        self.assertLess(cleanup, build.index("`git worktree prune`", cleanup))
        self.assertLess(cleanup, build.index("in the background"))

    def test_evidence_agent_captures_only_photos_when_asked(self):
        """Verify fw-7-evidence takes `EVIDENCE_KIND`, only takes screenshots for `screenshots`, and reads a late `Run environment` from 07-evidence.md; B7 passes the kind (#147)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = " ".join(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0].split())
        self.assertIn("- `EVIDENCE_KIND`: `video` or `screenshots`, the `UI evidence` value B7 reads at step 2.", inputs)
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        for token in (
            "`Run environment` section",
            "in `07-evidence.md` beside it if that file has the section",
            "except `07-evidence.md`",
        ):
            with self.subTest(step=1, token=token):
                self.assertIn(token, items["1"])
        for token in (
            "unless `EVIDENCE_KIND` is `screenshots`: then only screenshot each changed screen",
            "writing `screenshots only: the user asked only for screenshots`",
        ):
            with self.subTest(step=4, token=token):
                self.assertIn(token, items["4"])
        self.assertEqual(agent.count("the user asked only for screenshots"), 1)
        self.assertNotIn("the user asked only for screenshots", agent.split("<output>", 1)[1])

        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        spawn = " ".join(next(item for item in re.split(r"\n\d\. ", section) if f"new `{AGENTS['evidence']}`" in item).split())
        self.assertIn("`EVIDENCE_KIND` = the `UI evidence` value of step 2", spawn)
        self.assertNotIn("With UI: spawn", " ".join(section.split()))
        self.assertTrue(spawn.startswith("Otherwise: spawn"))

    def test_evidence_agent_uses_recorded_run_environment(self):
        """Verify fw-7-evidence reads `Run environment` from REQUIREMENTS, uses the recorded device, account and config, and does not return `unchecked` for information that section already gives."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        for token in ("`Run environment` section (device, test account, how config is supplied) in `REQUIREMENTS`",):
            with self.subTest(step=1, token=token):
                self.assertIn(token, items["1"])
        for token in (
            "with the device, account and config recorded in `Run environment`",
            "(recorded device unusable, app will not open): write `unchecked: <reason>`",
            "never for lacking information `Run environment` already has",
        ):
            with self.subTest(step=4, token=token):
                self.assertIn(token, items["4"])

    def test_feature_workflow_boots_device_early_in_b3(self):
        """Verify B4 points to b4-device-boot.md, which boots only an emulator or simulator in the background and records its id, and B7 passes that id as the optional DEVICE input that fw-7-evidence falls back from when offline (issue #92)."""
        skill = workflow_text()
        b3 = flat(section(skill, f"## {STEPS['code']}. Code"))
        branch_step = b3.split(" 4. ", 1)[1].split(" 5. ", 1)[0]
        for token in ("[`b4-device-boot.md`](b4-device-boot.md)", "`${CLAUDE_SKILL_DIR}/b4-device-boot.md`"):
            with self.subTest(token=token):
                self.assertIn(token, branch_step)
        self.assertLess(branch_step.index("`git switch -c feature/<SLUG>`"), branch_step.index("`b4-device-boot.md`"))
        self.assertNotIn("`UI` needs an emulator", branch_step)

        boot = flat(read("skills", "feature-workflow", "b4-device-boot.md"))
        for token in (
            f"Read by {STEPS['code']} of `/feature-workflow`",
            "Only when `UI evidence` is not `none` (a missing field counts as `none`)",
            "`UI evidence` `none` or missing: no boot, no `Device` line, even when `UI` is Android or iOS",
            "`UI` is Android or iOS",
            "`Run environment` names an emulator or simulator",
            "Real device, Web, CLI/TUI or `UI: none`: no boot",
            "`run_in_background: true`",
            f"do not wait for the boot or block {STEPS['code']}",
            "`emulator -avd <avd> -port <port>`",
            "`sys.boot_completed`",
            "`xcrun simctl boot <udid>`",
            "`xcrun simctl bootstatus <udid>`",
            "`Device: <id>, boot <start time>`",
            "`ready after <s>s`",
            f"together with `BASE` at step 4 of {STEPS['code']}, when `{TICKET['implementation']}` is first written",
        ):
            with self.subTest(token=token):
                self.assertIn(token, boot)
        self.assertNotIn(f"Write right away into `{TICKET['implementation']}`", boot)

        b6 = flat(section(skill, f"## {STEPS['evidence']}. Evidence"))
        spawn = b6.split(" 3. ", 1)[1].split(" 4. ", 1)[0]
        self.assertIn(f"`DEVICE` = id in the `Device` line {STEPS['code']} wrote, if any", spawn)

        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = flat(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        for token in (
            f"- `DEVICE` (optional): emulator or simulator id the main session booted early in {STEPS['code']}",
            "online (`adb devices`, `xcrun simctl list devices booted`): use it",
            "else the device recorded in `Run environment`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, inputs)

    def test_evidence_agent_waits_for_early_boot_device(self):
        """Verify fw-7-evidence waits for a listed but still booting DEVICE and times that wait, instead of recording on it as soon as `adb devices` or `simctl` lists it (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = flat(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        device = inputs.split("- `DEVICE` (optional)", 1)[1]
        for token in (
            "Online here means the id is in that list, even if still booting",
            "`adb -s <DEVICE> wait-for-device`",
            "`sys.boot_completed` is `1`",
            "`xcrun simctl bootstatus <DEVICE>`",
            "for `device wait`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, device)
        self.assertLess(device.index("wait for it to finish booting"), device.index("for `device wait`"))

    def test_evidence_timing_line_is_reported_and_copied(self):
        """Verify fw-7-evidence returns a `Timing` line with each build and the device wait in seconds, and B7 copies it and the boot time of the `Device` line B4 wrote into 07-evidence.md (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        output = flat(agent.split("<output>", 1)[1].split("</output>", 1)[0])
        for token in (
            "`Timing: build <variant>=<s>s, ...; device wait=<s>s`",
            "`build none`",
            "`date +%s`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, output)
        self.assertIn("At most 20 lines.", output)

        b6 = flat(section(workflow_text(), f"## {STEPS['evidence']}. Evidence"))
        spawn = b6.split(" 3. ", 1)[1].split(" 4. ", 1)[0]
        self.assertIn(f"`Device` line {STEPS['code']} wrote, if any (step 4 also copies that line's boot time)", spawn)
        record = b6.split(" 4. ", 1)[1].split(" 5. ", 1)[0]
        for token in (f"Write the run into `{TICKET['evidence']}`", "the files and the agent's `Timing` line"):
            with self.subTest(token=token):
                self.assertIn(token, record)
        exit_line = b6.split("**Out:**", 1)[1]
        self.assertIn(f"{STEPS['evidence']} status, files, the `Timing` line and boot time)", exit_line)

    def test_evidence_step_stays_under_line_budget(self):
        """Verify fw-7-evidence, without its shared `## Return` frame, plus the B7 section of SKILL.md stay under 124 lines.

        The ceiling was 97, below the 63 + 34 baseline of the per-AC evidence step; issue #92 raised it to the
        measured size plus 1 for the parallel variant build rule, the early-boot `DEVICE` input, the
        `Timing` line, copying the gitignored build files into each worktree, waiting for a still booting
        `DEVICE`, running each build as its own background call, and clearing build worktrees an interrupted run
        left behind. Issue #147 raised it from 117 to 124 (measured 123 plus 1) for the opt-in rule of B7 step 2:
        `UI evidence` read before `UI`, the `no evidence requested` status, and the `Run environment` questions
        asked when a late request meets `not needed`; then for the `EVIDENCE_KIND` input, its `screenshots` branch and
        reading `Run environment` from 07-evidence.md in the agent. Keep a fixed ceiling so the step cannot grow
        unseen. The `## Return` frame is guarded by check_return_frame, so it does not count.
        """
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        frame = vi.section(agent, vi.RETURN_HEADING)
        agent = agent.replace(frame, "").rstrip("\n")
        lines = workflow_text().splitlines()
        b6 = lines.index("## Do not") - lines.index(f"## {STEPS['evidence']}. Evidence")
        total = len(agent.splitlines()) + b6
        self.assertLess(total, 124)

    def test_feature_workflow_b6_status_set_is_shared(self):
        """Verify the B7 statuses defined by fw-7-evidence are copied verbatim by B7, Resume, and Final report, and that `unchecked` holds back done."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        statuses = re.findall(r"`((?:video|screenshots only|unchecked): <[^>]+>)`", agent.split("<output>", 1)[1])
        self.assertEqual(statuses, ["video: <file>", "screenshots only: <reason>", "unchecked: <reason>"])
        body = workflow_text().split("---", 2)[2]
        evidence = body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0]
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        report = " ".join(body.split("\n## Final report\n", 1)[1].split())
        for status in statuses:
            for name, part in ((STEPS['evidence'], evidence), ("Resume", resume)):
                with self.subTest(status=status, part=name):
                    self.assertIn(f"`{status}`", part)
        for name, part in ((STEPS['evidence'], evidence), ("Resume", resume)):
            with self.subTest(part=name):
                self.assertIn("`no UI`", part)
                self.assertIn("`no evidence requested`", part)
        for token in ("absolute path of each video or screenshot", f'{STEPS["evidence"]} status is `unchecked: <reason>`, report "waiting for a UI check" with the reason, not done'):
            with self.subTest(token=token):
                self.assertIn(token, report)
        for name, part in (("Resume", resume), ("Final report", report)):
            for gone in ("AC `not met`", "awaiting sign-off", "sign-off", "waiting for N AC checks"):
                with self.subTest(part=name, gone=gone):
                    self.assertNotIn(gone, part)
        for gone in ("`met`", "`not met`", "AC status table"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, evidence)

    def test_feature_workflow_verify_and_evidence_run_once_before_final_report(self):
        """Verify B5 runs the build and tests once after B4, B7 runs only on a green B5 at the current HEAD, and each step owns a fix loop that reruns B5 first."""
        body = workflow_text().split("---", 2)[2]
        self.assertLess(body.index(f"\n## {STEPS['verify']}. Verify\n"), body.index(f"\n## {STEPS['review']}."))
        self.assertLess(body.index(f"\n## {STEPS['review']}."), body.index(f"\n## {STEPS['evidence']}. Evidence\n"))
        self.assertEqual(body.count("`## Final evidence`") + read("skills", "feature-workflow", "resume.md").count("`## Final evidence`"), 0)
        verify_step = " ".join(body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            f"The full build and tests run only in this step, after {STEPS['code']}: once, plus a rerun after the {STEPS['review']} fix round and each `Fix loop` round.",
            "The baseline and the `Batch check` do not replace it",
            "A red command: read it per `## Read a verify run` of `${CLAUDE_SKILL_DIR}/baseline.md`",
            "`Failed tests` and error lines of red commands",
            f"{STEPS['code']}, steps 1-3 of {STEPS['review']} and the code agent do not run them; the verify after {STEPS['review']} fixes reuses steps 1-2",
            f"Record the run in `{TICKET['verify']}` as soon as the agent returns",
            "A red command: do not report done and spawn no fix agent here",
            f"Step 3 of {STEPS['review']} (`${{CLAUDE_SKILL_DIR}}/b6-review.md`) fixes it together with the findings, in one round, once both agents have returned",
            "Write `Status: done` once the run is recorded, green or red",
        ):
            with self.subTest(token=token):
                self.assertIn(token, verify_step)
        self.assertLess(verify_step.index("A red command: read it per `## Read a verify run`"), verify_step.index("Then write `Status: done`"))
        self.assertIn("read its red commands per `## Read a verify run` of `${CLAUDE_SKILL_DIR}/baseline.md`, then write `Status: done`",
                      flat(read("skills", "feature-workflow", "resume.md")))
        evidence_step = " ".join(body.split(f"\n## {STEPS['evidence']}. Evidence\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            f"Run only when the latest verify (`## Verify after fixes` of `{TICKET['review']}` if present, else `{TICKET['verify']}`) has no red command and its `HEAD` equals `git rev-parse --short HEAD`",
            f"Otherwise verify again",
            "Never capture evidence on code that has not passed build and test",
            f"Write the run into `{TICKET['evidence']}`",
            "`RUN_DIR` the agent returned, the status copied as is",
        ):
            with self.subTest(token=token):
                self.assertIn(token, evidence_step)
        self.assertNotIn("Fix per `Fix loop`", evidence_step)
        self.assertLess(evidence_step.index("Otherwise verify again"), evidence_step.index(f"new `{AGENTS['evidence']}`"))
        fix_loop = body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        flat_fix = " ".join(fix_loop.split())
        for token in (
            f"For red commands in a verify after the {STEPS['review']} fix round",
            f"A red command in `{TICKET['verify']}` goes to the {STEPS['review']} fix round first; {STEPS['evidence']} has no fix loop",
            f"The step file is `{TICKET['review']}`, section `## Verify after fixes`",
            f"spawn a new `{AGENTS['implement']}` with the inputs of step 5 of {STEPS['code']}, `STEP` = the step's red items",
            f"Then rerun verify with a new `{AGENTS['verify']}`.",
            "On an `<#> failed` item from the fix agent, still rerun for a fresh result; the round counts",
            "At most 2 fix rounds, counted in the step file",
            "Still red after 2: stop and report",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_fix)
        for part in (fix_loop, evidence_step):
            self.assertNotIn(TICKET['implementation'], part)
        self.assertEqual(verify_step.count(TICKET['implementation']), 1)
        self.assertTrue(verify_step.startswith(f"**In:** `{TICKET['implementation']}`"))
        self.assertNotIn("runs exactly once", body)
        outside = body.replace(fix_loop, "")
        self.assertNotIn("Still red after 2", outside)
        report = body.split("## Final report", 1)[1]
        self.assertIn(f"After {STEPS['evidence']}, even if {STEPS['review']} fixed nothing, report:", report)
        for token in ("final Minor pass", f"as in step 7 of {STEPS['code']}", "open a new agent"):
            with self.subTest(token=token):
                self.assertNotIn(token, report)
        self.assertIn("in `## Findings` of", report)
        self.assertIn("\"Findings with missing evidence\": the `missing evidence` rows of `## Findings`", flat(report))
        self.assertIn("The `Baseline` line of `baseline.md` with its commands and seconds, and the tests `red before the story`, apart from the red commands", flat(report))
        reading = flat(section(read("skills", "feature-workflow", "baseline.md"), "## Read a verify run"))
        for token in (f"`{AGENTS['verify']}` never gets the list", "compare the `Failed tests` of each red command with the list, without the `fix asked` lines",
                      "For a command that names no test, `Failed tests` holds its error lines; compare them without their line numbers",
                      "The same line more often than on the list is a new failure",
                      "All of them are on the list: write `red before the story` next to the command",
                      "treat it as having no red command, and no agent gets it to fix",
                      "Any other failure, or `unknown`: it is a red command as usual"):
            with self.subTest(reading=token):
                self.assertIn(token, reading)

    def test_feature_workflow_fix_loop_reruns_verify_without_diff_check(self):
        """Verify each fix records HEAD first and reruns verify in a fresh agent with no diff check in between, and says which review covers the fix commits (#151)."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        section = body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        fix = " ".join(section.split())
        for token in (
            "Write the current `HEAD` into the step file as this round's fix base",
            f"Then rerun verify with a new `{AGENTS['verify']}`. No diff check between the two",
            "Commits of this loop only pass verify",
            "are listed in the `not reviewed` line of `Final report`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, fix)
        for gone in ("git diff", "Diff has a problem", "Diff is ok", "diff-check"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, fix)
        self.assertLess(fix.index("fix base"), fix.index("record the fix round"))

    def test_feature_workflow_fixer_error_without_items_stops(self):
        """Verify a B6 or B7 fixer that returns an error with no item lines stops the loop like B4 step 6."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        section = body.split("\n## Fix loop\n", 1)[1].split("\n## ", 1)[0]
        bullet = next(b for b in section.split("\n- ") if b.startswith(f"The fix `{AGENTS['implement']}` returns"))
        self.assertIn(f"returns `error` with no `<#>` line: stop and report as in step 6 of {STEPS['code']}", bullet)

    def test_feature_workflow_b6_fix_goes_straight_to_verify_before_b7(self):
        """Verify B6 reruns verify on fix commits with no diff check and no second review, the final report lists the unreviewed fix range, and Resume has one row per state (#146, #151)."""
        review = flat(section(read("skills", "feature-workflow", "b6-review.md"), f"## {STEPS['review']}. Review and fix"))
        step = review.split(" 4. ", 1)[1].split("**Out:**", 1)[0]
        for token in (
            f"spawn a new `{AGENTS['verify']}` at once",
            "with no diff check first",
            "section `## Verify after fixes` of `06-review.md`",
            "fix per `Fix loop` with step file `06-review.md`",
            f"Without a red command in step 3: do not spawn `{AGENTS['review']}` again: fix commits only pass verify, with no second review",
            "the range no reviewer saw on the `not reviewed` line",
            "`HEAD` differs from `Fix base`, even if the step 3 agent returned no `done` line",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        for gone in ("Diff check", "diff-check", "fw-5-review-check"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, review)
        self.assertLess(step.index(f"spawn a new `{AGENTS['verify']}` at once"), step.index("`Fix loop`"))
        self.assertEqual(review.count(f"Spawn agent `{AGENTS['review']}`"), 1)
        skill = read("skills", "feature-workflow", "SKILL.md")
        out = flat(section(skill, f"## {STEPS['review']}. Review and fix").split("**Out:**", 1)[1])
        for token in ("`## Verify after fixes`", "a `Fix base: <hash>` line when there are fix commits", "there is no fix commit (`HEAD` equals `Fix base`, or no `Fix base`)", "latest run in `## Verify after fixes` has no red command"):
            with self.subTest(out=token):
                self.assertIn(token, out)
        self.assertNotIn("Diff check", out)
        report = flat(skill.split("\n## Final report\n", 1)[1])
        self.assertIn("`not reviewed: <Fix base>..HEAD` when `06-review.md` has a `Fix base` other than `HEAD`", report)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b6 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        rows = (
            "With `Fix base` and `HEAD` other than `Fix base` (there are fix commits, even with no `done` line), and no run yet in `## Verify after fixes`, or none with the current `HEAD`",
            "Latest run in `## Verify after fixes` red: `Fix loop` with step file `06-review.md`",
            "never spawn `fw-6-review`",
        )
        for row in rows:
            with self.subTest(row=row):
                self.assertIn(row, resume_b6)
        positions = [resume_b6.index(row) for row in rows[:2]]
        self.assertEqual(positions, sorted(positions))

    def test_verify_and_review_run_together_and_share_one_fix_round(self):
        """Verify B5 and the B6 review start in one message, the fix round waits for both and takes red commands with the findings, and only fixes of a red command get a second review."""
        verify = flat(section(read("skills", "feature-workflow", "b5-verify.md"), f"## {STEPS['verify']}. Verify"))
        self.assertIn(f"In the same message as the reviewer of step 1 of {STEPS['review']}", verify)
        review = section(read("skills", "feature-workflow", "b6-review.md"), f"## {STEPS['review']}. Review and fix")
        first = flat(review.split("\n1. ", 1)[1].split("\n2. ", 1)[0])
        self.assertIn(f"in the same message as step 1 of {STEPS['verify']}", first)
        fix = flat(review.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        for token in (
            f"Start once both agents of step 1 have returned and `{TICKET['verify']}` has `Status: done`",
            f"A red command in the latest run of `{TICKET['verify']}` counts as an entry of that list and goes to the same agent",
            "section `## Red commands` of `06-review.md`",
        ):
            with self.subTest(fix=token):
                self.assertIn(token, fix)
        again = flat(review.split("\n5. ", 1)[1].split("**Out:**", 1)[0])
        for token in (
            "once, only when `## Red commands` has a row and the latest verify has no red command",
            f"Spawn a new `{AGENTS['review']}` with the inputs of step 1, except `BASE` = `Fix base`",
            "`Second review: <hash of the HEAD it read>`",
            "There is no third review",
        ):
            with self.subTest(again=token):
                self.assertIn(token, again)
        skill = read("skills", "feature-workflow", "SKILL.md")
        self.assertIn(f"Exception: the {STEPS['review']} review starts together with {STEPS['verify']}", flat(skill))
        self.assertIn("With a `Second review: <hash>` line, the range starts at that hash", flat(skill))
        out = flat(section(skill, f"## {STEPS['review']}. Review and fix").split("**Out:**", 1)[1])
        self.assertIn("With a row in `## Red commands`, the `Second review:` line of step 5", out)
        fix_loop = section(skill, "## Fix loop")
        self.assertNotIn("KIND: findings", fix_loop)
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn(f"Latest run green, `## Red commands` has a row and there is no `Second review:` line: step 5 of {STEPS['review']}", resume)
        self.assertIn(f"at the same time as the {STEPS['review']} review", flat(read("README.md")))

    def test_run_time_is_estimated_recorded_and_reported(self):
        """Verify run-time.md holds the clock, rates, targets and late notice, the planner estimates the size, and the final report shows the times."""
        run_time = read("skills", "feature-workflow", "run-time.md")
        clock = flat(section(run_time, "## Clock"))
        for token in ("`DIR/timing.md`", "`date '+%F %T'`", "Waiting does not count toward the target", "| Step | Start | End | Waiting for the user |", "Resumed run",
                      "`Baseline: <s> s, <done, unfinished or skipped>`", "`Batch check <batch or B6>: <s> s, <n> fix rounds` line per check",
                      "The baseline runs beside the steps and never counts in the total",
                      "A batch check lies inside the rows above, so it does not count again"):
            with self.subTest(clock=token):
                self.assertIn(token, clock)
        estimate = section(run_time, "## Estimate")
        minutes = {name: int(value) for name, value in re.findall(r"^\| (B3|B5 and B6 with one fix round) \| (\d+) \|$", estimate, flags=re.MULTILINE)}
        rates = [int(rate) for rate in re.findall(r"\| lines / (\d+) \|", estimate)]
        self.assertEqual(len(minutes), 2)
        self.assertEqual(len(rates), 2)
        for lines, fits in ((1000, True), (8417, False)):
            with self.subTest(code_lines=lines):
                self.assertEqual(sum(minutes.values()) + lines / rates[0] <= 30, fits)
        target = flat(section(run_time, "## Target"))
        for token in ("up to 30 minutes: target 30. Above: target 45", "could ship first as their own story", "Do not wait for an answer"):
            with self.subTest(target=token):
                self.assertIn(token, target)
        late = flat(section(run_time, "## Late run"))
        self.assertIn("tell the user at once", late)
        self.assertIn("Drop no check, finding or test to catch up", late)
        plan = read("agents", f"{AGENTS['plan']}.md")
        self.assertIn("Estimated size: <n> lines of code, <m> lines of docs", section_of_tag(plan, "plan-frame"))
        self.assertIn("Estimated size: <n> lines of code, <m> lines of docs", flat(estimate))
        skill = read("skills", "feature-workflow", "SKILL.md")
        self.assertIn("`${CLAUDE_SKILL_DIR}/run-time.md`", section(skill, "## Step transitions"))
        self.assertIn("per `## Report` of `run-time.md`", flat(section(skill, "## Final report")))
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("run-time.md"), "skills/feature-workflow/run-time.md")
        self.assertIn("(skills/feature-workflow/run-time.md)", read("README.md"))

    def test_feature_workflow_runs_a_baseline_before_coding(self):
        """Verify B1 starts one background baseline that B4 never waits for, records it, reports red tests without stopping, and ends only its own processes."""
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Requirements"))
        self.assertIn("Once the user has confirmed, start the baseline per `${CLAUDE_SKILL_DIR}/baseline.md` and go to B2 without waiting for it", b1)
        baseline = read("skills", "feature-workflow", "baseline.md")
        rules = {
            "start": ("`Resume` never starts one", "If `DIR/baseline.log` exists, run `## Stop` first", "without the `Compile check` and `Batch check` lines", "`Baseline: skipped: plan mode`",
                      "`Baseline: skipped: no check commands`", "`run_in_background: true`", "go on without waiting",
                      '"<absolute path to run-commands.sh>" 0', "The script is `${CLAUDE_SKILL_DIR}/run-commands.sh`", "Edit no file of the repo and switch no branch while it runs"),
            "record": ("`exit` lines and the failed test names", "once per occurrence", "never the whole log", "Commit: <HEAD at the start>",
                       "| Command | Exit code | Seconds |", "tell the user at once, in one short message with their names",
                       "Do not stop and ask nothing", "`| fix asked`"),
            "stop": ("wait until it is gone", "`Baseline: unfinished`", "*run-commands.sh*) kill \"$pid\"",
                     "Never use `pkill` or `killall`"),
        }
        parts = {
            "start": baseline.split("\n## Start\n", 1)[1].split("\n## Record\n", 1)[0],
            "record": baseline.split("\n## Record\n", 1)[1].split("\n## Stop\n", 1)[0],
            "stop": baseline.split("\n## Stop\n", 1)[1].split("\n## Read a verify run\n", 1)[0],
        }
        for part, tokens in rules.items():
            for token in tokens:
                with self.subTest(part=part, token=token):
                    self.assertIn(token, flat(parts[part]))
        b4_start = flat(read("skills", "feature-workflow", "b4-code.md")).split(" 4. A baseline still running:", 1)[1]
        self.assertTrue(b4_start.startswith(" end it per `## Stop` of `${CLAUDE_SKILL_DIR}/baseline.md` before anything else in this step."))
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("baseline.md"), "skills/feature-workflow/baseline.md")
        self.assertIn("(skills/feature-workflow/baseline.md)", read("README.md"))
        self.assertIn("Once you confirm, outside plan mode, when the repo has check commands", flat(read("README.md")))

    def test_review_once_tokens_are_gone_and_one_place_spawns_the_reviewer(self):
        """Verify the round-2 and old fix-review tokens are gone, and one place spawns the reviewer (#146 AC1)."""
        tokens = ("round 2", "No round 3", "Review of the fix round", "Fix base of round")
        paths = sorted(ROOT_DIR.glob("skills/*/*.md")) + sorted(ROOT_DIR.glob("agents/*.md")) + [ROOT_DIR / "README.md"]
        for path in paths:
            text = path.read_text(encoding="utf-8")
            for token in tokens:
                with self.subTest(file=str(path.relative_to(ROOT_DIR)), token=token):
                    self.assertNotIn(token, text)
        spawns = [
            path.name
            for path in sorted((ROOT_DIR / "skills" / "feature-workflow").glob("*.md"))
            if f"Spawn agent `{AGENTS['review']}`" in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(spawns, ["b6-review.md"])

    def test_feature_workflow_b4_fixes_each_round_with_one_agent(self):
        """Verify each B5 round hands every Blocker, Major, and in-diff Minor to one implementer and has no final Minor pass."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("Fix a Minor when the fix is small", body)
        self.assertNotIn("\n6. ", b4)
        self.assertNotIn("wait for the last round", b4)
        self.assertNotIn("final Minor pass", b4)
        fix_step = b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        for token in (f"Spawn exactly one new `{AGENTS['implement']}` for every Blocker, Major and every Minor whose file is in\n   `git diff --name-only BASE..HEAD` (files the story touched)", "A Minor whose file is not in that list gets `not fixed: outside the diff` in the `Status` column of `## Findings`", f"Pass inputs as in step 5 of {STEPS['code']}", "`STEP` = the list of those findings", "file:line, problem, evidence, suggested fix", "each finding with a new commit", "from the line the agent", "`<#> done <hash>` becomes `done <commit>`", "`<#> failed <reason>` becomes `failed <reason>`", "Blocker or Major\n   `failed`: stop and ask the user to redo or stop", "A `failed` Minor is only recorded, not a stop"):
            with self.subTest(token=token):
                self.assertIn(token, fix_step)
        self.assertIn("only when that list\n   is not empty (empty: spawn nothing)", fix_step)
        self.assertNotIn("file:line inside the diff", fix_step)
        self.assertNotIn("small Minor", body)
        self.assertNotIn("do not expand\n   scope", fix_step)
        resume_b4 = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split(f"At {STEPS['review']}:", 1)[1].split("\n6. ", 1)[0]
        self.assertIn(f"handle as in step 3 of {STEPS['review']}: a Minor whose file is outside\n   `git diff --name-only BASE..HEAD` gets `not fixed: outside the diff`", resume_b4)
        self.assertNotIn("copy the Minors", b4)
        out = b4.split("**Out:**", 1)[1]
        for token in ("\n   ## Findings\n", "| # | Severity | file:line | Problem | Evidence | Fix type | Status |", "Status: empty (not fixed yet), `done <commit>`, `failed <reason>`, `not fixed: <reason>`"):
            with self.subTest(token=token):
                self.assertIn(token, out)
        self.assertNotIn("\n   ## Minor\n", out)

    def test_no_step_spawns_the_removed_diff_check(self):
        """Verify fw-5-review-check and its diff-check are gone: the agent file is deleted and only the old-run rules of resume.md may name them (#151)."""
        self.assertFalse((ROOT_DIR / "agents" / "fw-5-review-check.md").exists())
        self.assertNotIn("fw-5-review-check", vi.ROLE_SKILLS)
        allowed = {"skills/feature-workflow/resume.md"}
        paths = [ROOT_DIR / "README.md"] + sorted((ROOT_DIR / "skills").rglob("*.md")) + sorted((ROOT_DIR / "agents").glob("*.md")) + sorted((ROOT_DIR / "scripts").glob("*.py"))
        for path in paths:
            rel = str(path.relative_to(ROOT_DIR))
            if rel in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            for gone in ("fw-5-review-check", "diff-check"):
                with self.subTest(file=rel, gone=gone):
                    self.assertNotIn(gone, text)

    def test_plan_review_is_gone(self):
        """Verify fw-3-plan-review and plan-review.md are deleted and nothing names the plan review (#170)."""
        self.assertFalse((ROOT_DIR / "agents" / "fw-3-plan-review.md").exists())
        self.assertFalse((ROOT_DIR / "skills" / "feature-workflow" / "plan-review.md").exists())
        self.assertNotIn("fw-3-plan-review", vi.ROLE_SKILLS)
        self.assertNotIn("plan-review.md", vi.SHARED_REFERENCE_FILES)
        paths = [ROOT_DIR / "README.md"] + sorted((ROOT_DIR / "skills").rglob("*.md")) + sorted((ROOT_DIR / "agents").glob("*.md")) + sorted((ROOT_DIR / "scripts").glob("*.py"))
        for path in paths:
            rel = str(path.relative_to(ROOT_DIR))
            text = path.read_text(encoding="utf-8")
            for gone in ("fw-3-plan-review", "plan-review.md", "Plan review"):
                with self.subTest(file=rel, gone=gone):
                    self.assertNotIn(gone, text)

    def test_feature_workflow_b6_sends_every_finding_without_a_finding_check(self):
        """Verify B6 spawns no finding checker, records every finding with its evidence or `missing evidence`, sends it to the fixer, and lists implementer rejections under `## Rejected findings` without stopping (#153)."""
        body = workflow_text().split("---", 2)[2]
        b6 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        record = flat(b6.split("\n2. ", 1)[1].split("\n3. ", 1)[0])
        for token in (
            f"Record every reviewer finding in `## Findings` of `{TICKET['review']}`, in the frame under **Out**",
            "as soon as the reviewer returns, before any fix",
            "with the reviewer's `#`, `Evidence` and `Fix type` kept",
            "There is no finding check: spawn no agent to refute one",
            "write `missing evidence`",
            "the finding still goes to the fix list",
            "An empty `Fix type` cell means `clear fix`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, record)
        for gone in ("`FINDINGS`", "verdict", "`unclear`", "## Verdict"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, b6)
        self.assertNotIn("new `fw-5-review-check` (in the plugin", b6)
        fix_step = flat(b6.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        for token in (
            "`<#> not fixed <reason>; evidence: <file:line>`",
            "write `not fixed: rejected` into `Status`",
            "copy the finding into section `## Rejected findings` in the frame `| # | Severity | file:line | Problem | Evidence against |`",
            "go on without asking the user",
            "a rejected finding does not count as a remaining Blocker or Major",
        ):
            with self.subTest(token=token):
                self.assertIn(token, fix_step)
        self.assertEqual(b6.count("\n4. "), 1)
        out = flat(b6.split("**Out:**", 1)[1])
        self.assertIn("`## Rejected findings`", out)
        out_part = flat(body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0].split("**Out:**", 1)[1])
        self.assertIn("Section `## Rejected findings` (the fix agent's `not fixed` lines)", out_part)

    def test_implementer_may_reject_a_wrong_finding_with_evidence(self):
        """Verify fw-4-implement may return `not fixed` with checkable evidence only for KIND: findings, without a commit, and keeps going (#153)."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = flat(implementer.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in (
            "`KIND: findings`: first read the finding's file:line and evidence at `HEAD`",
            "do not fix or commit, record `<#> not fixed <reason>; evidence: <file:line>` and go to the next item",
            "Evidence must be checkable (file:line, call path or `input → output`); without it, fix as any item",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        output = flat(implementer.split("<output>", 1)[1])
        self.assertIn("(`KIND: findings` only) `<#> not fixed <reason>; evidence: <file:line>`", output)
        coordinator = flat(read("skills", "feature-workflow", "coordinator.md"))
        self.assertIn("`<#> not fixed <reason>; evidence: <file:line>` under `Facts`", coordinator)
        self.assertNotIn("B6 checks findings", coordinator)

    def test_confirmed_findings_are_labeled_and_intent_changes_go_to_the_user(self):
        """Verify fw-6-review labels each finding clear fix or intent change, B5 keeps intent change out of STEP and always asks via blocker-decision.md, fw-0-blocker takes SUBJECT intent with (c) never met, and coordinator.md names the third blocker kind."""
        reviewer = flat(read("agents", f"{AGENTS['review']}.md").split("<output>", 1)[1])
        for token in (
            "`| # | Severity | file:line | Problem | Evidence | Fix type | Suggested fix |`",
            "`Fix type`: `intent change` when the fix forces changing an AC, `Out of scope`, an invariant or a `Decisions` line of `REQUIREMENTS`; otherwise `clear fix`",
        ):
            with self.subTest(file="reviewer", token=token):
                self.assertIn(token, reviewer)
        b5 = flat(section(read("skills", "feature-workflow", "b6-review.md"), f"## {STEPS['review']}. Review and fix"))
        for token in (
            "An `intent change` finding does not go into `STEP`",
            "with `SUBJECT` `intent`, always ask the user, never auto-decide",
            "like a `clear fix` finding of the same fix round",
            "`intent change: <option> (user's pick)`",
        ):
            with self.subTest(file="b5", token=token):
                self.assertIn(token, b5)
        decision = flat(read("skills", "feature-workflow", "blocker-decision.md"))
        for token in ("`SUBJECT` is `intent`", "skip step 3 (no auto-decide), always ask the user in step 4"):
            with self.subTest(file="blocker-decision", token=token):
                self.assertIn(token, decision)
        blocker = flat(read("agents", "fw-0-blocker.md"))
        for token in ("`intent`", "`auto-decide: not met (c)`", "`intent change` finding"):
            with self.subTest(file="fw-0-blocker", token=token):
                self.assertIn(token, blocker)
        row = [l for l in read("skills", "feature-workflow", "coordinator.md").splitlines() if "`fw-0-blocker`" in l][0]
        self.assertIn("`intent change` finding", row)

    def test_reviewer_findings_carry_checkable_evidence(self):
        """Verify fw-6-review asks for file:line and a failing scenario per finding, writes `missing evidence` when it has none, and B6 keeps one `## Findings` table with that evidence (#153)."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        steps = flat(reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in (
            "There is no finding check after review",
            "file:line, and the input or scenario that breaks it (`input → output`, or call path `a() file:line → b() file:line`)",
            "the `Evidence` cell says `missing evidence`",
            "look for a guard, validation or test that already covers it; if found, do not report",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        b6 = read("skills", "feature-workflow", "b6-review.md")
        out = b6.split("**Out:**", 1)[1]
        self.assertIn("| <reviewer's #> | <Blocker, Major or Minor> | <file:line> | <problem> | <input → output, call path, or missing evidence> | <clear fix or intent change> | done <commit> |", out)
        self.assertNotIn("## Verdict", out)

    def test_final_report_writes_cleanup_issue_only_for_outdated_lines(self):
        """Verify the final report drafts cleanup-issue.md from `[outdated]` lines of the three sources and never creates the issue."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Final report\n", 1)[1])
        for token in (
            f"`Follow-up work` in `{TICKET['implementation']}` or `{TICKET['review']}`",
            "has a line starting with `[outdated]`",
            "write `DIR/cleanup-issue.md`",
            "`## Task / Chore` frame",
            "issue-writing/templates.md",
            "first line `# <Title>` (verb + object)",
            "file, pattern and replacement standard",
            "report its path and title",
            "With no such line, write no file and omit this",
            "Do not create the issue yourself",
        ):
            with self.subTest(token=token):
                self.assertIn(token, report)
        implementer = flat(read("agents", "fw-4-implement.md").split("<output>", 1)[1])
        self.assertIn("`[outdated] <file:line>", implementer)
        self.assertIn("## Task / Chore", read("skills", "issue-writing", "templates.md"))
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_final_report_lists_rejected_findings(self):
        """Verify the final report lists every rejected finding with its evidence so the user can review it."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Final report\n", 1)[1])
        self.assertIn(f"\"Rejected findings\": the lines of `## Rejected findings` of `{TICKET['review']}`, with the rejecting evidence", report)
        self.assertIn("Remaining Blocker or Major findings (rejected ones do not count)", report)

    def test_feature_workflow_b4_keeps_reviewer_numbers(self):
        """Verify B5 passes findings with the reviewer's numbers and the Minor table keeps those numbers instead of renumbering from 1."""
        body = workflow_text().split("---", 2)[2]
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        fix_step = b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("with the reviewer's `#`", fix_step)
        self.assertIn("do not renumber", fix_step)
        out = b4.split("**Out:**", 1)[1]
        self.assertIn("column `#` keeps the reviewer's `#` (also the number in `STEP`)", out)
        self.assertIn("| <reviewer's #> | <Blocker, Major or Minor> | <file:line> | <problem> |", out)
        self.assertNotIn("| 1 | <file:line>", out)

    def test_feature_workflow_checks_history_before_changing_test_expectations(self):
        """Verify one rule section makes the main session look up git history before proposing to change an existing test's expectations, and B4 and B5 point to it."""
        body = workflow_text().split("---", 2)[2]
        heading = "## Changing an existing test expectation"
        moved = read("skills", "feature-workflow", "test-expectation-change.md")
        self.assertEqual(moved.count(f"\n{heading}\n"), 1)
        rule = flat(section(moved, heading))
        for token in (
            "assertion or expected value of an existing test, or the production behavior that test checks",
            "`git log -S '<main code or literal>'`",
            "`git log -L <range>:<file>`",
            "on the tested code and the test",
            "commits found (hash + subject)",
            "whether the current behavior was deliberate",
            '"no related commit found"',
            "it was deliberate: default to keeping it, unless the story says otherwise",
            "A `failed existing test needs a new expectation` line from the code agent: do not ask the user yet, follow `## Blocker decisions` of `blocker-decision.md` with the history of step 1",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        self.assertNotIn("Before asking:", rule)
        self.assertNotIn("A question proposing to change an existing test expectation: follow", flat(body))
        b3 = section(body, f"## {STEPS['code']}. Code")
        b3_report = flat(b3.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn(
            "But for a `failed existing test needs a new expectation: <test>` or `failed cannot enter the test harness: <file or area>` line, "
            "follow `## Blocker decisions` of `blocker-decision.md` before asking the user.",
            b3_report,
        )
        pointer = "A `failed existing test needs a new expectation: <test>` line: follow `## Blocker decisions` of `blocker-decision.md`"
        b4 = section(body, f"## {STEPS['review']}. Review and fix")
        b4_fix = flat(b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn(pointer + ", at every severity, Minor included.", b4_fix)
        self.assertLess(b4_fix.index("A `failed` Minor is only recorded, not a stop"), b4_fix.index(pointer))

    def test_feature_workflow_records_agreed_test_expectation_change(self):
        """Verify an agreed change to an existing test's expectations is recorded in the requirements file and lets a new implementer change only that test."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        rule = flat(section(read("skills", "feature-workflow", "test-expectation-change.md"), "## Changing an existing test expectation"))
        for token in (
            "The user agrees to change the expectation: write `Expectation change agreed: <test>` into `Decisions` of `01-requirements.md`",
            "then hand back as in step 3 of `## Blocker decisions` of `blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        blocker = flat(section(read("skills", "feature-workflow", "blocker-decision.md"), "## Blocker decisions"))
        for token in (
            f"hand back to a new `{AGENTS['implement']}`",
            f"at {STEPS['code']} `STEP` holds only that row; once it is `done`, hand the batch's remaining `todo` rows as in step 5 of {STEPS['code']} with the original `DESIGN`",
            f"at {STEPS['review']} (review blocker or red command) hand that item back",
        ):
            with self.subTest(token=token):
                self.assertIn(token, blocker)
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        code = flat(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0])
        self.assertIn(
            "do not change it, unless `Decisions` of `REQUIREMENTS` has an `Expectation change agreed` line covering "
            "that test (change only that test's expectation) or an `Auto-decided by brainstorm` line covering it "
            "(do exactly that line's option in `DESIGN`, changing the expectation only when that option does)",
            code,
        )

    def test_feature_workflow_asks_on_failed_test_expectation_in_fix_loop_and_resume(self):
        """Verify a failed line asking to change an existing test's expectations makes the main session ask the user in the B6 fix loop and on resume, not just rerun."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        fix_loop = flat(section(body, "## Fix loop"))
        self.assertIn(
            "Item `failed cannot enter the test harness` or `failed existing test needs a new expectation`: before the next round, "
            "handle it per `## Blocker decisions` of `blocker-decision.md`; handing the item back stays in that round. If the user picks "
            "no option, stop and tell the user",
            fix_loop,
        )
        blocker = flat(section(read("skills", "feature-workflow", "blocker-decision.md"), "## Blocker decisions"))
        self.assertIn(f"in `Fix loop` (the verify after {STEPS['review']} fixes) hand that item back, still that fix round", blocker)
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Resume")
        resume_b3 = flat(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0])
        self.assertIn(
            "`failed cannot enter the test harness` or `failed existing test needs a new expectation` row: follow "
            "step 5 of `## Blocker decisions` of `blocker-decision.md`",
            resume_b3,
        )
        resume_b4 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn(
            "A finding marked `failed existing test needs a new expectation`, at any severity, Minor included: follow "
            "step 5 of `## Blocker decisions` of `blocker-decision.md`",
            resume_b4,
        )

    def test_resume_b3_points_only_to_existing_b3_steps(self):
        """Verify the resume rule for B3 names only steps that exist in B3, and spawns no reviewer."""
        skill = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        b3 = skill.split(f"\n## {STEPS['plan']}.", 1)[1].split("\n## ", 1)[0]
        last = max(int(n) for n in re.findall(r"(?m)^(\d+)\. ", b3))
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Resume")
        resume_b3 = flat(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0])
        self.assertIn(f"steps 1-{last - 1} of {STEPS['plan']}, then step {last}", resume_b3)
        self.assertNotIn("Spawn reviewer", resume_b3)
        for n in re.findall(rf"steps? (?:\d+-)?(\d+) of {STEPS['plan']}", resume_b3):
            self.assertLessEqual(int(n), last)

    def test_feature_workflow_decides_blockers_with_brainstorm(self):
        """Verify one rule section runs solution-brainstorm on a design blocker, decides alone only on a clear and safe winner, and otherwise asks with a shortlist."""
        body = workflow_text().split("---", 2)[2]
        heading = "## Blocker decisions"
        moved = read("skills", "feature-workflow", "blocker-decision.md")
        self.assertEqual(moved.count(f"\n{heading}\n"), 1)
        rule = flat(section(moved, heading))
        for token in (
            "`failed existing test needs a new expectation` and `failed cannot enter the test harness`",
            "Run before any question to the user about that blocker",
            "Other `failed` lines follow that step's rules",
            "per step 1 of `## Changing an existing test expectation` of `test-expectation-change.md`",
            "The history trace is done by `fw-0-blocker` in step 2",
            "`REQUIREMENTS` (absolute path to `01-requirements.md`)",
            "`OUT` is `DIR/blocker-<step>-<#>.md`",
            "with `CALLER: feature-workflow`",
            "leaves `02-solution.md` alone",
            "the top option by Total in the `Top 2:` line of `Recommendation` of that file",
            "beats the second option by at least **Auto-decide margin** Total points",
            "`## Counts` of `<Base directory of this skill>/../solution-brainstorm/templates.md`",
            "the case the guard blocks is still caught, not just deleting or loosening the guard",
            "changes no AC, `Out of scope` or invariant",
            "`Auto-decided by brainstorm: <blocker> → <option> (<Total>, margin <n>); history: <hash> <subject>`",
            "into `Decisions` of `01-requirements.md`",
            "do not ask the user",
            "with `DESIGN` = the blocker file and the heading of that option",
            "shortlist of the `⭐ top` options of the blocker file (their number is **Detailed** in `## Counts`; Total and one line each), the recommendation, the history of step 1",
            "`<n>` is the Total gap between the top and second option",
            "Ask no question that only accepts or rejects one change",
            f"an in-place fix: follow step 6 of {STEPS['code']}",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        self.assertNotRegex(rule, r"margin\*{0,2} ?(≥|>=)? ?\d")
        expectation = read("skills", "feature-workflow", "test-expectation-change.md")
        for name, text in (("## Changing an existing test expectation", expectation), ("## Fix loop", body), (f"## {STEPS['code']}. Code", body), (f"## {STEPS['review']}. Review and fix", body)):
            with self.subTest(section=name):
                self.assertIn("`## Blocker decisions` of `blocker-decision.md`", flat(section(text, name)))

    def test_feature_workflow_resume_and_diff_check_handle_auto_decisions(self):
        """Verify resume reuses an existing blocker file without rerunning brainstorm, re-hands an auto-decided failed item, and the reviewer does not count a narrowed guard as loosening."""
        body = workflow_text().split("---", 2)[2]
        rule = section(read("skills", "feature-workflow", "blocker-decision.md"), "## Blocker decisions")
        resume_rule = flat(rule.split("\n5. ", 1)[1])
        for token in (
            "Resuming: with no blocker file, start at step 1",
            "A blocker file exists but `Decisions` has no decision for that blocker: do not rerun brainstorm, "
            "check the step 3 condition on that file and do step 3 or 4",
            "With an `Auto-decided by brainstorm` line for that blocker and the row, finding or item still `failed`, hand "
            f"it to a new `{AGENTS['implement']}` as in step 3, do not ask again",
        ):
            with self.subTest(token=token):
                self.assertIn(token, resume_rule)
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Resume")
        pointer = "step 5 of `## Blocker decisions` of `blocker-decision.md`"
        for n in ("4", "6"):
            with self.subTest(step=n):
                step = flat(resume.split(f"\n{n}. ", 1)[1].split(f"\n{int(n) + 1}. ", 1)[0])
                self.assertIn(pointer, step)
        self.assertNotIn(f"ask as in step 6 of {STEPS['code']}", flat(resume))

        reviewer_test = flat(read("agents", f"{AGENTS['review']}.md").split("- Test:", 1)[1].split("\n   - ", 1)[0])
        self.assertIn(
            "A change per an `Auto-decided by brainstorm` line of `REQUIREMENTS` that only narrows where a ban applies "
            "is not loosening if the guarded case is still caught",
            reviewer_test,
        )
        b3_check = flat(section(body, f"## {STEPS['code']}. Code").split("\n7. ", 1)[1])
        b4_fix = flat(section(body, f"## {STEPS['review']}. Review and fix").split("\n4. ", 1)[1].split("**Out:**", 1)[0])
        fix_loop = flat(section(body, "## Fix loop"))
        for name, text in ((STEPS['code'], b3_check), (STEPS['review'], b4_fix), ("Fix loop", fix_loop)):
            with self.subTest(section=name):
                self.assertNotIn("the auto-decided change rule", text)

    def test_final_report_lists_auto_decisions_for_pr_body(self):
        """Verify the final report copies every auto-decided blocker line with its history into one block for the PR body."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Final report\n", 1)[1])
        self.assertIn(
            "A separate block copying verbatim every `Auto-decided by brainstorm` line in `Decisions` of "
            "`01-requirements.md`, with history, for the user to paste into the PR body",
            report,
        )

    def test_implementer_reports_history_instead_of_changing_test_expectations(self):
        """Verify fw-4-implement does not change an existing test's expectations to go green, and puts the git history it found into the failed line."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        code = flat(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0])
        for token in (
            "An existing test (present at `STORY_BASE`) red because of the item, whose fix changes its expectation (assertion, expected value), or changes behaviour the test checks that conflicts with the item: do not change it",
            "`git log -S '<main code or literal>'` and/or `git log -L <range>:<file>` on the tested code and the test",
            "do not commit the item, restore and stop or continue as in substep 5",
            "`<#> failed existing test needs a new expectation: <test>; history: <hash> <subject>, <hash> <subject>`",
            "at most 3 commits, separated by `, `",
            "`<#> failed existing test needs a new expectation: <test>; history: no related commit found`",
            "for the main session to handle per `## Blocker decisions` of `feature-workflow/blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertEqual(code.count("`Auto-decided by brainstorm`"), 2)
        self.assertNotIn("for the main session to ask the user", code)
        self.assertIn("At most 45 lines", implementer.split("<output>", 1)[1])

    def test_feature_workflow_resume_matches_batches_and_single_evidence(self):
        """Verify resume records commits before handing leftover rows or findings to a new implementer, and resumes the final evidence loop."""
        skill = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8")
        body = skill.split("---", 2)[2]
        for gone in ("One agent per row", "one agent per row", "final Minor pass", "Final Minor pass", "wait for the last round"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, body)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = resume.split(f"At {STEPS['code']}:", 1)[1].split(f"At {STEPS['verify']}:", 1)[0]
        for token in ("`Batches`", "write `done <commit>` into the matching\n   row first", f"the remaining `todo` rows go to a new\n   `{AGENTS['implement']}` per step 5 of {STEPS['code']}", "keep the recorded batches"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b3)
        self.assertLess(resume_b3.index("row first"), resume_b3.index("the remaining `todo` rows"))
        resume_b4 = resume.split(f"At {STEPS['review']}:", 1)[1].split("\n7. ", 1)[0]
        for token in ("write `done <commit>` into the matching finding first", "A Blocker or Major `failed`: ask the user to redo or stop", "a `failed` Minor goes to \"Skipped Minors\"", "do not ask", "Remaining findings with nothing recorded", f"as in step 3 of {STEPS['review']}", f"to a new `{AGENTS['implement']}`"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b4)
        self.assertLess(resume_b4.index("matching finding first"), resume_b4.index("Remaining findings"))
        after_b4 = " ".join(resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0].split())
        for token in (f"Out files `01` to `04` all `done` and no `{TICKET['verify']}` yet: run {STEPS['verify']}",):
            with self.subTest(token=token):
                self.assertIn(token, after_b4)
        final = " ".join(resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0].split())
        for token in (f"With `{TICKET['verify']}` but no `Status: done`", "read it and `git log --oneline BASE..HEAD`", f"rerun {STEPS['verify']} with a new `{AGENTS['verify']}`", "do not count toward the `Fix loop` limit"):
            with self.subTest(token=token):
                self.assertIn(token, final)
        evidence_step = " ".join(resume.split("\n7. ", 1)[1].split("\n8. ", 1)[0].split())
        self.assertIn(f"At {STEPS['evidence']}: read `{TICKET['verify']}`, `{TICKET['review']}` and `{TICKET['evidence']}`", evidence_step)

    def test_feature_workflow_resume_sends_unfixed_findings_without_a_checker(self):
        """Verify resuming B6 records unrecorded fix commits first, never spawns a finding checker, and never re-sends a finding the implementer rejected (#153)."""
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b6 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        for token in (
            "spawn no agent to check findings",
            f"A `not fixed: rejected` finding never goes to `{AGENTS['implement']}`",
            "not yet in `## Rejected findings` (interrupted between the two writes in step 3 of B6): copy it over",
            "An `intent change` finding with no status: follow step 5 of `## Blocker decisions`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, resume_b6)
        for gone in ("verdict", "`refuted` in"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, resume_b6)
        self.assertLess(resume_b6.index("A fix commit not recorded in it"), resume_b6.index("spawn no agent to check findings"))

    def test_feature_workflow_out_of_diff_minor_skips_rejected_findings(self):
        """Verify B6 marks out-of-diff Minor findings `not fixed: outside the diff` before the fixer runs, so only findings sent to the fixer can be rejected, and resume keeps rejected findings out."""
        body = workflow_text().split("---", 2)[2]
        fix_step = flat(body.split(f"\n## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn("A Minor whose file is not in that list gets `not fixed: outside the diff`", fix_step)
        self.assertLess(fix_step.index("not fixed: outside the diff"), fix_step.index("write `not fixed: rejected`"))
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        resume_b4 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn("Remaining findings with nothing recorded and not rejected", resume_b4)

    def test_feature_workflow_resume_covers_each_fix_loop_state(self):
        """Verify resuming B6 or B7 handles an interrupted fixer, a finished fix not yet rerun, a red B6 run with no fix yet, a recorded B7 run without a report, and an old-format B7 file."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Resume\n", 1)[1].split("\n## ", 1)[0]
        verify_step = resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        bullets = [" ".join(b.split()) for b in verify_step.split("\n   - ")[1:]]
        self.assertEqual(len(bullets), 2)
        for token in ("Its latest run has the current `HEAD`", "write `Status: done` and go to step 6", f"its red commands join the {STEPS['review']} fix round"):
            with self.subTest(token=token):
                self.assertIn(token, bullets[0])
        self.assertIn(f"Otherwise rerun {STEPS['verify']} with a new `{AGENTS['verify']}`", bullets[1])
        review_step = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        for token in (f"those items go to a new `{AGENTS['implement']}`, still that round, then verify again", "A finished round not yet rerun: verify again"):
            with self.subTest(token=token):
                self.assertIn(token, review_step)
        final = resume.split("\n7. ", 1)[1].split("\n8. ", 1)[0]
        final_bullets = [" ".join(b.split()) for b in final.split("\n   - ")[1:]]
        self.assertEqual(len(final_bullets), 1)
        green = next(b for b in final_bullets if b.startswith(f"The latest {STEPS['evidence']} run has a {STEPS['evidence']} status"))
        self.assertIn("its `HEAD` equals the current `HEAD`", green)
        self.assertIn("go to `Final report`, do not rerun", green)
        self.assertIn("`no evidence requested` and the user now asks for video or screenshots", green)
        self.assertIn("rerun B7 from step 2", green)
        self.assertNotIn(AGENTS['evidence'], green)
        self.assertIn(f"No case above: run {STEPS['evidence']}; step 1 of {STEPS['evidence']} verifies again when needed", " ".join(final.split()))
        self.assertIn(f"An old run whose `{TICKET['evidence']}` has the old frame (AC status table, no {STEPS['evidence']} status) reruns {STEPS['evidence']} under the new rules", " ".join(final.split()))

    def test_readme_describes_batched_implementers_and_one_verify_and_evidence_run(self):
        """Verify README's step list keeps B4 batches, one fixer per B5 round, one B6 verify run, and a UI-only B7 that grades no AC."""
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotIn(f"fixed together by one `{AGENTS['implement']}` after the last round", readme)
        feature = flat(readme.split("\n## Feature Workflow\n", 1)[1].split("\n## ", 1)[0])
        for token in ("1 batch for a small or medium story; for a large one, 1 batch per 18 rows, rounded up, at most 3", "batches run one after another", f"one fresh `{AGENTS['implement']}` fixes the findings", f"a fresh `{AGENTS['verify']}` runs every build and test command once", f"only on a green latest verify ({STEPS['verify']}, or the verify after the {STEPS['review']} fixes) at the current `HEAD`, only when you asked for a video or screenshots and the story has UI", "`no UI`", "`no evidence requested` and no emulator is booted early", "whether you asked for a video or screenshots (default: none)", "It grades no acceptance criterion", f"B3-{STEPS['evidence']} then run on their own"):
            with self.subTest(token=token):
                self.assertIn(token, feature)
        for gone in ("about 9 rows per batch", "too heavy on context"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, feature)
        for gone in ("checks each AC", "sign-off", "grade the machine", "who grades it", "waiting for checks on N ACs", "a failed AC", "one per step", "reruns every build and test command", "Footprint"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, readme)

    def test_readme_describes_b6_without_finding_check(self):
        """Verify README's B6 step says findings carry evidence and a fix label, no finding check runs, the implementer may reject a finding, the reviewer rates loosened tests and out-of-scope files, unreviewed fix commits are listed, and the Subagents table has no fw-5-review-check."""
        readme = read("README.md")
        feature = flat(readme.split("\n## Feature Workflow\n", 1)[1].split("\n## ", 1)[0])
        b6 = feature.split(f"**{STEPS['review']} ", 1)[1].split(f"**{STEPS['evidence']} ", 1)[0]
        for token in (
            "each finding carries checkable evidence (file:line and the input or scenario that fails, or `missing evidence`)",
            "`clear fix`",
            "`intent change`",
            "There is no separate finding check",
            "may reject a wrong one with `not fixed` and file:line evidence",
            "Rejected findings and findings without evidence are listed in the final report",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b6)
        for gone in ("tries to disprove each finding", "confirm, unclear, or reject"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, readme)
        for token in ("a deleted, skipped or loosened test is a Blocker and a file outside the requirements is a Major", "`not reviewed: <Fix base>..HEAD`"):
            with self.subTest(token=token):
                self.assertIn(token, b6)
        table = readme.split("\n## Subagents\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("fw-5-review-check", table)

    def test_readme_names_implementer_fixes_in_subagent_table(self):
        """Verify README's fw-4-implement row says it serves B4, B5, and B6 and runs each item's own test."""
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        table = readme.split("\n## Subagents\n", 1)[1].split("\n## ", 1)[0]
        row = next(l for l in table.splitlines() if l.startswith(f"| [`{AGENTS['implement']}`]"))
        for token in (f"| {STEPS['code']}, {STEPS['verify']}, {STEPS['review']} |", "failed checks", "commits each without running tests"):
            with self.subTest(token=token):
                self.assertIn(token, row)

    def test_comment_policy_is_single_source(self):
        """Verify every code-writing step reads the shared comment policy instead of copying it."""

        policy = read("skills", "solution-brainstorm", "comment-policy.md")
        for heading in ("## Default", "## Kept (WHY only)", "## Do not write", "## Scope", "## Review severity"):
            self.assertIn(heading, policy)

        self.assertIn("comment-policy.md", read("skills", "solution-brainstorm", "SKILL.md"))
        self.assertIn("comment-policy.md", read("skills", "solution-brainstorm", "templates.md"))
        self.assertIn("COMMENT_POLICY", workflow_text())
        reviewer = read("agents", f"{AGENTS['review']}.md")
        self.assertIn("COMMENT_POLICY", reviewer)
        self.assertNotIn("label/banner", reviewer)
        self.assertIn("comment-policy.md", vi.SHARED_REFERENCE_FILES)
        self.assertIn("comment-policy.md", read("README.md"))

    def test_android_standards_cover_performance_and_structure(self):
        """Verify the Android rules cover the agreed performance topics in performance.md and the readable structure in SKILL.md."""
        skill = read("skills", "android-standards", "SKILL.md")
        self.assertIn("| `performance.md` |", skill)
        self.assertIn("solution-brainstorm/performance-policy.md", skill)
        structure = flat(section(skill, "## Structure that shows the product"))
        for token in ("by feature first", "`Util`", "one job", "Add no new layer"):
            with self.subTest(token=token):
                self.assertIn(token, structure)
        rules = read("skills", "android-standards", "performance.md")
        self.assertEqual(re.findall(r"(?m)^## (.+)$", rules),
                         ["Startup", "Recomposition", "Long lists", "Main thread", "Measure"])

    def test_kmp_standards_cover_shared_code_performance_and_structure(self):
        """Verify the KMP rules cover shared Kotlin performance in performance.md and the readable structure in SKILL.md."""
        skill = read("skills", "kmp-standards", "SKILL.md")
        self.assertIn("| `performance.md` |", skill)
        self.assertIn("solution-brainstorm/performance-policy.md", skill)
        structure = flat(section(skill, "## 7. Structure that shows the product"))
        for token in ("by feature first", "`Util`", "one job", "Add no new layer"):
            with self.subTest(token=token):
                self.assertIn(token, structure)
        rules = read("skills", "kmp-standards", "performance.md")
        self.assertEqual(re.findall(r"(?m)^## (.+)$", rules),
                         ["Allocation", "Collections", "Coroutines and Flow", "Measure"])

    def test_coding_and_review_follow_the_performance_policy(self):
        """Verify the implementer measures per the policy as its only command exception, the reviewer checks speed and structure, and direct implementation follows the same file."""
        path = "`<Base directory of this skill>/../solution-brainstorm/performance-policy.md`"
        self.assertIn(f"`PERFORMANCE_POLICY`: {path}", flat(read("skills", "feature-workflow", "b4-code.md")))
        self.assertIn(path, flat(read("skills", "feature-workflow", "b6-review.md")))
        implementer = read("agents", f"{AGENTS['implement']}.md")
        self.assertIn("- `PERFORMANCE_POLICY`:", implementer)
        steps = flat(implementer.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in (
            "follow `PERFORMANCE_POLICY`",
            "the only command allowed here",
            "`Measure command` of `REQUIREMENTS`",
            "`measured:` or `not measured:` line in the commit body",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        reviewer = read("agents", f"{AGENTS['review']}.md")
        review = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        speed = flat(review.split("- Performance:", 1)[1].split("\n   - ", 1)[0])
        for token in ("per `PERFORMANCE_POLICY`", "how much data or how often it runs", "`Review severity`"):
            with self.subTest(token=token):
                self.assertIn(token, speed)
        structure = flat(review.split("- Structure:", 1)[1].split("\n   - ", 1)[0])
        for token in ("business purpose", "one job", "one way"):
            with self.subTest(token=token):
                self.assertIn(token, structure)
        self.assertIn("slow work on a hot path", flat(reviewer.split("<severity>", 1)[1].split("</severity>", 1)[0]))
        direct = read("skills", "solution-brainstorm", "direct-implement.md")
        self.assertIn("`performance-policy.md`", direct)

    def test_performance_policy_is_single_source(self):
        """Verify one registered file holds the speed order, hot path, trade-off, measuring, and severity rules."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("performance-policy.md"),
                         "skills/solution-brainstorm/performance-policy.md")
        policy = read("skills", "solution-brainstorm", "performance-policy.md")
        self.assertEqual(re.findall(r"(?m)^## (.+)$", policy),
                         ["Priority", "Hot path", "Default", "Trade-off", "Measure", "Review severity"])
        rules = flat(policy)
        for token in (
            "Correct result, then speed, then readability.",
            "choose speed",
            "behind a well-named function or class",
            "`measured: <metric> <before> -> <after>`",
            "`not measured: <reason>`",
            "Not faster: drop the optimization",
            "Never say code is faster without a measurement",
            "| Major | Slow work on a hot path",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rules)
        self.assertIn("performance-policy.md", read("README.md"))

    def test_comment_policy_narrows_kept_list_and_rechecks_old_comments(self):
        """Verify the policy orders WHY replacements, narrows what is kept, rechecks old comments, and names the script."""

        policy = read("skills", "solution-brainstorm", "comment-policy.md")
        sections = {
            heading: policy.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]
            for heading in (
                "## Replace a WHY comment",
                "## Kept (WHY only)",
                "## Scope",
                "## Review severity",
                "## Machine check",
            )
        }

        replace = sections["## Replace a WHY comment"]
        steps = re.findall(r"(?m)^(\d+)\. (.*)$", replace)
        self.assertEqual([number for number, _ in steps], ["1", "2", "3"])
        for (_, text), token in zip(steps, ("name", "test that fails", "commit message")):
            with self.subTest(token=token):
                self.assertIn(token, text)

        kept = sections["## Kept (WHY only)"]
        items = re.findall(r"(?m)^- ", kept)
        self.assertEqual(len(items), 6)
        for token in (
            "Hidden API or device limits",
            "issue link",
            "removal condition",
            "License header",
            "Public API docs",
            "`TODO` with an issue",
            "`// pseudo`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, kept)
        for token in ("required call order", "thread requirement", "spec, RFC"):
            with self.subTest(token=token):
                self.assertNotIn(token, kept)

        scope = flat(sections["## Scope"])
        self.assertIn("existing comments in every function or block the diff changes", scope)
        self.assertIn("no longer true", scope)

        severity = sections["## Review severity"]
        self.assertRegex(severity, r"(?m)^\| Major \| .*stale.*changed code")

        machine = flat(sections["## Machine check"])
        self.assertIn("`comment-check.sh`", machine)
        self.assertIn("`BASE..HEAD`", machine)

    def test_comment_check_script_is_registered_and_linted(self):
        """Verify the comment-check script is a registered shared file and CI lints all three of its scripts."""

        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("comment-check.sh"), "skills/solution-brainstorm/comment-check.sh")
        ci = read(".github", "workflows", "ci.yml")
        lint = ci.split("- name: Lint shell scripts", 1)[1].split("- name:", 1)[0]
        self.assertIn("shellcheck -s sh skills/solution-brainstorm/comment-*.sh", lint)
        for name in ("comment-check.sh", "comment-added-lines.sh", "comment-classify.sh"):
            self.assertTrue((ROOT_DIR / "skills" / "solution-brainstorm" / name).is_file(), name)

    def test_distill_expertise_tables_are_single_source(self):
        """Verify counts, domains, and filters live in their sidecar files and the skill only points to them."""
        base = ROOT_DIR / "skills" / "distill-expertise"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        templates = (base / "templates.md").read_text(encoding="utf-8")
        domains = (base / "evidence-domains.md").read_text(encoding="utf-8")
        filters = (base / "knowledge-filters.md").read_text(encoding="utf-8")

        frontmatter = vi.parse_frontmatter(skill)
        self.assertEqual(frontmatter["name"], "distill-expertise")
        self.assertEqual(frontmatter["disable-model-invocation"], "true")

        counts = templates.split("## Counts", 1)[1].split("## Report", 1)[0]
        for key in (
            "Candidates", "Kept", "Min schools", "Votes", "Few voices", "Shortfall", "Chat summary", "File name",
            "Principle lines", "Main file", "Source material", "Excerpt", "Metaphor", "This week",
        ):
            self.assertRegex(counts, rf"(?m)^- {key}: ", key)
        for key in ("Lesson lines", "Appendix", "Examples", "Self-check questions"):
            self.assertNotRegex(counts, rf"(?m)^- {key}: ", key)
        file_name = flat(re.search(r"(?m)^- File name: (.*(?:\n  .*)*)", counts).group(1))
        self.assertIn("-sources", file_name)
        self.assertNotIn("-answers", file_name)
        kept = int(re.search(r"(?m)^- Kept: (\d+)$", counts).group(1))
        high = int(re.search(r"(?m)^- Candidates: \d+-(\d+)$", counts).group(1))
        self.assertLess(kept, high)
        self.assertNotRegex(counts, r"\d+ of 6", "vote thresholds must scale with N, not a fixed 6")
        self.assertIn("## Self-check", templates)
        report = re.split(r"(?m)^## Self-check$", templates.split("## Report", 1)[1], maxsplit=1)[0]
        for heading in ("### Main file", "### Source material rules", "### Sources file"):
            self.assertIn(heading, report)
        self.assertNotIn("### Answers file", report)
        self.assertIn("## Reading path", report)
        main_template = report.split("### Main file", 1)[1].split("### Source material rules", 1)[0]
        principle = re.split(r"(?m)^## Principle <n>\..*$", main_template, maxsplit=1)[1]
        principle = re.split(r"(?m)^## ", principle, maxsplit=1)[0]
        self.assertEqual(
            re.findall(r"(?m)^### (.+)$", principle),
            ["Statement", "Source material", "Mechanism", "Thresholds and steps", "When not to use", "Pitfalls", "Apply"],
        )
        for part in ("### Examples", "### Self-check", "## Teach-back", "## Appendix", "Confused with"):
            self.assertNotIn(part, report)
        for old_table in ("## 2. Myths", "## 4. Common mistakes"):
            self.assertNotIn(old_table, report, "myths and mistakes belong in each principle's Pitfalls")

        header = next(line for line in domains.splitlines() if line.startswith("| Domain type"))
        for column in ("Signals", "Student evidence", "Proxy when none", "Freshness limit", "Apply form", "Source material form"):
            self.assertIn(column, header)
        columns = [cell.strip() for cell in header.strip("|").split("|")]
        form_index = columns.index("Source material form")
        rows = [line for line in domains.splitlines() if line.startswith("| ") and line != header]
        self.assertEqual(len(rows), 10)
        for row in rows:
            cells = [cell.strip() for cell in row.strip("|").split("|")]
            self.assertEqual(len(cells), len(columns), row)
            self.assertTrue(cells[form_index], row)
        self.assertIn("| Fallback |", domains)

        for heading in ("## Evidence labels", "## Red flags", "## Mentor rules", "## Principle filters", "## Principle labels"):
            self.assertIn(heading, filters)
        self.assertIn("- **Inference**:", filters)

        body = skill.split("---", 2)[2]
        for name in ("templates.md", "evidence-domains.md", "knowledge-filters.md"):
            self.assertIn(name, body)
        self.assertNotRegex(body, r"\b\d+ (candidates|teachers|of \d+)\b")
        for name in ("evidence-domains.md", "knowledge-filters.md"):
            self.assertIn(name, vi.SHARED_REFERENCE_FILES)

        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        low = int(re.search(r"(?m)^- Candidates: (\d+)-\d+$", counts).group(1))
        min_schools = int(re.search(r"(?m)^- Min schools: (\d+)$", counts).group(1))
        self.assertIn(f"searches the web for {low}-{high} candidates", readme)
        self.assertIn(f"keeps {kept} teachers from at least {min_schools} schools", readme)

    def test_every_skill_frontmatter_contract(self):
        """Verify every skill's frontmatter name, description, length, and user-only flag."""
        for path in sorted((ROOT_DIR / "skills").glob("*/SKILL.md")):
            name = path.parent.name
            with self.subTest(skill=name):
                text = path.read_text(encoding="utf-8")
                frontmatter = vi.parse_frontmatter(text)
                self.assertEqual(frontmatter["name"], name)
                self.assertLessEqual(len(frontmatter["description"]), 1024)
                self.assertLess(len(text.splitlines()), 500)
                if name in self.USER_ONLY_SKILLS:
                    self.assertEqual(frontmatter.get("disable-model-invocation"), "true")
                else:
                    self.assertNotIn("disable-model-invocation", frontmatter)

    def test_report_bug_drafts_from_the_bug_template(self):
        """Verify report-bug asks instead of guessing, stays in plugin scope, and drafts from the shared Bug template."""
        skill = read("skills", "report-bug", "SKILL.md")
        frontmatter = vi.parse_frontmatter(skill)
        self.assertEqual(frontmatter.get("disable-model-invocation"), "true")
        self.assertIn("argument-hint", frontmatter)
        self.assertIn("Use when", frontmatter["description"])
        self.assertIn("Do not use", frontmatter["description"])
        workflow = flat(section(skill, "## Workflow"))
        for token in (
            "If `$ARGUMENTS` is empty and the conversation shows no failure, ask",
            "in one message, at most 5 questions",
            "Write `TBD`",
            "Two different failures make two drafts",
            "out of scope: say why, and stop",
            "Do not read the logs of other sessions",
            "Take the version of the component that failed",
            "Cite it as `file:line` from the plugin root",
            "${CLAUDE_SKILL_DIR}/../issue-writing/templates.md",
            "`### Title`, `### Bug reports`, and `## Missing information`",
            "Give the plugin version as a number",
            "`mktemp -d` once for each draft",
        ):
            with self.subTest(token=token):
                self.assertIn(token, workflow)
        self.assertNotIn("| Field | Need |", skill)
        self.assertIn("## Do not", skill)
        self.assertIn("## Report", skill)

    def test_report_bug_redaction_rules_live_in_one_linked_file(self):
        """Verify report-bug replaces all eight kinds of private data by rules kept only in redaction.md."""
        skill = read("skills", "report-bug", "SKILL.md")
        rules = read("skills", "report-bug", "redaction.md")
        draft = flat(section(skill, "## Workflow").split("### Step 4.", 1)[1])
        self.assertIn("${CLAUDE_SKILL_DIR}/redaction.md", draft)
        self.assertIn("second read", draft)
        replace = section(rules, "## Replace")
        for label in ("<path>", "<project>", "<ticket>", "<code>", "<email>", "<name>", "<internal-url>", "<secret>"):
            with self.subTest(label=label):
                self.assertIn(f"`{label}`", replace)
                self.assertNotIn(f"`{label}`", skill)
        self.assertIn("title, the body, a comment, and search keywords", flat(rules))
        self.assertIn("these rules win", flat(rules))
        self.assertIn("## Keep", rules)
        self.assertIn("## Read it a second time", rules)

    def test_report_bug_searches_duplicates_with_redacted_keywords(self):
        """Verify report-bug searches open and closed issues with redacted keywords and lets the user choose."""
        step = flat(section(read("skills", "report-bug", "SKILL.md"), "## Workflow").split("### Step 5.", 1)[1])
        for token in (
            "gh issue list --repo hungnb94/claude-workflow --state all --search",
            "Take the keywords from the redacted draft",
            "only lowercase letters, digits, and spaces",
            "Comment on that issue",
            "Create a new issue",
            "- Stop: send nothing for this draft, and go on with the next one.",
            "duplicates were not checked",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)

    def test_report_bug_sends_only_the_approved_text(self):
        """Verify report-bug shows the exact public text and waits before sending it from that file, then reads labels back."""
        skill = read("skills", "report-bug", "SKILL.md")
        approve = skill.index("### Step 6. Show the exact text and wait")
        for command in ("gh issue create", "gh issue comment"):
            with self.subTest(command=command):
                self.assertLess(approve, skill.index(command))
        steps = flat(section(skill, "## Workflow").split("### Step 6.", 1)[1])
        for token in (
            "show their text word for word",
            "public under the user's own GitHub account",
            "Send nothing until the user says yes to this text",
            "auto pilot does not count",
            "show it again, and wait again",
            "--body-file <dir>/body.md --label bug",
            "--body-file <dir>/comment.md",
            "Give the user the link",
            "gh issue view <number> --repo hungnb94/claude-workflow --json labels,url",
            "When the `bug` label is missing, say so",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)

    def test_report_bug_checks_before_sending_again(self):
        """Verify a failed send prints the approved text and the manual link, and never resends before checking."""
        failure = flat(section(read("skills", "report-bug", "SKILL.md"), "## When sending fails"))
        for token in (
            "`gh` is missing or not logged in, the network is down, or GitHub returns an error",
            "a timeout, or a connection lost halfway",
            '--state all --author "@me" --limit 10 --json number,title,createdAt,url',
            "--json comments",
            "do not send again, and say that the result is unknown",
            "When `gh` refuses `--label`",
            "The approved title and body, or the comment, word for word",
            "https://github.com/hungnb94/claude-workflow/issues/new",
        ):
            with self.subTest(token=token):
                self.assertIn(token, failure)
        self.assertLess(failure.index("Check before you send again"), failure.index("send the same approved file once more"))
        self.assertLess(failure.index("confirm that no issue was created"), failure.index("send again without `--label bug`"))

    def test_report_bug_labels_survive_github_rendering(self):
        """Verify report-bug keeps labels in code in body and comment, and shows the text unrendered."""
        replace = flat(section(read("skills", "report-bug", "redaction.md"), "## Replace"))
        for token in (
            "In the body and in a comment, put every label inside a code span or a code block",
            "The title is plain text, so write its labels without backticks",
        ):
            with self.subTest(token=token):
                self.assertIn(token, replace)
        workflow = flat(section(read("skills", "report-bug", "SKILL.md"), "## Workflow"))
        self.assertIn("inside a four-backtick block", workflow.split("### Step 6.", 1)[1].split("### Step 7.", 1)[0])

    def test_report_bug_runs_short_duplicate_searches(self):
        """Verify report-bug runs at least two short searches, because GitHub needs every word to match."""
        workflow = flat(section(read("skills", "report-bug", "SKILL.md"), "## Workflow"))
        step = workflow.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0]
        for token in (
            "GitHub returns only issues that match every word, so a long query misses duplicates",
            "Use 2 to 3 keywords in each search, and run at least 2 searches",
            "one for the component name, one for the symptom",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)

    def test_report_bug_still_sends_after_a_failed_search(self):
        """Verify only a missing or logged-out gh skips Step 7; another search error still leads to a send."""
        skill = read("skills", "report-bug", "SKILL.md")
        workflow = flat(section(skill, "## Workflow"))
        step = workflow.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0]
        for token in (
            "When a search fails, say that duplicates were not checked, and go on to Step 6",
            "Only when `gh` is missing or not logged in, follow",
            "After any other search error, still send with Step 7",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        self.assertIn("A search error in Step 5 alone does not lead here", flat(section(skill, "## When sending fails")))

    def test_readme_lists_report_bug_as_a_manual_skill(self):
        """Verify the README skill table links report-bug and marks it manual."""
        table = section(read("README.md"), "## Skills")
        self.assertIn("\n| [`/report-bug`](skills/report-bug/SKILL.md) | *Manual.* ", table)

    def test_agent_authoring_router_guardrails(self):
        """Verify agent-authoring routes to every reference file directly and stays model-invocable."""
        base = ROOT_DIR / "skills" / "agent-authoring"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = vi.parse_frontmatter(skill)
        self.assertEqual(frontmatter["name"], "agent-authoring")
        self.assertNotIn("disable-model-invocation", frontmatter)
        description = frontmatter["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertIn("Use when", description)
        self.assertIn("Do not use", description)
        self.assertLess(len(skill.splitlines()), 500)

        router = skill.split("## Read only what you need", 1)[1].split("\n## ", 1)[0]
        linked = set(re.findall(r"\| `([a-z-]+\.md)` \|", router))
        references = {p.name for p in base.glob("*.md") if p.name != "SKILL.md"}
        self.assertEqual(linked, references)
        for name in references:
            with self.subTest(reference=name):
                text = (base / name).read_text(encoding="utf-8")
                self.assertIn("Read by `agent-authoring`", text)
                if len(text.splitlines()) > 100:
                    self.assertIn("## Contents", text)

        platforms = (ROOT_DIR / "skills" / "solution-brainstorm" / "platforms.md").read_text(encoding="utf-8")
        section = platforms.split("## Claude Code agent artifacts", 1)[1].split("\n## ", 1)[0]
        for field in ("- **Detect**:", "- **Standards**:", "- **Outdated signals**:"):
            self.assertIn(field, section)
        self.assertIn("`agent-authoring`", section)

    def test_agent_authoring_done_needs_fresh_run(self):
        """Verify rule 4 asks for a fresh run, and a subagent's report never replaces reading its diff."""
        base = ROOT_DIR / "skills" / "agent-authoring"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        rule4 = skill.split("4. **", 1)[1].split("\n5. ", 1)[0]
        for token in ("after your last change", "exit code", "lint", "should pass"):
            with self.subTest(token=token):
                self.assertIn(token, rule4)

        rules = (base / "subagents.md").read_text(encoding="utf-8").split("## Rules", 1)[1].split("\n## ", 1)[0]
        self.assertIn("read its diff", rules)

        references = (base / "references.md").read_text(encoding="utf-8")
        self.assertIn("obra/superpowers/blob/main/skills/verification-before-completion", references)

    def test_agent_authoring_keeps_context_small_and_state_in_files(self):
        """Verify the context and state rules sit with the other agent rules and cite public sources only."""
        base = ROOT_DIR / "skills" / "agent-authoring"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        working = skill.split("## Working with an agent on a task", 1)[1].split("\n## ", 1)[0]
        context = working.split("- **Keep context small.**", 1)[1].split("\n- **", 1)[0]
        for token in ("subagent", "60%", "fresh session"):
            with self.subTest(token=token):
                self.assertIn(token, context)
        state = working.split("- **Keep state in files, not in the chat.**", 1)[1].split("\n- **", 1)[0]
        for token in ("`git log`", "write its status back", "new item", "committing"):
            with self.subTest(token=token):
                self.assertIn(token, state)

        references = (base / "references.md").read_text(encoding="utf-8")
        principles = references.split("## Principles", 1)[1].split("\n## ", 1)[0]
        self.assertEqual(len(re.findall(r"^\| [CPL]\d+ \|", principles, flags=re.MULTILINE)), 11)
        for url in ("humanlayer/advanced-context-engineering-for-coding-agents", "ghuntley.com/ralph", "skills/subagent-driven-development", "steveyegge/beads"):
            with self.subTest(url=url):
                self.assertIn(url, references)
        self.assertNotIn("docs/research", references + skill)

    def test_mikado_method_files_and_single_limit(self):
        """Verify mikado-method links each reference file and keeps its attempt limit in templates.md only."""
        base = ROOT_DIR / "skills" / "mikado-method"
        skill = (base / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual({p.name for p in base.glob("*.md")}, {"SKILL.md", "templates.md", "references.md"})
        for name in ("templates.md", "references.md"):
            with self.subTest(reference=name):
                self.assertIn(f"${{CLAUDE_SKILL_DIR}}/{name}", skill)
        description = vi.parse_frontmatter(skill)["description"]
        self.assertIn("Use when", description)
        self.assertIn("Do not use", description)

        templates = (base / "templates.md").read_text(encoding="utf-8")
        self.assertIn("- Attempts without a finished node: 9\n", templates)
        self.assertNotRegex(skill, r"\b(9|nine)\b")

    def test_mikado_method_state_template_supports_resume(self):
        """Verify the mikado.md template records what a new session needs to undo and resume."""
        templates = read("skills", "mikado-method", "templates.md")
        state = templates.split("## State file", 1)[1].split("\n## Goal approval", 1)[0]
        for field in ("Done when:", "Check:", "Branch:", "Base:", "Attempts without a finished node:",
                      "Current attempt:", "## Graph", "## Later", "- [ ]", "- [x]", "error:"):
            with self.subTest(field=field):
                self.assertIn(field, state)

    def test_mikado_method_undoes_by_path(self):
        """Verify the undo touches only the attempt's files and names the broad commands it must not run."""
        undo = flat(section(read("skills", "mikado-method", "SKILL.md"), "## Undo an attempt"))
        self.assertIn("git restore --staged --worktree -- <file>", undo)
        self.assertIn("git status --porcelain", undo)
        banned = undo.split("Never run", 1)[1]
        for command in ("git checkout -- .", "git reset --hard", "git stash", "git clean"):
            with self.subTest(command=command):
                self.assertIn(f"`{command}`", banned)

    def test_mikado_method_sources_stay_out_of_the_weekly_update(self):
        """Verify sources are a table, so update-standards does not pick a skill whose method rarely changes."""
        references = read("skills", "mikado-method", "references.md")
        self.assertNotRegex(references, r"(?m)^\d+\. ")
        self.assertIn("Repo choice", references)
        for source in ("methodsandtools.com", "understandlegacycode.com", "matthiasnoback.nl"):
            with self.subTest(source=source):
                self.assertIn(source, references)

    def test_legacy_catalog_points_to_mikado_method(self):
        """Verify the legacy catalog hands the full loop to mikado-method and names the current plan file."""
        entry = read("skills", "legacy-refactoring", "techniques.md").split("\n### Mikado Method\n", 1)[1]
        self.assertIn("skill `mikado-method`", entry)
        self.assertIn("`03-plan.md`", entry)
        self.assertNotIn("04-plan.md", entry)
        self.assertIn("(skills/mikado-method/SKILL.md)", read("README.md"))

    def test_skill_file_names_are_case_unique(self):
        """Verify no skill folder has two files whose names differ only by case (they collide on macOS)."""
        for folder in (ROOT_DIR / "skills").iterdir():
            if folder.is_dir():
                names = [p.name.lower() for p in folder.iterdir()]
                self.assertEqual(len(names), len(set(names)), folder.name)


class TestEnglishOnly(unittest.TestCase):
    VIETNAMESE_LINE = "Tr\u1ea1ng th\u00e1i"

    def setUp(self):
        self.repo_root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo_root)

    def _write(self, rel, data):
        path = self.repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))

    def _check(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            passed = vi.check_english_only(self.repo_root)
        return passed, output.getvalue()

    def test_vietnamese_line_fails_with_file_and_line_until_removed(self):
        for rel in ("skills/x/SKILL.md", "agents/fw-9-x.md", "skills/x/run.sh", "README.md"):
            with self.subTest(file=rel):
                self._write(rel, f"# Title\n{self.VIETNAMESE_LINE}\n")
                passed, output = self._check()
                self.assertFalse(passed)
                self.assertIn(f"[FAIL] {rel}:2: Vietnamese text", output)
                self._write(rel, "# Title\n")
                self.assertTrue(self._check()[0])

    def test_latin1_only_and_decomposed_lines_fail(self):
        for label, line in (
            ("latin-1 only", "kh\u00f4ng c\u00f3"),
            ("upper case", "KH\u00d4NG"),
            ("NFD", unicodedata.normalize("NFD", self.VIETNAMESE_LINE)),
        ):
            with self.subTest(label):
                self._write("skills/x/SKILL.md", f"{line}\n")
                self.assertFalse(self._check()[0])

    def test_allowed_name_and_hidden_file_pass(self):
        self._write("skills/x/references.md", "See the Di\u00e1taxis guide.\n")
        self._write("skills/x/.hidden", f"{self.VIETNAMESE_LINE}\n")
        self.assertTrue(self._check()[0])

    def test_non_utf8_file_fails_with_its_name(self):
        self._write("skills/x/data.md", b"\xff\xfe\n")
        passed, output = self._check()
        self.assertFalse(passed)
        self.assertIn("[FAIL] skills/x/data.md", output)

    def test_repository_holds_no_vietnamese_text(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(vi.check_english_only(ROOT_DIR))


if __name__ == "__main__":
    unittest.main()
