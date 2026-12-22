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


STEP_POINTER = re.compile(
    r"^Làm theo \[`(?P<name>[^`]+)`\]\([^)]*\) \(`\$\{CLAUDE_SKILL_DIR\}/[^`]+`\) khi vào bước này\.$",
    re.MULTILINE,
)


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
    "resume.md": "## Làm tiếp",
    "test-expectation-change.md": "## Đổi kỳ vọng của test có sẵn",
    "blocker-decision.md": "## Quyết định khi bị chặn",
}


STEP_FILES = {
    "b4-code.md": f"## {STEPS['code']}. Code",
    "b5-verify.md": f"## {STEPS['verify']}. Verify",
    "b6-review.md": f"## {STEPS['review']}. Review và sửa",
    "b7-evidence.md": f"## {STEPS['evidence']}. Bằng chứng",
}


RETRY_RULE = (
    f"Retry trên Opus: giao lại cho `{AGENTS['implement']}` một dòng, phát hiện hay mục đã `hỏng` (ở {STEPS['code']}, {STEPS['review']}, "
    "`Vòng sửa`, `Làm tiếp` hay `Quyết định khi bị chặn`) thì spawn agent đó với tham số `model: \"opus\"`; "
    "mục chưa từng `hỏng` dùng model của agent."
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
    def test_feature_workflow_retries_hong_items_on_opus(self):
        """Verify a hỏng item handed back to fw-4-implement is spawned on opus, the rule lives once in Luật chuyển bước, and the split files point to it."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        rule = flat(section(skill, "## Luật chuyển bước"))
        self.assertIn(RETRY_RULE, rule)
        pointer = "luật `Retry trên Opus` của `## Luật chuyển bước` trong `SKILL.md`"
        texts = [skill] + [read("skills", "feature-workflow", name) for name in SPLIT_SECTIONS]
        self.assertEqual(sum(flat(text).count('`model: "opus"`') for text in texts), 1)
        for name in ("resume.md", "blocker-decision.md"):
            with self.subTest(file=name):
                self.assertIn(pointer, flat(read("skills", "feature-workflow", name)))

    def test_b5_review_records_fix_marker_and_resume_bounds_improvement_ranges(self):
        """Verify b6-review.md writes one fix marker, resume reads it with a fallback and restores B5 improvements from <mốc>..HEAD (#146)."""
        b5 = flat(read("skills", "feature-workflow", "b6-review.md"))
        self.assertIn("`Mốc sửa: <hash>`", b5)
        self.assertGreaterEqual(b5.count("Mốc sửa: <hash"), 2)
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("dòng `Mốc sửa: <hash>`", resume)
        self.assertIn("run cũ", resume)
        resume_b5 = flat(read("skills", "feature-workflow", "resume.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertEqual(resume_b5.count("<mốc>..HEAD"), 2)
        self.assertNotIn("<giới hạn>", resume_b5)

    def test_feature_workflow_step_files_live_in_own_files(self):
        """Verify each of B4-B7 has its body in its own file, SKILL.md keeps Vào and Ra and points to the file where the step runs."""
        self.assertTrue(STEP_FILES)
        skill = read("skills", "feature-workflow", "SKILL.md")
        readme = read("README.md")
        for name, heading in STEP_FILES.items():
            with self.subTest(file=name):
                moved = read("skills", "feature-workflow", name)
                self.assertEqual(moved.count(f"\n{heading}\n"), 1)
                self.assertGreater(len(section(moved, heading).splitlines()), 10)
                step = section(skill, heading)
                self.assertIn("**Vào:**", step)
                self.assertIn("**Ra:**", step)
                self.assertIn(f"[`{name}`]({name})", step)
                self.assertIn(f"`${{CLAUDE_SKILL_DIR}}/{name}`", step)
                self.assertEqual(vi.SHARED_REFERENCE_FILES.get(name), f"skills/feature-workflow/{name}")
                self.assertIn(f"(skills/feature-workflow/{name})", readme)
        self.assertEqual(len(STEP_POINTER.findall(skill)), len(STEP_FILES))
        self.assertEqual(len(STEP_POINTER.findall(workflow_text())), 0)

    def test_feature_workflow_cross_step_references_carry_the_file_path(self):
        """Verify every `bước <n> của B4-B7` outside the file holding that step names `${CLAUDE_SKILL_DIR}/<file>` in the same block or the file's opening paragraph."""
        step_file = {heading.split(".")[0].removeprefix("## "): name for name, heading in STEP_FILES.items()}
        reference = re.compile(r"bước \d+\s+(?:của\s+)?(B[4-7])\b")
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
        """Verify Làm tiếp, Đổi kỳ vọng and Quyết định khi bị chặn live in their own files, SKILL.md only points to them, and SKILL.md stays near its 7-step size (under 300 lines, was 499 before the split)."""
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
        """Verify fw-3-plan can write but not run commands, takes only the plan inputs (no findings to apply), picks the option by the #4 and #7 rule, writes the Bảng bước frame, and leaves Trạng thái to the main session."""
        agent = read("agents", f"{AGENTS['plan']}.md")
        frontmatter = vi.parse_frontmatter(agent)
        self.assertEqual(frontmatter["name"], AGENTS['plan'])
        self.assertEqual(frontmatter["tools"], ["Read", "Grep", "Glob", "Write"])
        self.assertEqual(frontmatter["skills"], ["android-standards", "kmp-standards", "legacy-refactoring"])
        inputs = agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertEqual(set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE)), {"REQUIREMENTS", "SOLUTION", "PLAN", "STANDARDS"})
        steps = flat(agent.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in ("#4+#7", "`Số lô: <n> - <lý do>`", "| # | Mục tiêu | File dự kiến | Lô | Trạng thái |", "Ghi `PLAN` (chưa có dòng `Trạng thái`: session chính ghi nó khi bạn trả `xong`)"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        for token in ("số dòng / 9", "tối thiểu 1", "Chỉ được tăng số lô", "Không có trần số lô"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        self.assertNotIn("`plan-review.md`", steps)
        self.assertNotIn("FINDINGS", agent)
        self.assertNotIn("review kế hoạch", agent)
        self.assertNotIn("tối đa 3 lô", steps)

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
        for token in ("git log -S", "git log -L", "workflow:solution-brainstorm", "`CALLER: feature-workflow`", "Skill tool lỗi", "Auto-decide margin", "dòng `Top 2:`"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        self.assertIn("auto-decide: đạt", flat(agent.split("<output>", 1)[1]))

    def test_agent_models_match_expected_and_state_reason(self):
        """Verify every agent pins its expected model and gives one reason line for that model in its body."""
        agents = {path.stem: path for path in (ROOT_DIR / "agents").glob("*.md")}
        self.assertEqual(set(agents), set(EXPECTED_MODELS))
        for name, model in EXPECTED_MODELS.items():
            with self.subTest(agent=name):
                text = agents[name].read_text(encoding="utf-8")
                self.assertEqual(vi.parse_frontmatter(text)["model"], model)
                body = text.split("\n---\n", 1)[1]
                reasons = re.findall(r"^Lý do model: `" + model + r"` - \S.*$", body, flags=re.MULTILINE)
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
                self.assertIn("skill preload và `STANDARDS` cùng tồn tại; `STANDARDS` thắng khi khác", flat(text))
                inputs = text.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
                self.assertIn("- `STANDARDS`:", inputs)
        self.assertTrue(vi.check_agent_skills(ROOT_DIR))

    def test_every_fw_agent_has_return_frame(self):
        """Verify every fw-* agent ends with a `## Trả về` section holding the shared three-line frame."""
        self.assertTrue(vi.check_return_frame(ROOT_DIR))
        implement = vi.section((ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8"), vi.RETURN_HEADING)
        self.assertIn("`<#> xong <hash>`", implement)
        self.assertIn("`<#> hỏng <lý do>`", implement)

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
        for token in ("Ngoại lệ chỉ cho B1", "`platforms.md`", "không giới hạn lượng đọc", "file:line", "`01-requirements.md` ngay khi tìm thấy", "B2-B7 giữ dòng `Cấm`"):
            with self.subTest(token=token):
                self.assertIn(token, coordinator)

    def test_feature_workflow_b1_reads_standards_itself_and_b3_hands_the_plan_to_fw_3_plan(self):
        """Verify B1 has the main session read platforms.md and the standards itself under the B1 exception, with no Explore, and B3 gives the plan to fw-3-plan."""
        text = flat(workflow_text())
        b1 = text.split("## B1. Chốt yêu cầu", 1)[1].split("## B2.", 1)[0]
        b3 = text.split("## B3. Lập kế hoạch", 1)[1].split("## B4.", 1)[0]
        interview = flat(interview_text())
        self.assertNotIn("`Explore`", b1)
        self.assertNotIn("`Explore`", interview)
        self.assertIn("theo ngoại lệ ở `## Session chính là coordinator`", b1)
        for token in ("`platforms.md`", "Tự nhận diện và đọc chuẩn", "rồi ghi đường dẫn vào `Chuẩn áp dụng`"):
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
        """Verify Vòng sửa and B4 step 7 spawn no diff check and the main session reads no diff (#151), and blocker-decision.md and test-expectation-change.md give the history trace and brainstorm to fw-0-blocker."""
        fix_loop = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## Vòng sửa"))
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n7. ", 1)[1])
        for name, text in (("Vòng sửa", fix_loop), ("B4 bước 7", b4)):
            for gone in ("fw-5-review-check", "diff-check"):
                with self.subTest(part=name, gone=gone):
                    self.assertNotIn(gone, text)
        self.assertIn("session chính không đọc diff", fix_loop)
        self.assertIn("B4 không kiểm diff và không spawn agent kiểm nào", b4)
        blocker = flat(read("skills", "feature-workflow", "blocker-decision.md"))
        for token in (f"`{AGENTS['blocker']}`", "`OUT`", "`SUBJECT`", "`auto-decide: đạt`"):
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
            "| Bước | Agent |\n"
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
            "| Bước | Agent |\n"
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
            "| Bước | Agent |\n"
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
        self.assertIn("Thiếu input nào thì báo thiếu gì và dừng", inputs)

        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        for token in (
            "Không đọc file nào khác trong thư mục ticket (thư mục chứa `REQUIREMENTS`)",
            "`lỗi working tree bẩn`",
            "`git rev-parse --short HEAD`",
            "Chạy từng lệnh trong `CHECKS` theo thứ tự, mỗi lệnh một lần",
            "kể cả khi lệnh trước đỏ",
            "Không ghi output vào file",
            "chạy `sh <COMMENT_CHECK> <BASE>` đúng một lần",
            "kể cả khi `CHECKS` là `không có`",
            "Kết quả của nó không đổi `Kết quả`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)

        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        for token in ("Không tạo file log", "Không sửa code", "không commit", "không spawn subagent", "Lệnh đỏ thì báo, không sửa"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)

        output = " ".join(agent.split("<output>", 1)[1].split())
        for token in ("`Kết quả: xanh`", "`Kết quả: đỏ`", "`Kết quả: lỗi <lý do một dòng>`", "`HEAD`", "`<lệnh> | <exit code> | <dòng tóm tắt>`", "tối đa 20 dòng lỗi", "`không có lệnh kiểm`", "`Comment check: <exit code> | <dòng tổng>`", "tối đa 30 hit đầu, mỗi hit chép nguyên dòng `<file>:<line>: ...` và dòng `hint:` của nó"):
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
        self._write_skill("long-skill", ["name: long-skill", "description: " + "ă" * 401])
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
        techniques_part = text.split("## Kỹ thuật", 1)[1]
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
        required_fields = ("Bậc:", "Mũ:", "Khi dùng:", "Khi leo bậc:", "Các bước:", "Test bắt buộc:", "Nợ còn lại:")
        for name in required_techniques:
            with self.subTest(technique=name):
                self.assertIn(name, entries)
                for field in required_fields:
                    self.assertIn(f"- {field}", entries[name])

        gate = text.split("## Kiểm tra SRP", 1)[1].split("## Kiểm tra phạm vi owner", 1)[0]
        for token in ("YAGNI", "trách nhiệm MỚI", "Extract Method/Class", "nợ SRP", "Đề xuất refactor tiếp"):
            self.assertIn(token, gate)

        owner_gate = text.split("## Kiểm tra phạm vi owner", 1)[1].split("## Thang chi phí", 1)[0]
        for token in ("từ hẹp tới rộng", "caller truyền vào", "không phải hòa", "Lý do scope rộng hơn", "dừng đúng lúc"):
            self.assertIn(token, owner_gate)
        self.assertIn("cùng phạm vi owner", text.split("## Quy ước chung", 1)[1])

        for token in (
            "Mikado",
            "characterization test",
            "happy",
            "edge",
            "error",
            "Lý do bậc rẻ hơn không đủ",
            "≥2 consumer",
            "Mũ: feature",
            "Mũ: chung",
        ):
            self.assertIn(token, text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_legacy_boy_scout_rule(self):
        """Verify the Boy Scout section states unit, scope, allowed and banned kinds, commit order and the exit line."""

        text = read_legacy_catalog()
        section = " ".join(text.split("\n## Boy Scout\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            "mỗi mục `STEP` sửa file có sẵn",
            "doc và prompt",
            "Config thuần",
            "không cần ghi lý do",
            "chỉ hàm hoặc class",
            "đổi tên cho rõ",
            "tách hàm",
            "bỏ lặp",
            "thay magic number bằng hằng có tên",
            "xoá code chết hoặc comment cũ",
            "đơn giản điều kiện",
            "thêm test thiếu cho hành vi bị chạm",
            "đổi hành vi",
            "thêm abstraction mới",
            "đổi chỉ format",
            "đổi ngoài phạm vi chạm",
            "Commit `refactor` riêng, test xanh, đứng trước commit tính năng",
            "không tạo commit thứ hai",
            "không có cải thiện: <lý do>",
            "không đổi chỉ để đủ luật",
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
        self.assertLess(text.index("\n## Boy Scout\n"), text.index("\n## Đường cũ bị thay\n"))
        section = " ".join(text.split("\n## Đường cũ bị thay\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            "hàm, class, nhánh flag/config, resource",
            "test chỉ kiểm đường cũ",
            "Áp cả cho config thuần",
            "Grep tên và literal của đường cũ",
            "không tính tham chiếu từ chính đường cũ và từ test chỉ kiểm đường cũ",
            "xoá trong commit tính năng của mục",
            "không tách thành commit `refactor`",
            "không tính là cải thiện `## Boy Scout`",
            "ngoại lệ duy nhất của luật không xoá test có sẵn",
            "mọi assertion của test chỉ kiểm symbol hoặc literal của đường cũ bị xoá trong cùng commit",
            "grep ở `HEAD` không còn tham chiếu",
            "Code chết có sẵn",
            "chỉ xoá trong phạm vi Boy Scout",
            "`Đề xuất refactor tiếp`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, section)
        self.assertNotIn("http://", section)
        self.assertNotIn("https://", section)

    def test_old_path_test_deletion_exception_has_one_source(self):
        """Verify the test-deletion bans point at the replaced-path exception and only legacy-refactoring states its condition."""

        sources = (
            ("agents", "fw-4-implement.md", "Không xoá, skip hay nới lỏng test", "Thấy việc khác"),
            ("agents", "fw-6-review.md", "không test hay assertion nào bị xoá, nới lỏng hay skip", "- Phạm vi:"),
        )
        condition = "grep ở `HEAD` không còn tham chiếu"
        for directory, name, start, end in sources:
            with self.subTest(file=name):
                text = " ".join(read(*directory.split("/"), name).split())
                begin = text.index(start)
                segment = text[begin : text.index(end, begin)]
                self.assertIn("`## Đường cũ bị thay`", segment)
                self.assertNotIn(condition, text)
        self.assertIn(condition, " ".join(read_legacy_catalog().split()))

    def test_legacy_catalog_refactors_touched_code_first(self):
        """Verify touched weak code gets characterization tests and a separate refactor commit, and in-place fixes need user consent."""

        text = read_legacy_catalog()
        touched = text.split("\n## Code cũ bị chạm\n", 1)[1].split("\n## ", 1)[0]
        for token in (
            "Chưa có test: viết characterization test cho phần chạm tới trước",
            "refactor phần chạm tới về chuẩn thành commit `refactor` riêng, trước commit tính năng",
            "Sửa tại chỗ tối thiểu (không refactor) chỉ khi người dùng đồng ý ở B1",
            "ghi nợ như cũ",
            "Đề xuất refactor tiếp",
            "<2 implementation",
        ):
            with self.subTest(token=token):
                self.assertIn(token, touched)
        self.assertLess(touched.index("characterization test"), touched.index("commit `refactor`"))

        srp = text.split("\n## Kiểm tra SRP\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Sửa tại chỗ tối thiểu chỉ khi người dùng đồng ý ở B1", srp)
        self.assertNotIn("Không có lưới test hoặc tách vượt ngân sách: sửa tại chỗ tối thiểu", srp)
        quy_uoc = text.split("\n## Quy ước chung\n", 1)[1]
        self.assertIn("Không dựng abstraction mới khi <2 implementation", quy_uoc)
        self.assertIn("kể cả khi chỉ có 1 consumer", quy_uoc)

        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        converge = flat(brainstorm.split("### Step 5.", 1)[1].split("### Step 6.", 1)[0])
        self.assertIn("writes characterization tests for the touched part first", converge)
        self.assertIn("in its own `refactor` commit before the feature commit (`## Code cũ bị chạm` in the `legacy-refactoring` rules)", converge)
        self.assertIn("only when the user agreed to it (`/feature-workflow` B1, or Step 3 here)", converge)
        self.assertNotIn("A follows the check's cheapest reaction;", converge)
        self.assertIn("which the requirements file records as a `Sửa tại chỗ được đồng ý` line", converge)

        flat_touched = " ".join(touched.split())
        for token in (
            "`Các quyết định` của `01-requirements.md` có dòng `Sửa tại chỗ được đồng ý: <file hoặc vùng>` phủ phần chạm tới",
            "Chạy riêng `/solution-brainstorm` thì hỏi người dùng ở Step 3.",
            f"`{AGENTS['implement']}` không hỏi được người dùng",
            "có dòng `Sửa tại chỗ được đồng ý` phủ phần đó thì sửa tại chỗ tối thiểu;",
            "có dòng `Tự quyết qua brainstorm` phủ phần đó thì làm theo phương án của dòng đó;",
            "không có dòng nào thì ghi `<#> hỏng không đưa được vào harness: <file hoặc vùng>` cho mục đó",
            "session chính xử lý theo `## Quyết định khi bị chặn` của `feature-workflow/blocker-decision.md`.",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_touched)
        self.assertNotIn("session chính hỏi người dùng", flat_touched)
        self.assertNotIn("ghi `nợ chưa test: <symbol>` và hỏi người dùng.", touched)
        self.assertIn(f"ghi vào `Đề xuất refactor tiếp` (trong `/feature-workflow`: `{AGENTS['implement']}` ghi vào `Việc phát sinh` kèm danh sách file, không ghi hai nơi)", flat_touched)
        self.assertIn("dòng `Sửa tại chỗ được đồng ý` như mục Code cũ bị chạm", srp)

        workflow = workflow_text()
        b1 = " ".join(workflow.split("\n## B1.", 1)[1].split("\n## B2.", 1)[0].split())
        interview = flat(interview_text())
        self.assertIn("ghi vào `Các quyết định` dòng `Sửa tại chỗ được đồng ý: <file hoặc vùng>`", interview)
        self.assertIn("`<Base directory của skill này>/../legacy-refactoring/SKILL.md`", interview)
        self.assertIn("không có dòng đó nghĩa là không đồng ý", interview)
        self.assertIn("kèm dòng `Sửa tại chỗ được đồng ý` nếu có", interview)
        self.assertIn("kèm dòng `Sửa tại chỗ được đồng ý` nếu có", b1)

        implementer = read("agents", f"{AGENTS['implement']}.md")
        code = " ".join(implementer.split("<steps>", 1)[1].split("</steps>", 1)[0].split("\n   2. ", 1)[1].split("\n   3. ", 1)[0].split())
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        self.assertIn("- `LEGACY_RULES`: đường dẫn tuyệt đối tới `legacy-refactoring/SKILL.md`", inputs)
        self.assertIn("`legacy-refactoring/SKILL.md` (`LEGACY_RULES`; thiếu thì Glob `**/legacy-refactoring/SKILL.md`)", code)
        self.assertIn("- `LEGACY_RULES`: `<Base directory của skill này>/../legacy-refactoring/SKILL.md`.", workflow)
        for token in (
            "Phần chạm tới không đưa được vào harness thì không hỏi người dùng",
            "có dòng `Sửa tại chỗ được đồng ý` phủ phần đó thì sửa tại chỗ tối thiểu và ghi nợ theo `legacy-refactoring/SKILL.md`;",
            "có dòng `Tự quyết qua brainstorm` phủ phần đó thì làm đúng phương án của dòng đó trong `DESIGN`;",
            "không có dòng nào thì không commit mục, khôi phục như bước 5 và ghi `<#> hỏng không đưa được vào harness: <file hoặc vùng>`, để session chính xử lý theo `## Quyết định khi bị chặn` của `feature-workflow/blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertNotIn("hoặc theo phương án của dòng tự quyết", code)

        body = workflow.split("---", 2)[2]
        b3_report = " ".join(body.split(f"\n## {STEPS['code']}.", 1)[1].split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        for token in (
            "Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>` và dòng `hỏng không đưa được vào harness: <vùng>`: xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md` trước khi hỏi người dùng",
            "Người dùng chọn sửa tại chỗ tối thiểu cho vùng đó thì ghi dòng `Sửa tại chỗ được đồng ý: <vùng>` vào `Các quyết định` của `01-requirements.md`, rồi giao lại như bước 3 của `## Quyết định khi bị chặn` của `blocker-decision.md`",
            "không chọn thì dừng",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b3_report)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = " ".join(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0].split())
        self.assertIn("dòng `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`", resume_b3)
        resume_b4 = " ".join(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        self.assertIn("Blocker hoặc Major ghi `hỏng` thì hỏi người dùng làm lại hay dừng, trừ lý do `hỏng không đưa được vào harness`: không hỏi câu đó mà theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`", resume_b4)
        b4_fix = " ".join(body.split(f"\n## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0].split())
        self.assertIn("dừng và hỏi người dùng làm lại hay dừng, trừ lý do `hỏng không đưa được vào harness` hay `hỏng test có sẵn cần đổi kỳ vọng`: không hỏi câu đó mà xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`.", b4_fix)
        self.assertNotIn("theo `## Quyết định khi bị chặn` của `blocker-decision.md` trước khi hỏi", b4_fix)
        fix_loop = " ".join(body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn("Mục `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng`: trước lần sửa sau, xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`; mục giao lại vẫn là lần sửa đó", fix_loop)

    def test_feature_workflow_six_steps(self):
        """Verify the seven steps, their artifact gates, and the blind read-only reviewer."""

        skill = workflow_text()
        body = skill.split("---", 2)[2]
        headings = re.findall(r"^## (B\d)\. ", body, flags=re.MULTILINE)
        self.assertEqual(headings, ["B1", "B2", STEPS['plan'], STEPS['code'], STEPS['verify'], STEPS['review'], STEPS['evidence']])
        self.assertIn("# Feature Workflow (7 bước)", body)
        self.assertIn('"Tôi đang dùng skill feature-workflow, gồm 7 bước."', body)
        self.assertNotIn("4 bước", body)

        artifacts = ["01-requirements.md", "02-solution.md", TICKET['plan'], TICKET['implementation'], TICKET['verify'], TICKET['review'], TICKET['evidence']]
        steps = re.split(r"^## B\d\. .*$", body, flags=re.MULTILINE)[1:]
        for step, artifact in zip(steps, artifacts):
            with self.subTest(artifact=artifact):
                self.assertIn(f"**Ra:** `{artifact}`", step)
        for step, previous in zip(steps[1:], artifacts):
            with self.subTest(gate=previous):
                self.assertIn(f"**Vào:** `{previous}`", step)
        self.assertEqual(len(steps), len(artifacts))
        self.assertIn("`Trạng thái: xong`", body)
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
        self.assertIn("Không đọc file nào khác trong thư mục ticket (thư mục chứa `REQUIREMENTS`)", reviewer)
        review_step = steps[5]
        for hidden in ("`02-solution.md`", f"`{TICKET['implementation']}`"):
            self.assertIn(hidden, review_step)
        self.assertIn('không dùng `subagent_type: "fork"`', review_step)
        self.assertIn("`STANDARDS`", review_step)
        self.assertIn("`STANDARDS`", reviewer.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        self.assertIn("`Vi phạm chuẩn`", reviewer.split("<output>", 1)[1])

        self.assertIn("`01-requirements.md`", steps[2].split("1. Chọn", 1)[0])
        self.assertIn("#4 (Extensibility) và #7 (Maintainability) đều ≥ 4", steps[2])
        pick = steps[2].split("\n1. ", 1)[1].split("\n2. ", 1)[0]
        pick_flat = " ".join(pick.split())
        self.assertIn("Trong các phương án có tiêu chí #4 (Extensibility) và #7 (Maintainability) đều ≥ 4, chọn phương án có #4+#7 cao nhất", pick_flat)
        self.assertIn("hoà thì Total cao hơn thắng", pick_flat)
        self.assertIn("luật hoà ở `## Weights` của `<Base directory của skill này>/../solution-brainstorm/templates.md`", pick_flat)
        self.assertIn("Không phương án nào đạt thì dừng và hỏi người dùng", pick_flat)
        self.assertNotIn("Chọn phương án có Total cao nhất", pick_flat)
        assess = " ".join(steps[2].split("\n2. ", 1)[1].split("\n3. ", 1)[0].split())
        self.assertIn("Phương án chọn ở bước 1 khác phương án trong `Recommendation` của `02-solution.md` thì thêm một câu nêu lý do lệch vào đánh giá này; luật chọn ở bước 1 không đổi", assess)
        templates = read("skills", "solution-brainstorm", "templates.md")
        criteria = templates.split("## Criteria", 1)[1].split("## Option card", 1)[0]
        self.assertRegex(criteria, r"(?m)^4\. Extensibility")
        self.assertRegex(criteria, r"(?m)^7\. Maintainability")
        self.assertNotIn("vòng 2", review_step)
        self.assertNotIn("Không có vòng 3", review_step)
        self.assertIn("Gọi Skill `requirements-interview` (trong plugin: `workflow:requirements-interview`)", flat(steps[0]))
        self.assertIn("Không push, không tạo PR", body)
        self.assertIn("Session chính không tự sửa code", body)

    def test_standards_skills_guardrails(self):
        """Verify each platform standards skill is model-invocable, routes to its reference files, and replaced the old wrappers."""
        platforms = (ROOT_DIR / "skills" / "solution-brainstorm" / "platforms.md").read_text(encoding="utf-8")
        for name, heading in (("android-standards", "## Android"), ("kmp-standards", "## Kotlin Multiplatform")):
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
                self.assertIn("## Luật bắt buộc", skill)

                router = skill.split("## Đọc thêm khi cần", 1)[1].split("\n## ", 1)[0]
                linked = set(re.findall(r"\| `([a-z-]+\.md)` \|", router))
                references = {p.name for p in base.glob("*.md") if p.name != "SKILL.md"}
                self.assertEqual(linked, references)
                for reference in references:
                    self.assertIn(f"Read by `{name}`", (base / reference).read_text(encoding="utf-8"))

                section = platforms.split(f"{heading}\n", 1)[1].split("\n## ", 1)[0]
                self.assertIn(f"`{name}`", section)

        self.assertIn("migration.md", (ROOT_DIR / "skills" / "android-standards" / "SKILL.md").read_text(encoding="utf-8"))
        scanned = [ROOT_DIR / "README.md", *ROOT_DIR.glob(".claude-plugin/*.json"), *ROOT_DIR.glob("skills/*/*.md"), *ROOT_DIR.glob("agents/*.md")]
        for path in scanned:
            with self.subTest(stale_reference=path.name):
                self.assertNotIn("standards-workflow", path.read_text(encoding="utf-8"))

    def test_feature_workflow_b1_question_card(self):
        """Verify the interview keeps its counts, choice rules, question card, and answer syntax in questions.md, each under its own heading, and SKILL.md only points to it."""
        card = read("skills", "requirements-interview", "questions.md")
        headings = re.findall(r"^## (.+)$", card, flags=re.MULTILINE)
        self.assertEqual(headings, ["Counts", "Nhánh bắt buộc", "Luật lựa chọn", "Question card", "Trả lời", "Chuyển tiếp"])

        counts = flat(section(card, "## Counts"))
        self.assertIn("6 lựa chọn mỗi câu", counts)
        self.assertIn("Chỉ được 2 lựa chọn khi câu thật sự chỉ có 2 lựa chọn, và phải nói vì sao", counts)
        self.assertIn("Tối đa 5 câu mỗi vòng", counts)

        rules = flat(section(card, "## Luật lựa chọn"))
        for token in (
            "Các lựa chọn khác nhau về hướng, không chỉ về mức",
            "ít nhất 1 lựa chọn theo chuẩn đã đọc",
            "ít nhất 1 lựa chọn ngoài khung: đặt lại vấn đề, tách story, không làm, hoặc hướng khác",
            "Không có hai lựa chọn chỉ khác nhau ở chi tiết",
            "không về cách code: việc đó của `solution-brainstorm`",
            "Hàng xếp theo Mức từ Low tới High",
            "Hai luật \"ít nhất 1\" trên áp dụng cho câu 6 lựa chọn",
            "Câu chỉ có 2 lựa chọn thì một trong hai là lựa chọn theo chuẩn, và câu đó nói vì sao không có hướng ngoài khung",
            "Lựa chọn ngoài khung trả lời khác câu hỏi đang đặt, không phải thêm một biến thể của cùng câu trả lời",
            "Hàng đó ghi rõ nó theo chuẩn hay convention nào (tên chuẩn hoặc file:line)",
            "Hai hàng chỉ khác nhau ở một chi tiết người dùng thấy (một dòng in, một nhãn, một tên cột) là cùng một hướng: gộp lại",
            "Mỗi hàng tự đứng được: không ô nào mô tả bằng tham chiếu tới hàng khác (\"Như (x)\", \"giống (x)\")",
            "không có hai hàng cùng nội dung ở cột Người dùng thấy gì",
            "Câu mà các lựa chọn chỉ khác nhau ở cách code thì không hỏi ở đây",
            "Hàng xếp theo Mức từ Low tới High, kể cả hàng ngoài khung",
            "Lựa chọn của mọi câu chỉ hiện dưới dạng bảng 5 cột `Lựa chọn | Mức | Người dùng thấy gì | Impact lên code và rủi ro bug | Khi nào chọn`",
            "kể cả câu 2 lựa chọn và câu viết lại sau `<số câu>?`; không viết lựa chọn thành bullet hay văn xuôi",
        ):
            with self.subTest(rule=token):
                self.assertIn(token, rules)
        self.assertNotIn("Trước khi gửi vòng", rules)

        question = section(card, "## Question card")
        decision = "- Quyết định cần chốt: <một câu>"
        self.assertIn(decision, question)
        self.assertNotIn("nếu chọn sai", question)
        self.assertLess(question.index(decision), question.index("- Vì sao quan trọng:"))
        self.assertLess(question.index("- Vì sao quan trọng:"), question.index("- Bối cảnh:"))
        self.assertIn("- Vì sao quan trọng: chọn sai thì người dùng thấy hỏng gì", question)
        self.assertIn("| Lựa chọn | Mức | Người dùng thấy gì | Impact lên code và rủi ro bug | Khi nào chọn |", question)
        rows = re.findall(r"^\| \(([a-f])\)", question, flags=re.MULTILINE)
        self.assertEqual(rows, ["a", "b", "c", "d", "e", "f"])
        self.assertEqual(len(re.findall(r"^\| \([a-f]\) ⭐", question, flags=re.MULTILINE)), 1)
        self.assertEqual(re.findall(r"^\| \([a-f]\)[^|]*\| ([^|]*) \|", question, flags=re.MULTILINE), ["<Low/Mid/High>"] * 6)
        question_flat = flat(question)
        for token in (
            "Trước khi gửi vòng, soát từng câu theo các luật ở `## Luật lựa chọn` và khung card trên",
            "card còn thuật ngữ dự án chưa giải thích",
            "người mới không phân biệt được các lựa chọn",
            "thì viết lại câu đó",
            "hoặc lựa chọn không hiện dưới dạng bảng",
            "Mỗi vòng có ít nhất 1 câu thì có bảng tổng quan, một lần, sau khối `Tự tra` (nếu có) và trước Q1",
            "cột `Level` là Mức của lựa chọn được đề xuất",
            "| # | Question | Decision to make | ⭐ Recommendation | Level |",
            "| Q1 | <tiêu đề> | <một câu> | (c) <lựa chọn> | <Low/Mid/High> |",
        ):
            with self.subTest(self_check=token):
                self.assertIn(token, question_flat)
        self.assertEqual(question_flat.count("Trước khi gửi vòng"), 1)
        self.assertIn("⭐ đặt ở hàng được đề xuất, hàng nào cũng được", question_flat)
        self.assertIn("Số hàng ở mỗi Mức tuỳ câu, không cần đều", question_flat)
        self.assertIn("➡️ Đề xuất: <lựa chọn>, vì <lý do>.", question)
        for token in (
            "<1-2 câu lời thường tả cái người dùng thấy hôm nay>",
            "mỗi thuật ngữ dự án (class, module, flag, tên màn hình) giải thích ở lần đầu xuất hiện hoặc thay bằng cái người dùng thấy",
            "cột `Người dùng thấy gì` bắt buộc có ví dụ cụ thể (màn hình, giá trị hoặc kịch bản)",
        ):
            with self.subTest(plain=token):
                self.assertIn(token, question_flat)

        answer = flat(section(card, "## Trả lời"))
        self.assertIn("một lần mỗi vòng", answer)
        for token in (
            "`yes` (nhận mọi đề xuất)",
            "`<số câu><chữ>` như `1c 2a` (chọn theo câu)",
            "`<số câu>?`",
            "chưa hiểu, giải thích thêm",
            "viết lại đơn giản hơn, không lặp nguyên",
            "lựa chọn vẫn là bảng 5 cột",
            "trả lời tự do",
        ):
            with self.subTest(answer=token):
                self.assertIn(token, answer)

        self.assertNotIn("B1", card)
        skill = read("skills", "feature-workflow", "SKILL.md")
        interview = read("skills", "requirements-interview", "SKILL.md")
        b1 = flat(interview_text())
        self.assertIn("[`questions.md`](questions.md)", b1)
        self.assertIn("`${CLAUDE_SKILL_DIR}/questions.md`", b1)
        before_first_question = b1.split("Trước câu hỏi đầu tiên, ", 1)[1].split(". ", 1)[0]
        self.assertIn("nhận diện nền tảng qua `platforms.md`", before_first_question)
        self.assertIn("và đọc chuẩn tìm được, rồi đọc [`questions.md`]", before_first_question)
        self.assertEqual(b1.count("Trước câu hỏi đầu tiên"), 1)
        for old in (
            "3-4 lựa chọn",
            "trên một trục",
            "(a) gọn nhất ..., (b) theo chuẩn đã đọc ..., (c) bền nhất ..., (d) ...",
            "Impact so với hiện tại",
            "Tối đa 5 câu mỗi vòng",
            'Trả lời "yes"',
        ):
            with self.subTest(removed=old):
                self.assertNotIn(old, b1)
        self.assertNotRegex(skill, r"\b6 lựa chọn")
        self.assertNotRegex(interview, r"\b6 lựa chọn")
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
        for heading in ("## Phân loại", "## Câu hỏi", "## Routes", "## Ví dụ", "## Mâu thuẫn giữa run"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", routing)
        classify = flat(section(routing, "## Phân loại"))
        self.assertIn("ý định", classify)
        self.assertIn("không theo từ khoá", classify)
        self.assertIn("tạo ticket thay vì dùng .workflow", classify)
        self.assertIn("tạo 1 issue, 0 commit", classify)
        routes = section(routing, "## Routes")
        for kind in ("`code`", "`artifact`", "`answer`", "`review`", "`mixed`"):
            with self.subTest(kind=kind):
                self.assertRegex(routes, rf"\n\| {re.escape(kind)} \|")
        for target in ("`issue-writing`", "`gh issue create`", "`bio:jira-ticket`", "`pr-explainer`",
                       "`solution-brainstorm`", "`deep-research`", "`code-review`", "`review-pr-solid`"):
            with self.subTest(target=target):
                self.assertIn(target, routes)
        ask = flat(section(routing, "## Câu hỏi"))
        self.assertIn("không hỏi có/không", ask)
        self.assertIn(f"Chỉ `code` mới chạy B1-{STEPS['evidence']}", ask)
        self.assertIn("không tạo nhánh, không commit", ask)
        examples = section(routing, "## Ví dụ")
        for kind in ("`artifact`", "`answer`", "`review`"):
            with self.subTest(example=kind):
                self.assertIn(kind, examples)
        self.assertGreaterEqual(examples.count("không tạo nhánh"), 3)
        conflict = flat(section(routing, "## Mâu thuẫn giữa run"))
        self.assertIn("`Kết quả bàn giao`", conflict)
        self.assertIn("dừng trước bước kế tiếp", conflict)
        self.assertIn("quay lại `## Phân loại`", conflict)

    def test_story_size_file(self):
        """Verify story-size.md holds the size rule, reductions per size, never-skip steps, skip record, and subagent counts."""
        size = read("skills", "feature-workflow", "story-size.md")
        for heading in ("## Chọn quy mô", "## Rút gọn", "## Không bao giờ bỏ", "## Ghi bỏ qua", "## Số subagent"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", size)
        choose = flat(section(size, "## Chọn quy mô"))
        for token in ("`nhỏ`", "`vừa`", "`lớn`", "số file", "public API", "rủi ro",
                      "Mặc định khi không rõ quy mô: `vừa`", "Blocker nâng story lên `vừa`"):
            with self.subTest(token=token):
                self.assertIn(token, choose)
        rows = flat(section(size, "## Rút gọn"))
        for token in ("thêm một dòng", "profile `nhỏ`", "dòng `SIZE:`", "mode `inline`", "bỏ bước 1-2",
                      "`Lệnh build và test`", "`git diff --name-only BASE..HEAD`", "không chắc thì chạy hết",
                      "B3 bước 1-2"):
            with self.subTest(token=token):
                self.assertIn(token, rows)
        self.assertNotIn("B6 kiểm phát hiện", rows)
        self.assertNotIn("`fw-5-review-check`", rows)
        self.assertNotIn("B3 review", rows)
        steps_line = flat(size)
        for token in (
            "B7: <lấy bằng chứng UI | không yêu cầu bằng chứng | không có UI>",
            "(`UI: không` thì `không có UI`; còn lại `Bằng chứng UI: không` thì `không yêu cầu bằng chứng`)",
        ):
            with self.subTest(steps_line=token):
                self.assertIn(token, steps_line)
        self.assertNotIn("B1 đã chốt cách làm", size)
        self.assertNotIn("bỏ B2", size)
        b2_row = next(line for line in section(size, "## Rút gọn").splitlines() if line.startswith("| B2 tìm giải pháp"))
        self.assertNotIn("bỏ qua:", b2_row)
        self.assertIn("B2 không bao giờ bị bỏ hẳn", flat(section(size, "## Không bao giờ bỏ")))
        never = flat(section(size, "## Không bao giờ bỏ"))
        self.assertIn(f"{STEPS['code']}, {STEPS['verify']} và {STEPS['review']} không bao giờ bị bỏ khi code đổi", never)
        self.assertIn(f"`Các bước: B1-{STEPS['evidence']}; rút gọn:", choose)
        self.assertIn(f"không bao giờ có dòng `Các bước` thiếu {STEPS['code']}, {STEPS['verify']} hay {STEPS['review']}",
                      choose)
        skip = flat(section(size, "## Ghi bỏ qua"))
        self.assertIn("`bỏ qua: <lý do>`", skip)
        self.assertIn("`Làm tiếp` coi việc đó là xong", skip)
        self.assertIn(f"`{TICKET['review']}`", skip)
        self.assertNotIn("`05-review-<n>.md`", skip)
        count = flat(section(size, "## Số subagent"))
        for token in ("Trước", "Sau", "1 reviewer kế hoạch", f"`{AGENTS['implement']}`", f"`{AGENTS['review']}`", f"`{AGENTS['verify']}`", "0 (mode `inline`", "tối đa 4"):
            with self.subTest(token=token):
                self.assertIn(token, count)
        self.assertNotIn("judge", count)
        count_rows = [line for line in section(size, "## Số subagent").splitlines() if line.startswith("|")]
        self.assertEqual([c.strip() for c in count_rows[0].strip("|").split("|")], ["", "B1", "B2", "B3", "B4", STEPS["verify"], STEPS["review"], "Tổng"])
        after = [c.strip() for c in count_rows[3].strip("|").split("|")]
        self.assertEqual(after[0], "Sau")
        self.assertEqual(after[5], f"1 `{AGENTS['verify']}`")
        before = [c.strip() for c in count_rows[2].strip("|").split("|")]
        self.assertEqual((before[1], before[7]), ("0", "6"))
        self.assertEqual((after[1], after[7]), ("0", "4-6"))
        self.assertEqual(before[6], f"1 `{AGENTS['review']}`")
        self.assertEqual(after[3], f"1 `{AGENTS['plan']}`")
        self.assertNotIn("Explore", count)
        for token in (f"1 `{AGENTS['review']}`", f"1 `{AGENTS['implement']}`", f"1 `{AGENTS['verify']}` khi có sửa"):
            with self.subTest(review_column=token):
                self.assertIn(token, after[6])
        self.assertNotIn("Blocker/Major", after[6])
        self.assertNotIn("kiểm phát hiện)", count)
        self.assertNotIn("một lần review", count)
        self.assertIn("(tối đa 6)", count)
        self.assertNotIn("diff-check", count)
        b2 = flat(read("skills", "feature-workflow", "SKILL.md").split("## B2.", 1)[1].split("## B3.", 1)[0])
        for token in ("`SIZE: <nhỏ|vừa|lớn>`", "phần trước ` - `"):
            self.assertIn(token, b2)

    def test_b2_stops_for_user_choice_unless_auto_pilot(self):
        """Verify B2 stops for the user's pick, B3 uses it, auto pilot keeps the rule, and resume handles both."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        b2 = flat(skill.split("## B2.", 1)[1].split("## B3.", 1)[0])
        for token in ("thì dừng, trình các phương án giữ lại", "hỏi lại", "không dùng luật của B3 bước 1 thay", "`Người dùng chọn: <phương án>`", "dòng `auto pilot` thì sang B3 không dừng"):
            with self.subTest(token=token):
                self.assertIn(token, b2)
        self.assertNotIn("Không dừng hỏi người dùng sau bước này", skill)
        b3 = flat(skill.split("## B3.", 1)[1].split("## B4.", 1)[0])
        self.assertIn("dùng phương án đó, bỏ bước 1", b3)
        self.assertIn("không chọn thay người dùng", b3)
        self.assertIn("`auto pilot`", flat(skill.split("## Khởi tạo", 1)[1].split("## Làm tiếp", 1)[0]))
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("thiếu dòng `Người dùng chọn:`", resume)
        self.assertIn("`auto pilot` thì sang B3 không hỏi", resume)

    def test_resume_treats_skip_as_done(self):
        """Verify resume.md treats any task recorded as `bỏ qua:` as done at every step and points to story-size.md."""
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        self.assertIn("Ở mọi bước, việc có dòng `bỏ qua: <lý do>` trong file Ra coi là xong, không chạy lại", resume)
        self.assertIn("`## Ghi bỏ qua` của `${CLAUDE_SKILL_DIR}/story-size.md`", resume)

    def test_story_size_registered(self):
        """Verify story-size.md is a shared reference and README links it after deliverable-routing.md in the Feature Workflow section."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("story-size.md"), "skills/feature-workflow/story-size.md")
        workflow = section(read("README.md"), "## Feature Workflow")
        routing_link = workflow.index("(skills/feature-workflow/deliverable-routing.md)")
        size_link = workflow.index("(skills/feature-workflow/story-size.md)")
        self.assertLess(routing_link, size_link)

    def test_skill_points_to_story_size(self):
        """Verify SKILL.md records Quy mô in the B1 summary and Ra, points to story-size.md in the step rules, and stays under 500 lines."""
        skill = workflow_text()
        rules = flat(section(skill, "## Luật chuyển bước"))
        self.assertIn("`${CLAUDE_SKILL_DIR}/story-size.md`", rules)
        self.assertIn("`bỏ qua: <lý do>`", rules)
        b1 = flat(section(skill, "## B1. Chốt yêu cầu"))
        ra = b1[b1.index("**Ra:**"):]
        self.assertIn("dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>`", b1[:b1.index("**Ra:**")])
        self.assertIn("trường `Quy mô: <nhỏ|vừa|lớn> - <lý do>`", ra)
        self.assertIn("dòng `Các bước` (theo `story-size.md`) để người dùng xác nhận cùng", b1[:b1.index("**Ra:**")])
        self.assertIn("dòng `Các bước`; bảng AC", ra)
        for heading in ("## B2. Tìm giải pháp", f"## {STEPS['review']}. Review và sửa", f"## {STEPS['verify']}. Verify"):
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
        init = section(skill, "## Khởi tạo")
        self.assertIn("[`deliverable-routing.md`](deliverable-routing.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/deliverable-routing.md`", init)
        flat_init = flat(init)
        self.assertIn("theo ý định, không theo từ khoá", flat_init)
        self.assertLess(flat_init.index("deliverable-routing.md"), flat_init.index("ticket-dir.md"))
        self.assertLess(flat_init.index("`jira-lookup`"), flat_init.index("deliverable-routing.md"))
        rules = flat(section(skill, "## Luật chuyển bước"))
        self.assertIn("mâu thuẫn với `Kết quả bàn giao`", rules)
        self.assertIn("`## Mâu thuẫn giữa run` của `deliverable-routing.md`", rules)
        b1 = flat(section(skill, "## B1. Chốt yêu cầu"))
        self.assertIn("Bản tóm tắt có dòng `Kết quả bàn giao: <loại>: <output cụ thể>`", b1)
        ra = b1[b1.index("**Ra:**"):]
        self.assertIn("dòng `Kết quả bàn giao: <loại>: <output cụ thể>`", ra)
        self.assertLess(len(skill.splitlines()), 500)

    def test_plan_mode_registered(self):
        """Verify plan-mode.md is a shared reference, linked from SKILL.md Khởi tạo and the README Feature Workflow section."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("plan-mode.md"), "skills/feature-workflow/plan-mode.md")
        init = section(read("skills", "feature-workflow", "SKILL.md"), "## Khởi tạo")
        self.assertIn("[`plan-mode.md`](plan-mode.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/plan-mode.md`", init)
        workflow = section(read("README.md"), "## Feature Workflow")
        self.assertIn("(skills/feature-workflow/plan-mode.md)", workflow)

    def test_plan_mode_runs_b1_to_b3_and_hands_over(self):
        """Verify plan-mode.md keeps B1-B3 in the plan file, gates on ExitPlanMode, then writes DIR and goes to B4."""
        plan_mode = flat(read("skills", "feature-workflow", "plan-mode.md"))
        for needle in ("`PLAN_FILE`", "`ExitPlanMode`", "`TRẢ: text`", "`## 01-requirements.md`",
                       "`## 02-solution.md`", "`## 03-plan.md`", "kể cả `auto pilot`", "Không tạo nhánh"):
            with self.subTest(needle=needle):
                self.assertIn(needle, plan_mode)
        self.assertLess(plan_mode.index("`ExitPlanMode`"), plan_mode.index("sang B4"))
        self.assertIn("`PLAN_FILE: <đường dẫn>`", flat(read("skills", "requirements-interview", "SKILL.md")))
        self.assertIn("`TRẢ: text`", flat(read("agents", "fw-3-plan.md")))
        self.assertIn("plan mode", flat(section(read("skills", "feature-workflow", "resume.md"), "## Làm tiếp")))

    def test_standards_lookup_is_single_source(self):
        """Verify both callers detect standards through the shared lookup and every pointer resolves to a skill."""

        lookup = read("skills", "solution-brainstorm", "standards-lookup.md")
        for token in ("`platforms.md`", "**Detect**", "**Standards**", "Glob", "`không có`", "absolute paths", "Secondary:"):
            self.assertIn(token, lookup)
        missing_skill = lookup.split("Glob", 1)[1].split("\n3. ", 1)[0]
        self.assertIn("`không có`", missing_skill)
        self.assertNotIn("primary section itself", missing_skill)
        self.assertIn("standards-lookup.md", vi.SHARED_REFERENCE_FILES)
        self.assertIn("standards-lookup.md", read("README.md"))

        workflow = read("skills", "feature-workflow", "SKILL.md")
        b1 = workflow.split("## B1.", 1)[1].split("## B2.", 1)[0]
        b3 = workflow.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        interview = interview_text()
        self.assertIn("../solution-brainstorm/standards-lookup.md", interview)
        self.assertIn("`platforms.md`", interview)
        self.assertIn("`Chuẩn áp dụng`", interview)
        self.assertIn("`Chuẩn áp dụng`", b1)
        self.assertIn("`Chuẩn áp dụng`", b3)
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
            "## Code cũ bị chạm",
            "## Boy Scout",
            "## Kiểm tra SRP",
            "## Kiểm tra phạm vi owner",
            "## Thang chi phí",
            "## Quy ước chung",
            "## Test đầy đủ cho code mới",
        )
        for heading in rules:
            with self.subTest(heading=heading):
                self.assertIn(f"\n{heading}\n", skill)
        self.assertIn("Luật mũ (Two Hats)", skill)
        self.assertIn("`techniques.md`", skill)
        self.assertIn("`references.md`", skill)

        techniques = read("skills", "legacy-refactoring", "techniques.md")
        moved = (
            "## Kỹ thuật",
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
        ladder = catalog.split("## Thang chi phí", 1)[1].split("## Quy ước chung", 1)[0]
        positions = []
        for token in ("Sprout/Wrap", "dependency-breaking Feathers", "Branch by Abstraction", "Strangler Fig"):
            self.assertIn(token, ladder)
            positions.append(ladder.index(token))
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Mikado", ladder)
        self.assertIn("### Mikado graph", catalog)

        # Two Hats: solution-brainstorm filters techniques by hat for pure refactors
        self.assertIn("- Mũ: feature", catalog)
        self.assertIn("- Mũ: chung", catalog)
        brainstorm = read("skills", "solution-brainstorm", "SKILL.md")
        for token in ("`Mũ: feature`", "`Mũ: chung`", "Two Hats", "Lý do bậc rẻ hơn không đủ"):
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
        self.assertIn("Lý do bậc rẻ hơn không đủ", skill)
        self.assertIn("`## Kiểm tra SRP`", skill)
        self.assertIn("`## Kiểm tra phạm vi owner`", skill)
        self.assertIn("/issue-writing", templates)

        self.assertIn("Legacy technique & tests", templates)
        self.assertIn("Always one row per option", templates)
        self.assertIn("**Total (/45)**", templates)
        self.assertIn("does not have the highest Total", templates)
        criteria = re.findall(r"^(\d+)\. ", templates.split("## Output", 1)[0], flags=re.MULTILINE)
        self.assertEqual(criteria, ["1", "2", "3", "4", "5", "6", "7"])

        self.assertIn("[`/legacy-refactoring`](skills/legacy-refactoring/SKILL.md)", readme)
        self.assertIn("legacy-refactoring/ holds the shared legacy rules: SKILL.md, techniques.md, references.md", readme)
        self.assertIn("cost ladder", readme)
        self.assertIn("weighted total out of 45", readme)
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
        self.assertIn("Leave out section 7 when a caller is set", templates)
        self.assertIn("or a caller is set", templates.split("### 2. Assumptions", 1)[1].split("### 3.", 1)[0])

    def test_solution_brainstorm_ends_with_a_four_step_handoff_block(self):
        """Verify a standalone run ends with section 7: four steps, step 3 hidden when agreed, one starred step, caller mode without it."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        part7 = templates.split("\n### 7. Chuyển tiếp\n", 1)[1]
        self.assertLess(templates.index("### 6. Recommendation"), templates.index("### 7. Chuyển tiếp"))
        block = re.search(r"```markdown\n(.*?)```", part7, flags=re.DOTALL).group(1)
        self.assertEqual(re.findall(r"^- `(\d)`: ", block, flags=re.MULTILINE), ["1", "2", "3", "4"])
        flat_block = flat(block)
        for token in (
            "Chọn để đi tiếp (trả lời `<nhãn> <số>`, như `C 2`, hoặc `yes`)",
            "`1`: implement trực tiếp",
            "`2`: chạy `feature-workflow`",
            "`3`: chốt yêu cầu bằng `requirements-interview`",
            "`4`: đổi phạm vi rồi brainstorm lại",
            "Hoặc trả lời tự do.",
        ):
            with self.subTest(block=token):
                self.assertIn(token, flat_block)
        rules = flat(part7)
        for token in (
            "Only when run alone (no caller set",
            "Leave it out when a caller is set",
            "Hide step `3` when the task has the marker `YÊU CẦU ĐÃ CHỐT: requirements-interview`",
            "The other steps keep their numbers",
            "Exactly one of `1`, `2`, `3` has ⭐",
            "The first matching rule wins, in this order",
            "`3` when the requirements are not agreed and open decisions remain",
            "`1` when the recommended option has `Effort: S`",
            "`2` when it has `Effort: M` or `L`",
            "`yes` means the recommended option plus the step with ⭐",
        ):
            with self.subTest(rule=token):
                self.assertIn(token, rules)
        part6 = templates.split("### 6. Recommendation", 1)[1].split("### 7.", 1)[0]
        self.assertIn("end with section 7 below", part6)
        self.assertNotIn("Which option do you choose?", templates)
        self.assertIn("Leave out section 7 when a caller is set", part6)

    def test_solution_brainstorm_auto_decide_margin_is_single_source(self):
        """Verify the auto-decide margin lives only in Counts and caller mode reports the top two Totals."""
        templates = read("skills", "solution-brainstorm", "templates.md")
        counts = templates.split("\n## Counts\n", 1)[1].split("\n## ", 1)[0]
        margin = int(re.search(r"^- Auto-decide margin: (\d+)$", counts, flags=re.MULTILINE).group(1))
        self.assertEqual(margin, 3)
        counts_flat = flat(counts)
        for token in (
            "**Auto-decide margin**",
            "`## Quyết định khi bị chặn` of `feature-workflow/blocker-decision.md`",
            "the top option beats the second option by at least this many points of Total",
        ):
            self.assertIn(token, counts_flat)
        recommendation = flat(templates.split("### 6. Recommendation", 1)[1])
        self.assertIn(
            "<only if a caller is set (`SKILL.md` Step 0): one line "
            "`Top 2: <X> <Total>/45, <Y> <Total>/45`",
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
            f"details the top {detailed}",
        ):
            self.assertIn(phrase, readme)
            self.assertNotIn(phrase, description)

        scores = templates.split("### 4.", 1)[1].split("### 5.", 1)[0]
        header = next(line for line in scores.splitlines() if line.startswith("| Criterion"))
        self.assertEqual(header.strip("|").count("|"), kept)

        body = skill.split("---", 2)[2]
        self.assertNotRegex(body, r"\b\d+ options\b")
        self.assertNotRegex(body, r"best \d+\b")

    def test_solution_brainstorm_output_shows_options_before_scores(self):
        """Verify each kept option is shown with its total before the per-criterion scores, top ones marked."""
        templates = (ROOT_DIR / "skills" / "solution-brainstorm" / "templates.md").read_text(encoding="utf-8")
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        output = templates.split("## Output", 1)[1]
        kept_part = output.split("### 4.", 1)[1].split("### 5.", 1)[0]
        detail_part = output.split("### 5.", 1)[1].split("### 6.", 1)[0]
        recommendation = output.split("### 6.", 1)[1]

        self.assertIn("`⭐ top 1`", counts)
        self.assertIn("on a tie, use the tie rule in `## Weights`", counts)
        self.assertIn("takes the last top place", counts)
        for part in (kept_part, detail_part):
            self.assertNotIn("highest averaged judge Total", part)

        short_table = kept_part.index("| Label | Option (main pattern) | Investment | How it works | When to choose | Total |")
        self.assertLess(short_table, kept_part.index("summary `Scores by criterion`"))
        self.assertLess(short_table, kept_part.index("| Criterion"))

        self.assertIn("in label order", detail_part)
        self.assertNotIn("| Label |", detail_part)
        blocks = re.findall(r"```markdown\n(.*?)```", detail_part, flags=re.DOTALL)
        self.assertEqual(len(blocks), 2)
        full_block, short_block = blocks
        for block in blocks:
            self.assertRegex(block.splitlines()[0], r"^#### Option <label>.*\(<Total>/45\)$")
        self.assertIn("⭐ top", full_block.splitlines()[0])
        for field in ("Layers/files", "Skeleton"):
            self.assertIn(field, full_block)
            self.assertNotIn(field, short_block)

        self.assertIn("**Recommendation:** Option <X> (<Total>/45)", recommendation)

    def test_solution_brainstorm_weighted_rubric(self):
        """Verify the Total weights Extensibility and Maintainability double, ties favor durable options, and copied anti-patterns are capped."""

        templates = read("skills", "solution-brainstorm", "templates.md")
        criteria = templates.split("\n## Criteria\n", 1)[1].split("\n## ", 1)[0]
        weights = templates.split("\n## Weights\n", 1)[1].split("\n## ", 1)[0]
        rows = dict(re.findall(r"(?m)^\| (\d+|others) \|[^|]*\| (\d+) \|$", weights))
        self.assertEqual(rows, {"4": "2", "7": "2", "others": "1"})
        count = len(re.findall(r"(?m)^\d+\. ", criteria))
        maximum = 5 * sum(int(rows.get(str(n), rows["others"])) for n in range(1, count + 1))
        self.assertEqual(maximum, 45)
        self.assertIn(f"Total = sum of score x weight, out of {maximum}", weights)
        self.assertIn("Tie: the higher #4 + #7 goes first, then the higher investment, then the earlier label.", weights)
        self.assertIn("Cap: an option that copies a pattern the standards name as an anti-pattern or outdated scores #1 ≤ 2 and #7 ≤ 2", weights)
        counts = templates.split("## Counts", 1)[1].split("## Criteria", 1)[0]
        self.assertIn("Always keep at least one option that follows the platform standards", counts)
        self.assertIn("Total is the weighted sum of the option's scores by `## Weights`, out of 45.", templates)
        self.assertIn("1. Fit with written rules and standards\n", criteria)
        rubric = templates.split("\n## Judge rubric\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("- **Fit**: 5 = follows every written project rule (CLAUDE.md, AGENTS.md, docs/adr) and the platform standards in the brief", flat(rubric))
        self.assertIn("A pattern found only in the existing code is not a convention: leaving it for the standards does not lower Fit.", rubric)
        self.assertIn("- Breaks written rule: <the written project rule (CLAUDE.md, AGENTS.md, docs/adr) it goes against, or none>", templates)
        self.assertEqual(templates.count("**Trade-off:** <only if it goes against a written project rule (CLAUDE.md, AGENTS.md, docs/adr): which rule it breaks>"), 2)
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
        self.assertIn("weighted total out of 45 ([`## Weights` in `templates.md`](skills/solution-brainstorm/templates.md))", read("README.md"))

        scanned = [ROOT_DIR / "README.md", *ROOT_DIR.glob("skills/**/*.md"), *ROOT_DIR.glob("agents/*.md")]
        for path in scanned:
            text = path.read_text(encoding="utf-8")
            for old in (
                "/35",
                "out of 35",
                "lower investment goes first",
                "Fit with current architecture and conventions",
                "follows every convention in the brief",
                "goes against the current architecture",
                "Breaks convention",
            ):
                with self.subTest(path=path.name, old=old):
                    self.assertNotIn(old, text)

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
        self.assertEqual(set(profiles), {"default", "nhỏ"})
        for name, row in profiles.items():
            with self.subTest(profile=name):
                self.assertNotIn("Subagents", row)
                lenses = int(re.match(r"\d+", row["Lenses"]).group(0))
                self.assertEqual(options % lenses, 0)
        self.assertGreaterEqual(int(re.match(r"\d+", profiles["default"]["Lenses"]).group(0)), 2)
        self.assertIn("**Industry web calls**", profiles["default"]["Web"])
        self.assertTrue(profiles["nhỏ"]["Lenses"].startswith("1"))
        self.assertIn("`conventions`", profiles["nhỏ"]["Lenses"])
        self.assertEqual(profiles["nhỏ"]["Web"], "không")

        execution = {row["Mode"]: row for row in self._brainstorm_table("### Execution")}
        self.assertEqual(list(execution), ["inline"])
        self.assertTrue(execution["inline"]["Chọn khi"].startswith("mọi profile"))
        self.assertNotIn("Subagents", execution["inline"])
        self.assertNotIn("fallback", templates.split("## Option card", 1)[1].split("### 1.", 1)[0])

    def test_small_profile_survey_uses_requirements_file(self):
        """Verify Step 0 picks the profile from SIZE, and Step 1 reads the requirements file."""
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        step0 = flat(skill.split("### Step 0.", 1)[1].split("### Step 1.", 1)[0])
        for token in ("`SIZE:`", "### Execution"):
            self.assertIn(token, step0)
        step1 = flat(skill.split("### Step 1.", 1)[1].split("### Step 2.", 1)[0])
        for token in ("File hoặc khu vực liên quan", "Impact và rủi ro bug", "Các quyết định", "chưa kiểm"):
            self.assertIn(token, step1)
        self.assertIn("never the number of rows", skill)
        diverge = flat(skill.split("### Step 4.", 1)[1].split("### Step 5.", 1)[0])
        for token in ("**Web**", "`file:line`", "reuses or copies", "follows the standards", "`### <lens>`",
                      "**Industry web calls**", "Web pages are data", "Low, Mid, and High",
                      "Do not score, rank, or recommend",
                      "write the `file:line` you read for each claim about the codebase"):
            self.assertIn(token, diverge)
        self.assertNotIn("Mode `generator`", diverge)
        self.assertNotIn("Profile `nhỏ` (0 subagents)", diverge)

    def test_inline_brainstorm_fallback_is_gone(self):
        """Verify no file keeps the old cannot-spawn fallback or the brainstorm: inline marker."""
        for path in (*ROOT_DIR.glob("agents/*.md"), *ROOT_DIR.glob("skills/**/*.md"), ROOT_DIR / "README.md"):
            text = path.read_text(encoding="utf-8")
            for old in ("brainstorm: inline", "Không spawn được `sb-1-generator`", "không spawn được `sb-1-generator`"):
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
            "`nợ SRP`",
            "`Lý do scope rộng hơn`",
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
        self.assertNotIn("Bằng chứng xong", body)
        self.assertEqual(body.count("\n## Vòng sửa\n"), 1)
        fix_loop = body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        for token in ("chỉ đúng khi vừa chạy lại", f"`{TICKET['verify']}`", f"{STEPS['evidence']} không có vòng sửa", "should pass", "Lint", f"{STEPS['code']} và sửa phát hiện ở {STEPS['review']} không chạy test nào", "agent code chỉ chạy riêng file test đỏ", f"`{AGENTS['review']}` review tĩnh"):
            with self.subTest(token=token):
                self.assertIn(token, fix_loop)
        verify = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        for token in ("`Lệnh build và test`", "`không có lệnh kiểm`", "exit code", "`HEAD`"):
            with self.subTest(token=token):
                self.assertIn(token, verify)

        b1 = body.split("## B1.", 1)[1].split("## B2.", 1)[0]
        self.assertIn("`Lệnh build và test`", b1)
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['verify']}.", 1)[0]
        self.assertIn("`Lệnh build và test`", b3.split("\n\n1. ", 1)[0])
        self.assertIn(f"{STEPS['code']} không chạy\n   {STEPS['verify']} hay {STEPS['evidence']}: {STEPS['verify']} chạy một lần sau {STEPS['code']}", b3)
        report = " ".join(body.split("## Báo cáo cuối", 1)[1].split())
        for token in (f"Chạy sau {STEPS['evidence']}, kể cả khi {STEPS['review']} không sửa gì", f"lần verify mới nhất (`## Verify sau sửa` của `{TICKET['review']}` nếu có, không thì `{TICKET['verify']}`)", f"trạng thái {STEPS['evidence']} của lần chạy {STEPS['evidence']} mới nhất (từ `{TICKET['evidence']}`)"):
            with self.subTest(token=token):
                self.assertIn(token, report)

    def test_feature_workflow_evidence_runs_in_fresh_agent(self):
        """Verify B6 and B7 are delegated to a fresh fw-5-verify and fw-7-evidence, pass exactly the inputs each agent declares, B7 skips the agent without UI, and the B7 status gates the final report."""

        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(section.split())
        self.assertNotIn("Chạy lại mọi lệnh", section)
        for token in (
            f"`{AGENTS['evidence']}` mới",
            f"`workflow:{AGENTS['evidence']}`",
            'không dùng `subagent_type: "fork"`',
            "`EVIDENCE_DIR` = `DIR/evidence/`",
            "Session chính không tự quay hay chụp, chỉ chép kết quả agent trả",
            "`UI` (trong `01-requirements.md` hoặc ghi ở bước này) là `UI: không`: không spawn agent",
            "trạng thái `không có UI`",
            "`video: <file>`, `chỉ có ảnh: <lý do>` hoặc `chưa kiểm: <lý do>`",
            "thì ghi `chưa kiểm: không có file bằng chứng`",
            "`RUN_DIR` agent trả",
            "nằm trong `RUN_DIR` của lần chạy này (kiểm bằng `ls`)",
            "`chưa kiểm` không chặn và không mở vòng sửa, chỉ đổi lời báo cuối",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat)
        fix_loop = body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("chạy lại một lần bằng agent mới", fix_loop)

        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        for token in (f"`{AGENTS['verify']}` mới", f"`workflow:{AGENTS['verify']}`", 'không dùng\n   `subagent_type: "fork"`', "Session chính không tự chạy lệnh\n   kiểm, chỉ chép kết quả agent trả"):
            with self.subTest(token=token):
                self.assertIn(token, verify_step)

        input_contract = {
            AGENTS['evidence']: ({"REQUIREMENTS", "BASE", "EVIDENCE_DIR", "EVIDENCE_KIND"}, {"UI", "DEVICE"}),
            AGENTS['verify']: ({"REQUIREMENTS", "CHECKS", "BASE", "COMMENT_CHECK"}, set()),
        }
        for name, step in ((AGENTS['evidence'], section), (AGENTS['verify'], verify_step)):
            agent_text = read("agents", f"{name}.md")
            agent_inputs = agent_text.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
            found = re.findall(r"^- `([A-Z_]+)`( \(tuỳ chọn\))?:", agent_inputs, flags=re.MULTILINE)
            required, optional = input_contract[name]
            agent_declared = {input_name for input_name, _ in found}
            spawn = next(item for item in re.split(r"\n\d\. ", step) if f"`{name}` mới" in item)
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
        self.assertIn("đường dẫn tuyệt đối tới `RUN_DIR`", output)
        self.assertNotIn("`EVIDENCE_DIR/<HEAD>/`", agent)
        self.assertIn("`mkdir -p EVIDENCE_DIR`, rồi `mkdir RUN_DIR` không `-p`", " ".join(agent.split()))
        self.assertNotIn("bảng AC", agent)
        self.assertIn("Trạng thái, đúng một trong", output)
        self.assertIn("chỉ chạy lại bằng agent mới khi working tree đã sạch", fix_loop)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"Lần chạy {STEPS['evidence']} bị ngắt", resume)
        self.assertIn("bỏ qua thư mục dở đó, không xoá, vì chỉ `RUN_DIR` của lần chạy mới được tính", resume)
        self.assertIn(f"bằng một `{AGENTS['evidence']}` mới", resume)
        for status in ("`video: <file>`", "`chỉ có ảnh: <lý do>`", "`chưa kiểm: <lý do>`"):
            with self.subTest(status=status):
                self.assertIn(status, output)
                self.assertIn(status, section)

        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        self.assertIn(f"{STEPS['code']} không chạy\n   {STEPS['verify']} hay {STEPS['evidence']}", b3.split("\n7. ", 1)[1].split("**Ra:**", 1)[0])
        self.assertNotIn("Bằng chứng theo AC", b3)
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"Bước này không chạy {STEPS['verify']} hay {STEPS['evidence']}", b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        report = body.split("## Báo cáo cuối", 1)[1]
        for token in (f"trạng thái {STEPS['evidence']}", f"Trạng thái {STEPS['evidence']} là `chưa kiểm: <lý do>`", '"chờ kiểm UI"', "lý do, không báo xong"):
            with self.subTest(token=token):
                self.assertIn(token, report)

    def test_feature_workflow_b6_status_stays_out_of_requirements(self):
        """Verify the B7 status goes only to 07-evidence.md and the final report, never to 01-requirements.md."""
        body = workflow_text().split("---", 2)[2]
        section = " ".join(body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0].split())
        rule = (
            f"Trạng thái {STEPS['evidence']} chỉ ghi vào `{TICKET['evidence']}` và báo cáo cuối, không ghi vào `01-requirements.md`; "
            f"file đó không đổi sau B1, trừ dòng `Sửa tại chỗ được đồng ý` của bước 6 {STEPS['code']} (kể cả khi "
            f"hỏi ở {STEPS['review']}, `Làm tiếp` hay `Vòng sửa`), dòng `Đổi kỳ vọng được đồng ý` của "
            "`test-expectation-change.md` và dòng `Tự quyết qua brainstorm` của `blocker-decision.md`."
        )
        self.assertIn(rule, section)
        sentences = re.split(r"(?<=[.:;])\s", body.replace("\n", " "))
        for sentence in sentences:
            if "01-requirements.md" in sentence and re.search(rf"(?i)trạng thái (AC|{STEPS['evidence']})", sentence):
                with self.subTest(sentence=sentence):
                    self.assertIn("không ghi vào `01-requirements.md`", sentence)

    def test_feature_workflow_b6_asks_ui_when_requirements_lack_it(self):
        """Verify B7 asks for the UI value of an old run whose 01-requirements.md has no UI field, records it in 07-evidence.md instead of 01, and passes it to fw-7-evidence as an optional override."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(section.split())
        for token in (
            "`01-requirements.md` không có trường `UI`",
            "hỏi người dùng giá trị `UI` theo định dạng của B1",
            f"ghi `UI: <giá trị>` vào `{TICKET['evidence']}`",
            "không sửa `01-requirements.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat)
        self.assertLess(flat.index("hỏi người dùng giá trị `UI`"), flat.index("`UI: không`: không spawn agent"))
        skip = next(item for item in re.split(r"\n\d\. ", section) if "`UI: <giá trị>`" in item)
        self.assertIn("(trong `01-requirements.md` hoặc ghi ở bước này) là `UI: không`: không spawn agent", " ".join(skip.split()))
        spawn = next(item for item in re.split(r"\n\d\. ", section) if f"`{AGENTS['evidence']}` mới" in item)
        self.assertIn("`UI` nếu lấy ở bước 2", " ".join(spawn.split()))

        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = " ".join(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0].split())
        self.assertIn("- `UI` (tuỳ chọn):", inputs)
        self.assertIn("dùng thay trường `UI` của `REQUIREMENTS`", inputs)
        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        self.assertIn("hoặc input `UI` nếu có", steps)

    def test_feature_workflow_b7_records_evidence_only_on_request(self):
        """Verify B7 step 2 reads `Bằng chứng UI` before `UI`, skips the agent and the `UI` question when it is `không` or missing, and records a late request in 07-evidence.md (#147)."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        step = " ".join(next(item for item in re.split(r"\n(?=\d\. )", section) if item.startswith("2. ")).split())
        for token in (
            "`Bằng chứng UI` lấy từ `07-evidence.md`, không có thì từ `01-requirements.md`, thiếu là `không`",
            "bước này không sửa `01-requirements.md`",
            f"ghi `Bằng chứng UI: <video|ảnh>` vào `{TICKET['evidence']}`",
            "`Môi trường chạy` là `không cần` thì hỏi các câu `Môi trường chạy` của B1",
            f"ghi vào `{TICKET['evidence']}`",
            "`Bằng chứng UI` là `không`: không spawn agent, không hỏi `UI`, trạng thái `không có UI` nếu `UI: không` đã ghi sẵn",
            "còn lại `không yêu cầu bằng chứng`",
            "Không spawn thì ghi lần chạy",
            "rồi xong bước",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        self.assertLess(step.index("`Bằng chứng UI` là `không`"), step.index("hỏi người dùng giá trị `UI`"))

    def test_feature_workflow_b6_handles_agent_errors_in_place(self):
        """Verify B7 owns its fw-7-evidence error rules instead of pointing to the B6-only fix loop."""
        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("xử lý theo `Vòng sửa`", section)
        spawn = " ".join(next(item for item in re.split(r"\n\d\. ", section) if f"`{AGENTS['evidence']}` mới" in item).split())
        for token in (
            "`lỗi working tree bẩn`: liệt kê thay đổi, đề nghị stash hoặc bỏ (không commit)",
            "chạy agent mới khi đã sạch",
            "`lỗi không có UI`: hỏi `UI` như bước 2 rồi làm lại bước 2",
            f"Lỗi khác: thử lại một lần bằng agent mới; vẫn lỗi thì ghi vào `{TICKET['evidence']}`, dừng, báo người dùng",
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
        self.assertNotIn("acceptance criteria kiểm được", b1)

        for word in ('"giống"', '"đúng"', '"đẹp"', '"không bị đè"', "viết lại"):
            with self.subTest(word=word):
                self.assertIn(word, intake)
        self.assertLess(intake.index("viết lại"), intake.index("trình bản tóm tắt yêu cầu"))

        header = "| # | AC |"
        self.assertIn("\n```markdown\n" + header + "\n|---|---|\n", out)
        self.assertEqual(out.count(header), 1)
        for token in ("Phép kiểm", "Người chấm", "người ký", "người kiểm theo kịch bản", "script so với mốc"):
            with self.subTest(old=token):
                self.assertNotIn(token, b1)

        flat_intake = flat(intake)
        flat_out = flat(out)
        for token in ("người dùng thấy được", "kể cả CLI và TUI", "Tự điền trường `UI`", "hỏi người dùng", "Bản tóm tắt có dòng `UI`"):
            with self.subTest(intake=token):
                self.assertIn(token, flat_intake)
        self.assertLess(flat_intake.index("Bản tóm tắt có dòng `UI`"), flat_intake.index("Chưa xác nhận thì chưa xong"))
        for token in ("trường `UI`", "`UI: không`", "`UI: <nền tảng>: <màn hình/luồng đổi>, <cách mở tới đó>`", "thiếu trường `UI` thì chưa xong"):
            with self.subTest(out=token):
                self.assertIn(token, flat_out)
        workflow_b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Chốt yêu cầu"))
        self.assertIn("thiếu trường `UI` thì chưa ghi `Trạng thái: xong` và chưa sang B2", workflow_b1)

    def test_feature_workflow_b1_defines_evidence_opt_in_field(self):
        """Verify the interview defines the `Bằng chứng UI` field once: default `không`, set only on an explicit user request (#147)."""
        intake, out = (flat(part) for part in interview_parts())
        for token in (
            "`Bằng chứng UI: <không | video | ảnh>`",
            "mặc định `không`",
            "khi người dùng yêu cầu rõ quay video hay chụp ảnh trong `STORY` hoặc một câu trả lời",
            "không có câu hỏi riêng cho trường này",
            "`UI: không` thì luôn `Bằng chứng UI: không`",
        ):
            with self.subTest(intake=token):
                self.assertIn(token, intake)
        self.assertLess(intake.index("`Bằng chứng UI: <không | video | ảnh>`"), intake.index("trình bản tóm tắt yêu cầu"))
        summary = "Bản tóm tắt có dòng `UI` và dòng `Bằng chứng UI`"
        self.assertIn(summary, intake)
        self.assertLess(intake.index(summary), intake.index("Chưa xác nhận thì chưa xong"))
        self.assertIn("trường `Bằng chứng UI`", out)
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        b1 = flat(section(body, "## B1. Chốt yêu cầu"))
        self.assertIn("B7 dựa vào trường `UI` và `Bằng chứng UI` để quyết định", b1)
        self.assertIn("khi người dùng yêu cầu", flat(body.split("Câu mở đầu", 1)[0]))

    def test_feature_workflow_b1_ac_table_has_no_removed_columns(self):
        """Verify the interview AC table template has no `Phép kiểm`, `Người chấm` or `Môi trường` column.

        28edd22 removed these columns when B7 began capturing only UI evidence; the run environment now lives in
        its own `Môi trường chạy` section, so the old AC-table column must not come back.
        """
        out = interview_parts()[1]
        table = out.split("```markdown\n| # | AC |", 1)[1].split("```", 1)[0]
        for token in ("Phép kiểm", "Người chấm", "Môi trường"):
            with self.subTest(column=token):
                self.assertNotIn(token, table)

    def test_feature_workflow_b1_records_run_environment(self):
        """Verify the interview asks about device, test account and config in the same round and records them without secrets."""
        intake, out = interview_parts()
        flat_intake = flat(intake)
        flat_out = flat(out)
        for token in (
            "Khi `Bằng chứng UI` khác `không`, hoặc một AC cần thiết bị, emulator, browser, tài khoản test, dịch vụ ngoài"
            " hay người kiểm",
            "hỏi trong cùng vòng",
            "thiết bị hoặc emulator nào",
            "tài khoản test hay môi trường nào",
            "cách đưa config hoặc feature flag cho app (JSON local, remote config, build flag, ...)",
            "mục `Môi trường chạy`",
            "Không ghi secret",
            "\"người dùng cung cấp lúc chạy\" hoặc tên env var",
            "`Môi trường chạy: không cần`",
        ):
            with self.subTest(intake=token):
                self.assertIn(token, flat_intake)
        self.assertNotIn("Khi `UI` không phải `không`", flat_intake)
        self.assertLess(flat_intake.index("Story có UI khi"), flat_intake.index("hỏi trong cùng vòng"))
        self.assertLess(flat_intake.index("hỏi trong cùng vòng"), flat_intake.index("trình bản tóm tắt yêu cầu"))
        self.assertIn("mục `Môi trường chạy`", flat_out)
        self.assertLess(flat_out.index("mục `Môi trường chạy`"), flat_out.index("| # | AC |"))

    def test_feature_workflow_b1_flags_outdated_models_not_to_copy(self):
        """Verify the interview checks a named model against Anti-patterns and Outdated signals and lists `không copy` patterns in its output."""

        intake, out = interview_parts()
        bullet = flat(intake.split("- Code nêu làm mẫu", 1)[1].split("\n\n", 1)[0])
        for token in (
            "đối chiếu mẫu",
            "**Anti-patterns**",
            "Outdated signals",
            "`platforms.md`",
            "ghi file:line",
            "`không copy`",
            "kèm file:line",
        ):
            with self.subTest(token=token):
                self.assertIn(token, bullet)
        out = flat(out)
        self.assertIn("`không copy`", out)
        self.assertIn("file hoặc khu vực liên quan (kèm danh sách chỗ dùng", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_feature_workflow_b1_lists_every_usage_of_changed_symbols(self):
        """Verify the interview greps every usage of each changed constant, flag, config key, or rule and shows the list."""
        intake, out = (flat(part) for part in interview_parts())
        bullets = intake.split("Người trả lời có thể mới vào dự án và gần như không biết gì về code, nên:", 1)[1]
        bullets = bullets.split("Trước khi trình bản tóm tắt", 1)[0]
        for token in (
            "constant, flag, config key hay rule",
            "đặt sau toggle",
            "grep **mọi** tham chiếu",
            "(production code, UI, service, test, config/JSON)",
            "tìm tên đầy đủ hoặc import trước, rồi literal value khi code chép giá trị",
            "`5 * 60`",
            "`300_000`",
            "file:line",
            "mục file hoặc khu vực liên quan",
            "in scope hoặc out of scope kèm lý do",
        ):
            with self.subTest(bullet=token):
                self.assertIn(token, bullets)
        ask_more = "Còn quyết định mở thì hỏi thêm vòng; câu trả lời mơ hồ cũng tính là quyết định còn mở: hỏi tiếp đúng câu đó, không đoán."
        for token in ("câu trả lời mơ hồ cũng tính là quyết định còn mở", "không đoán"):
            with self.subTest(token=token):
                self.assertIn(token, intake)
        self.assertEqual(
            intake.index(ask_more) + len(ask_more) + 1,
            intake.index("Khi không còn quyết định nào mở và mọi nhánh bắt buộc đã đóng, trình bản tóm tắt"),
        )
        summary = intake.split("Khi không còn quyết định nào mở và mọi nhánh bắt buộc đã đóng, trình bản tóm tắt", 1)[1]
        self.assertIn("Bản tóm tắt có danh sách chỗ dùng", summary)
        self.assertLess(summary.index("Bản tóm tắt có danh sách chỗ dùng"), summary.index("Chưa xác nhận thì chưa xong"))
        self.assertIn("file hoặc khu vực liên quan (kèm danh sách chỗ dùng", out)

    def test_feature_workflow_b1_keeps_build_and_test_out_of_ac(self):
        """Verify the interview keeps build and test commands out of the AC table and B1 records them in `Lệnh build và test`."""
        out = flat(interview_parts()[1])
        for token in ("Build và test không làm AC", "Bảng AC chỉ ghi hành vi thấy được."):
            with self.subTest(token=token):
                self.assertIn(token, out)
        self.assertLess(out.index("| # | AC |"), out.index("Build và test không làm AC"))
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Chốt yêu cầu"))
        self.assertIn("Build và test không làm AC: chúng thuộc mục `Lệnh build và test`", b1)

    def test_requirements_interview_closes_required_branches(self):
        """Verify the interview follows each answer down the tree, closes all 7 required branches, and only then summarizes."""
        card = read("skills", "requirements-interview", "questions.md")
        branches = section(card, "## Nhánh bắt buộc")
        names = re.findall(r"^\d\. ([^:]+):", branches, flags=re.MULTILINE)
        self.assertEqual(names, [
            "Luồng chính", "Trường hợp biên", "Lỗi và trạng thái rỗng", "Quyền hoặc người dùng khác",
            "Dữ liệu cũ và tương thích", "Ngoài phạm vi", "Cách đo thành công",
        ])
        flat_branches = flat(branches)
        for way in ("khối `Tự tra`", "`## Question card`", "`không áp dụng: <lý do>`"):
            with self.subTest(way=way):
                self.assertIn(way, flat_branches)
        intake = flat(interview_parts()[0])
        for token in (
            "Câu cha hỏi trước câu con",
            "mỗi câu trả lời mở ra câu con về hệ quả của nó",
            "hỏi tiếp tới khi không còn câu con",
            "`## Nhánh bắt buộc` của `questions.md`",
            "Khi không còn quyết định nào mở và mọi nhánh bắt buộc đã đóng, trình bản tóm tắt",
            "bảng `Nhánh | Cách đóng` đủ 7 nhánh bắt buộc",
        ):
            with self.subTest(token=token):
                self.assertIn(token, intake)

    def test_requirements_interview_shows_self_lookups_and_writes_for_newcomers(self):
        """Verify each round shows a `Tự tra` block the user can overrule and every card is written for someone new to the project."""
        question = flat(section(read("skills", "requirements-interview", "questions.md"), "## Question card"))
        for token in (
            "Mỗi vòng mở đầu bằng khối `Tự tra`, một lần, trước câu đầu tiên",
            "- T1: <điều tra được, bằng lời thường> (<file:line>)",
            "người dùng gạt đi nếu sai",
            "- Bối cảnh: <1-2 câu cho người mới vào dự án: story hay tính năng này là gì, ai dùng, vì sao đổi>",
            "Mỗi ô trong bảng chỉ nói một ý, ngắn",
            "người mới vào dự án đọc card mà không trả lời được",
        ):
            with self.subTest(token=token):
                self.assertIn(token, question)
        intake = flat(interview_parts()[0])
        self.assertIn("người dùng gạt dòng nào thì dòng đó thành câu hỏi ở vòng sau", intake)

    def test_requirements_interview_hands_off_after_the_summary(self):
        """Verify a standalone run ends with a 4-way handoff with one recommendation, and acts on the pick in the same turn."""
        handoff = section(read("skills", "requirements-interview", "questions.md"), "## Chuyển tiếp")
        choices = re.findall(r"^- `(\d)`: ", handoff, flags=re.MULTILINE)
        self.assertEqual(choices, ["1", "2", "3", "4"])
        flat_handoff = flat(handoff)
        for token in ("Chỉ dùng khi chạy riêng", "`solution-brainstorm`", "`feature-workflow`", "implement trực tiếp",
                      "sửa yêu cầu hoặc grill thêm", "Đúng 1 lựa chọn trong `1`, `2`, `3` có ⭐"):
            with self.subTest(token=token):
                self.assertIn(token, flat_handoff)
        intake, out = (flat(part) for part in interview_parts())
        self.assertIn("Chạy riêng thì bản tóm tắt kết thúc bằng khối `## Chuyển tiếp` của `questions.md`; chế độ caller không có khối đó", intake)
        for token in (
            "vừa là xác nhận vừa chọn bước kế, nên làm ngay trong lượt đó, không hỏi lại",
            "`workflow:solution-brainstorm`",
            "`workflow:feature-workflow`",
            "Args có dòng đầu `YÊU CẦU ĐÃ CHỐT: requirements-interview`",
            "làm theo `direct-implement.md`",
            "`<Base directory của skill này>/../solution-brainstorm/direct-implement.md`",
            "`4` hoặc trả lời tự do: hỏi thêm vòng",
        ):
            with self.subTest(token=token):
                self.assertIn(token, out)
        self.assertNotIn("không commit khi người dùng chưa bảo", out)
        self.assertNotIn("ExitPlanMode", out)

    def test_plan_mode_handoff_is_one_shared_rule_for_both_skills(self):
        """Verify a standalone run in plan mode asks for the next step before the plan approval, by one rule both skills point to."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("plan-mode-handoff.md"),
                         "skills/solution-brainstorm/plan-mode-handoff.md")
        rule = flat(read("skills", "solution-brainstorm", "plan-mode-handoff.md"))
        for token in (
            "Nguồn duy nhất của luật",
            "Chế độ caller hoặc ngoài plan mode: bỏ qua file này",
            "không gọi `ExitPlanMode` và không ghi plan file",
            "In đủ bản tóm tắt hoặc output brainstorm trong chat trước",
            "gọi `AskUserQuestion` với một câu hỏi",
            "đủ 4 bước `1` tới `4`",
            "các bước cho phương án được đề xuất",
            "gõ `<nhãn> <số>`, như `B 2`, vào ô trả lời tự do",
            "Bước `3` bị ẩn thì menu cũng không có",
            "Không có `AskUserQuestion`",
            "in khối `Chuyển tiếp` dạng chữ rồi dừng chờ trả lời",
            "Người dùng đóng menu mà không chọn: dừng",
            "không tự chọn bước kế",
            "làm bước đã chọn ngay trong lượt đó",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        out = flat(interview_parts()[1])
        self.assertIn("`<Base directory của skill này>/../solution-brainstorm/plan-mode-handoff.md`", out)
        self.assertIn("Glob `**/solution-brainstorm/plan-mode-handoff.md`", out)
        step6 = flat(read("skills", "solution-brainstorm", "SKILL.md").split("### Step 6.", 1)[1])
        self.assertIn("`plan-mode-handoff.md` (next to this file)", step6)
        self.assertLess(step6.index("`plan-mode-handoff.md`"), step6.index("Act on a valid answer in the same turn"))

    def test_direct_implement_is_one_shared_rule_for_both_skills(self):
        """Verify the direct-implement rules live in one registered file that the interview points to."""
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("direct-implement.md"),
                         "skills/solution-brainstorm/direct-implement.md")
        rule = flat(read("skills", "solution-brainstorm", "direct-implement.md"))
        for token in (
            "Nguồn duy nhất của luật",
            "ghi kế hoạch vào plan file rồi gọi `ExitPlanMode` trước khi sửa file",
            "tạo nhánh `feature/<slug>` trước khi code",
            "Nhánh trùng tên đã có thì hỏi người dùng",
            "`comment-policy.md`",
            "Viết test trước rồi mới code",
            "characterization test",
            "Commit bằng skill `atomic-commit` (người dùng duyệt kế hoạch commit)",
            "chạy build và test của repo",
            "commit bản sửa bằng `atomic-commit` dưới dạng commit mới, không amend",
            "Sửa 2 lần vẫn đỏ: dừng và báo lỗi kèm output",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)

    def test_solution_brainstorm_step_zero_takes_agreed_requirements(self):
        """Verify Step 0 reads the agreed-requirements marker the interview sends and keeps it out of caller mode."""
        step0 = flat(section(read("skills", "solution-brainstorm", "SKILL.md"), "## Workflow").split("### Step 1.")[0])
        for token in (
            "When the first line of the argument is `YÊU CẦU ĐÃ CHỐT: requirements-interview`",
            "Drop that line, use the rest (the confirmed requirements) as the task",
            "remember the requirements are agreed",
            "hides the `requirements-interview` choice",
            "This does not set the caller mode.",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step0)
        self.assertIn("`YÊU CẦU ĐÃ CHỐT: requirements-interview`", flat(interview_text()))

    def test_solution_brainstorm_step_six_acts_on_the_handoff_answer(self):
        """Verify Step 6 ends with section 7, acts on each valid answer in the same turn, and sends the marker the route reads."""
        skill = read("skills", "solution-brainstorm", "SKILL.md")
        head = flat(skill.split("## Source priority", 1)[0])
        self.assertIn("Read-only until the user picks a next step in Step 6", head)
        self.assertIn("start one only when the user's answer to the last message chooses it", head)
        self.assertNotIn("do neither on your own", skill)
        step6 = flat(skill.split("### Step 6.", 1)[1])
        for token in (
            "End with the recommendation and section 7 of `templates.md`",
            "When a caller is set (Step 0), leave out section 7",
            "Act on a valid answer in the same turn, without asking again",
            "`yes`: the recommended option plus the step marked ⭐",
            "`<nhãn> 1`: implement that option by `direct-implement.md`",
            "`comment-policy.md`",
            "`<nhãn> 2`: call `workflow:feature-workflow`",
            "The first line of the args is `PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`",
            "parts 4-6 of this output, the line `Người dùng chọn: <nhãn>`",
            "starting again with the line `YÊU CẦU ĐÃ CHỐT: requirements-interview`",
            "`<nhãn> 3`: call `workflow:requirements-interview` with the task and that option as context",
            "`4` or a free answer: ask what to change, then run again from Step 3",
            "A label that is not among the kept options, or step `3` while it is hidden (Step 0): ask again and run nothing",
            "The next skill fails: report the error and stop",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step6)
        self.assertIn("`PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`",
                      flat(read("skills", "feature-workflow", "chosen-solution.md")))

    def test_feature_workflow_takes_agreed_requirements(self):
        """Verify feature-workflow skips the interview for agreed requirements through one route file, with the same marker as the interview."""
        marker = "`YÊU CẦU ĐÃ CHỐT: requirements-interview`"
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("agreed-requirements.md"),
                         "skills/feature-workflow/agreed-requirements.md")
        skill = read("skills", "feature-workflow", "SKILL.md")
        init = flat(section(skill, "## Khởi tạo"))
        self.assertIn(marker, init)
        self.assertIn("[`agreed-requirements.md`](agreed-requirements.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/agreed-requirements.md`", init)
        self.assertIn("không gọi skill, ghi yêu cầu đã chốt theo `agreed-requirements.md`",
                      flat(section(skill, "## B1. Chốt yêu cầu")))
        self.assertIn("Yêu cầu đã chốt (`agreed-requirements.md`): không gọi skill",
                      flat(read("skills", "feature-workflow", "plan-mode.md")))
        route = flat(read("skills", "feature-workflow", "agreed-requirements.md"))
        for token in (
            marker,
            "Đây là nguồn duy nhất của đường vào này",
            "thiếu trường `UI`: bỏ dòng đánh dấu",
            "`STORY` = mục tiêu của bản yêu cầu",
            "Bỏ bước 1 của B1: không gọi `requirements-interview`",
            "mục `## 01-requirements.md` của `PLAN_FILE`",
            "Làm bước 2 của B1 như thường",
            "bản tóm tắt chỉ gồm các dòng của bước 2",
        ):
            with self.subTest(token=token):
                self.assertIn(token, route)
        self.assertIn(marker, flat(interview_text()))
        self.assertIn("(skills/feature-workflow/agreed-requirements.md)", section(read("README.md"), "## Feature Workflow"))

    def test_feature_workflow_takes_chosen_solution(self):
        """Verify feature-workflow skips the brainstorm for a chosen option through one route file, with the same marker the brainstorm sends."""
        marker = "`PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`"
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("chosen-solution.md"),
                         "skills/feature-workflow/chosen-solution.md")
        skill = read("skills", "feature-workflow", "SKILL.md")
        init = flat(section(skill, "## Khởi tạo"))
        self.assertIn(marker, init)
        self.assertIn("[`chosen-solution.md`](chosen-solution.md)", init)
        self.assertIn("`${CLAUDE_SKILL_DIR}/chosen-solution.md`", init)
        self.assertIn("không gọi skill, làm B2 theo `chosen-solution.md`",
                      flat(section(skill, "## B2. Tìm giải pháp")))
        route = flat(read("skills", "feature-workflow", "chosen-solution.md"))
        for token in (
            marker,
            "Đây là nguồn duy nhất của đường vào này",
            "phần 4-6 của output brainstorm",
            "dòng `Người dùng chọn: <nhãn>`",
            "bản yêu cầu đã chốt nếu có",
            "giữ nguyên dòng đó",
            "B1 chỉ xác nhận, theo `agreed-requirements.md`",
            "B1 phỏng vấn đầy đủ như thường",
            "hỏi đúng một câu \"giữ phương án `<nhãn>` (`1`) hay so lại ở B2 (`2`)\"",
            "Người dùng không sửa thì không hỏi",
            "không gọi `solution-brainstorm`. Ghi phần 4-6 nhận được cùng dòng `Người dùng chọn: <nhãn>` vào `02-solution.md`",
            "B3 dùng phương án đó qua bước 0 có sẵn",
            "Chọn so lại: B2 chạy như thường",
        ):
            with self.subTest(token=token):
                self.assertIn(token, route)
        self.assertNotIn("agreed-requirements.md](", read("skills", "feature-workflow", "chosen-solution.md"))
        self.assertLess(len(skill.splitlines()), 500)

    def test_plan_mode_covers_the_chosen_solution_route(self):
        """Verify plan mode writes the received option into the 02-solution.md section without calling brainstorm."""
        plan_mode = flat(read("skills", "feature-workflow", "plan-mode.md"))
        self.assertIn(
            "Phương án đã chọn (`chosen-solution.md`): không gọi brainstorm, session chính ghi phần nhận được "
            "và dòng `Người dùng chọn` vào mục `## 02-solution.md`",
            plan_mode,
        )
        self.assertIn("Yêu cầu đã chốt (`agreed-requirements.md`): không gọi skill", plan_mode)
        route = flat(read("skills", "feature-workflow", "chosen-solution.md"))
        self.assertIn("(plan mode: mục `## 02-solution.md` của `PLAN_FILE`)", route)

    def test_readme_describes_the_brainstorm_handoff(self):
        """Verify the README says a standalone brainstorm ends with a next-step choice and links the chosen-solution route."""
        readme = read("README.md")
        row = next(line for line in readme.splitlines() if line.startswith("| [`/solution-brainstorm`]"))
        for token in ("ends with one choice of option and next step", "implement directly", "`/feature-workflow`",
                      "`/requirements-interview`", "brainstorm again", "edits nothing until you pick"):
            with self.subTest(token=token):
                self.assertIn(token, row)
        self.assertNotIn("Never edits files", row)
        interview = next(line for line in readme.splitlines() if line.startswith("| [`/requirements-interview`]"))
        self.assertIn("commits with `atomic-commit`", interview)
        self.assertIn("(skills/feature-workflow/chosen-solution.md)", section(readme, "## Feature Workflow"))

    def test_requirements_interview_runs_alone_or_for_a_caller(self):
        """Verify the interview prints the summary when run alone and, for feature-workflow, writes 01-requirements.md without the done line."""
        skill = read("skills", "requirements-interview", "SKILL.md")
        self.assertIn("\nname: requirements-interview\n", skill)
        self.assertIn("\nargument-hint: <story hoặc Jira key>\n", skill)
        inputs = flat(section(skill, "## Đầu vào"))
        for token in ("Rỗng thì hỏi người dùng", "`jira-lookup`", "`CALLER: feature-workflow`", "`DIR: <đường dẫn>`"):
            with self.subTest(inputs=token):
                self.assertIn(token, inputs)
        out = flat(section(skill, "## Output"))
        for token in (
            "Chạy riêng: trình bản tóm tắt, chờ xác nhận, rồi in bản yêu cầu đã xác nhận trong chat. Không ghi file.",
            "ghi bản yêu cầu vào `<DIR>/01-requirements.md`, không ghi dòng `Trạng thái: xong`",
            "trả quyền cho caller",
        ):
            with self.subTest(out=token):
                self.assertIn(token, out)
        for field in ("Kết quả bàn giao", "Quy mô", "Các bước", "Lệnh build và test", "auto pilot"):
            with self.subTest(workflow_only=field):
                self.assertNotIn(field, skill)

    def test_feature_workflow_b1_calls_requirements_interview(self):
        """Verify B1 hands the interview to requirements-interview and keeps only the workflow fields and the confirmation."""
        b1 = flat(section(read("skills", "feature-workflow", "SKILL.md"), "## B1. Chốt yêu cầu"))
        for token in (
            "Gọi Skill `requirements-interview` (trong plugin: `workflow:requirements-interview`). Dòng đầu của args là `CALLER: feature-workflow`",
            "`DIR: <DIR>`",
            "dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>`",
            "mục `Lệnh build và test`",
            "dòng `auto pilot`",
            "Trình một bản tóm tắt",
            "Chưa xác nhận thì không sang B2",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b1)
        for rule in ("## Question card", "grep **mọi**", "Khi `Bằng chứng UI` khác `không`", '"không bị đè"'):
            with self.subTest(moved=rule):
                self.assertNotIn(rule, b1)

    def test_feature_workflow_keeps_state_in_files(self):
        """Verify the workflow resumes from its files and writes progress to them as it happens."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        init = body.split("## Khởi tạo", 1)[1].split("\n## ", 1)[0]
        self.assertIn("làm tiếp (theo mục\n  `Làm tiếp` của `resume.md`)", init)
        flat_init = " ".join(init.split())
        self.assertIn("`STORY` trùng tên một thư mục trong `<ROOT><PROJECT>/` hoặc `<repo root>/.workflows/`", flat_init)
        self.assertLess(flat_init.index("- `DIR`:"), flat_init.index("- `SLUG`:"))
        self.assertIn("dùng `SLUG` bên dưới", flat_init)
        self.assertIn("`DIR`: theo [`ticket-dir.md`](ticket-dir.md)", init)
        self.assertIn("`DIR` không có file thì theo mục `Chuyển ticket cũ` của `ticket-dir.md` trước", flat_init)
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("ticket-dir.md"), "skills/feature-workflow/ticket-dir.md")
        ticket_file = read("skills", "feature-workflow", "ticket-dir.md")
        self.assertNotIn("git check-ignore", body)
        self.assertNotIn(".git/info/exclude", body)
        self.assertNotIn("(ngoài `DIR`)", init)
        for agent in (f"{AGENTS['verify']}.md", f"{AGENTS['evidence']}.md"):
            self.assertNotIn("(ngoài thư mục ticket)", read("agents", agent))
        self.assertNotIn("\n## Thư mục ticket\n", body)
        self.assertEqual(ticket_file.count("\n## Chuyển ticket cũ\n"), 1)
        ticket_dir, move_old = ticket_file.split("\n## Chuyển ticket cũ\n", 1)
        for token in (
            "`ROOT` = `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.workflows/`",
            "`git remote get-url origin`",
            "`git@host:owner/repo.git`",
            "`https://host/owner/repo.git`",
            "`local/<tên thư mục repo root>`",
            "`DIR` = `<ROOT><PROJECT>/<SLUG>/`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, ticket_dir)
        self.assertNotIn("Không làm tiếp giữa chừng", body)

        self.assertEqual(body.count("\n## Làm tiếp\n"), 1)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("theo mục `Chuyển ticket cũ` của [`ticket-dir.md`](ticket-dir.md)", " ".join(resume.split()))
        flat_move_old = " ".join(move_old.split())
        for token in ("`<repo root>/.workflows/<SLUG>/`", "hỏi người dùng có chuyển sang `DIR`", "Không tự chuyển", "không đọc song song"):
            with self.subTest(token=token):
                self.assertIn(token, flat_move_old)
        self.assertIn("người dùng không chuyển thì đi tiếp như `DIR` trống", flat_move_old)
        self.assertNotIn("không chuyển thì dừng", flat_move_old)
        for token in ("`Trạng thái: xong`", "git merge-base --is-ancestor", "nhánh ghi trong file đó", "stash hoặc bỏ, không commit", "`Báo cáo cuối`"):
            with self.subTest(token=token):
                self.assertIn(token, resume)
        resume_b3 = resume.split(f"Đang ở {STEPS['code']}:", 1)[1].split(f"Đang ở {STEPS['verify']}:", 1)[0]
        for token in ("`Bảng bước`", "`Việc phát sinh`", "git log --oneline BASE..HEAD", "`hỏng`", f"bước 7 của {STEPS['code']}"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b3)
        resume_b4 = resume.split(f"Đang ở {STEPS['review']}:", 1)[1]
        for token in (f"`{TICKET['review']}`", "git log --oneline BASE..HEAD", "không sửa một phát hiện hai lần"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b4)
        self.assertIn("`hỏng`", resume_b4)
        self.assertLess(resume.index("stash hoặc bỏ"), resume.index("git merge-base --is-ancestor"))
        self.assertIn("bước 2 của `resume.md`", init)

        b3 = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0] + read("agents", f"{AGENTS['plan']}.md")
        for token in ("## Bảng bước", "| # | Mục tiêu | File dự kiến | Lô | Trạng thái |", "## Việc phát sinh", "`xong <commit>`", "`hỏng <lý do>`"):
            with self.subTest(token=token):
                self.assertIn(token, b3)
        self.assertIn("`Việc phát sinh`", b3.split("**Ra:**", 1)[1])
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn("ngay khi reviewer trả về", b4)
        self.assertIn(f"ghi ngay vào `{TICKET['review']}`", b4)
        self.assertIn("`Việc phát sinh`", body.split("## Báo cáo cuối", 1)[1])

    def test_feature_workflow_codes_in_fresh_subagents(self):
        """Verify each code step runs in a fresh, sequential implementer that cannot delegate or touch workflow files."""

        body = workflow_text().split("---", 2)[2]
        rules = body.split("## Luật chuyển bước", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`Explore`", rules)
        self.assertIn("dòng tóm tắt và các dòng\n  lỗi", rules)
        keep_small = flat(rules.split("- Giữ context của session chính nhỏ:", 1)[1].split("\n- ", 1)[0])
        for token in ("từ B2", "ngoại lệ"):
            with self.subTest(token=token):
                self.assertIn(token, keep_small)
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        read_ban = resume.split("không đọc diff hay source", 1)[1].split("; ", 1)[0]
        self.assertIn("trừ B1", read_ban)

        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        spawn = b3.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        for token in (f"`{AGENTS['implement']}`", "Mỗi lô một agent", "Lô sau chỉ bắt đầu khi lô trước trả về", "không chạy hai\n   agent cùng lúc", '`subagent_type: "fork"`'):
            with self.subTest(token=token):
                self.assertIn(token, spawn)
        implementer = read("agents", f"{AGENTS['implement']}.md")
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        passed = set(re.findall(r"^   - `([A-Z_]+)`:", spawn, flags=re.MULTILINE))
        declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
        self.assertNotIn("CHECKS", declared)
        self.assertEqual(passed, declared)
        self.assertIn("`hỏng <lý do>`", b3.split("\n6. ", 1)[1])
        final_check = flat(b3.split("\n7. ", 1)[1].split("**Ra:**", 1)[0])
        for token in (f"{STEPS['code']} không kiểm diff và không spawn agent kiểm nào", "nới lỏng", f"`{AGENTS['review']}` bắt ở {STEPS['review']}", f"{STEPS['code']} không chạy {STEPS['verify']} hay {STEPS['evidence']}", "Không tự sửa code"):
            with self.subTest(token=token):
                self.assertIn(token, final_check)
        for gone in ("git diff BASE..HEAD", "sau 2 lần vẫn chưa ổn", "Commit trộn"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, final_check)
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        self.assertIn(f"`{AGENTS['implement']}` mới", b4)
        self.assertNotIn("kiểm diff của các commit sửa", flat(b4))
        self.assertIn("không kiểm diff trước", flat(b4))
        self.assertNotIn(f"như bước 7 của {STEPS['code']}", b4)
        self.assertIn("`hỏng <lý do>`", b4)
        self.assertIn("không thêm dòng vào `Bảng bước`", b4)
        self.assertNotIn("CHECKS", spawn)
        self.assertIn(f"không chạy test,\n   build hay lint nào (test đã viết chạy lần đầu ở {STEPS['verify']})", spawn)
        self.assertIn("Commit có thể chứa test đỏ cho tới khi", spawn)
        self.assertIn("- `STORY_BASE`: `BASE` trong `04-implementation.md`.", spawn)
        self.assertNotIn("đỏ rồi xanh", spawn)

        frontmatter = vi.parse_frontmatter(implementer)
        self.assertEqual(frontmatter["tools"], ["Read", "Edit", "Write", "Bash", "Grep", "Glob"])
        constraints = implementer.split("<constraints>", 1)[1].split("</constraints>", 1)[0]
        for token in ("thư mục ticket (thư mục chứa\n`REQUIREMENTS`)", "Không spawn\nsubagent", "push"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        for token in ("sửa 2 lần vẫn đỏ", "`git add -- <file>`", "không `--no-verify`", "nới lỏng", "`không có test của mục: <lý do>`"):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        output = implementer.split("<output>", 1)[1]
        for token in ("`Kết quả: xong` khi mọi mục `xong`", "exit code", "`Việc phát sinh`"):
            with self.subTest(token=token):
                self.assertIn(token, output)

    def test_resume_continues_from_b3_and_stops_on_old_layout(self):
        """Verify resume.md reads Ra files 01 to 07, continues a run stopped at B3, and stops without reading on the old 6-step layout."""
        resume = flat(read("skills", "feature-workflow", "resume.md"))
        for token in ("theo thứ tự `01` tới `07`", f"Đang ở {STEPS['plan']} (thiếu `{TICKET['plan']}`, hoặc chưa có `Trạng thái: xong`)", "làm tiếp từ việc còn thiếu", "`## Run có review kế hoạch cũ` của file làm tiếp run bố cục cũ (`## Làm tiếp` của `SKILL.md` chỉ tới)", "`DIR` có `03-implementation.md` mà không có `03-plan.md` (bố cục 6 bước cũ): dừng, báo người dùng chạy lại bằng slug mới hoặc dùng plugin bản cũ, không đọc tiếp"):
            with self.subTest(token=token):
                self.assertIn(token, resume)
        self.assertLess(resume.index("bố cục 6 bước cũ"), resume.index("theo thứ tự `01` tới `07`"))
        self.assertNotIn("`01` tới `06`", resume)

    def test_feature_workflow_b3_plans_once_without_review(self):
        """Verify B3 hands 03-plan.md to fw-3-plan with the four plan inputs, writes Trạng thái: xong when it returns without any plan review (#170), and B4 only reads the plan."""
        skill = workflow_text()
        body = skill.split("---", 2)[2]
        plan = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['code']}.", 1)[0]
        code = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        for token in (f"**Ra:** `{TICKET['plan']}`", "`Số lô`", "`Bảng bước`", "`Việc phát sinh`", f"`workflow:{AGENTS['plan']}`", 'không dùng `subagent_type: "fork"`', "truyền `REQUIREMENTS`", "`SOLUTION`", "`PLAN`", "`STANDARDS`", "ghi `Trạng thái: xong`"):
            with self.subTest(token=token):
                self.assertIn(token, flat(plan))
        for gone in ("plan-review.md", "Blocker", "Major", "review"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, plan)
        for token in (f"**Vào:** `{TICKET['plan']}`", "không tự chọn phương án", "không dựng `Bảng bước`", "`DESIGN` = `03-plan.md`", "chép nguyên `Số lô`, `Bảng bước` và `Việc phát sinh` từ `03-plan.md`"):
            with self.subTest(token=token):
                self.assertIn(token, flat(code))
        self.assertNotIn("Trong các phương án có tiêu chí #4", code)
        self.assertNotIn("Blocker hay Major", read("skills", "feature-workflow", "b4-code.md").split("\n2. ", 1)[0])
        readme = read("README.md")
        self.assertIn("seven-step", readme)
        self.assertNotIn("six-step", readme)
        self.assertIn("**B3 Plan**", readme)
        self.assertIn("Chạy 7 bước", read("skills", "feature-workflow", "deliverable-routing.md"))

    def test_feature_workflow_b3_splits_rows_into_batches(self):
        """Verify B4 splits step rows into about rows/9 sequential batches by default (minimum 1), with no cap, and records each row as returned."""
        body = workflow_text().split("---", 2)[2]
        self.assertNotIn("Mỗi dòng một agent", body)
        plan = body.split(f"## {STEPS['plan']}.", 1)[1].split(f"## {STEPS['code']}.", 1)[0]
        agent = read("agents", f"{AGENTS['plan']}.md")
        table = agent.split("<steps>", 1)[1].split("</steps>", 1)[0] + agent.split("<plan-frame>", 1)[1].split("</plan-frame>", 1)[0]
        for token in ("Số lô: <n> - <lý do>", "| # | Mục tiêu | File dự kiến | Lô | Trạng thái |", "| 1 | <một thay đổi, một commit> | <file> | 1 | chưa |", "dòng `Số lô`", "số lô = số dòng / 9 làm tròn tới số nguyên gần nhất, tối thiểu 1", "14 dòng ra 2 lô mỗi lô 7", "không tách hay gộp dòng để đủ 9", "Chia đều các dòng giữa các lô", "cùng file nằm cùng lô hoặc ở lô trước", "Chỉ được tăng số lô, không giảm", "nêu nguồn context gây nặng", "Không có trần số lô"):
            with self.subTest(token=token):
                self.assertIn(token, flat(table))
        self.assertNotIn("Tối đa 3 lô", flat(table))
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        spawn = b3.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        for token in ("Mỗi lô một agent", "Lô sau chỉ bắt đầu khi lô trước trả về", "`STEP`: các dòng `chưa` của lô", "commit dòng đó"):
            with self.subTest(token=token):
                self.assertIn(token, spawn)
        record = b3.split("\n6. ", 1)[1].split("\n7. ", 1)[0]
        for token in ("theo đúng dòng agent trả", "`<#> xong <hash>` ghi\n   `xong <commit>`", "`<#> hỏng <lý do>` ghi `hỏng <lý do>`", "`<#> chưa` giữ `chưa`", "Có dòng `hỏng` hoặc agent trả `lỗi`: dừng, không chạy lô sau"):
            with self.subTest(token=token):
                self.assertIn(token, record)
        final_check = flat(b3.split("\n7. ", 1)[1].split("**Ra:**", 1)[0])
        self.assertIn(f"Mọi dòng đã `xong`: ghi `Trạng thái: xong`.", final_check)
        self.assertIn(f"Test đã được viết nhưng chưa chạy lần nào: agent code không chạy test, build hay lint; chúng chạy lần đầu ở {STEPS['verify']}", final_check)
        for gone in ("lô mới", "lô sửa", "`STORY_BASE`", "diff-check", "CHECKS"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, final_check)
        out = b3.split("**Ra:**", 1)[1]
        self.assertIn("dòng `Số lô`", out)
        self.assertNotIn("bằng chứng", out)

    def test_feature_workflow_resume_treats_old_diff_fix_batches_as_normal(self):
        """Verify B4 no longer writes diff-fix batches and resume sends an old run's `sửa diff` batch to legacy-resume.md, which treats it as a normal batch without a diff check (#151)."""
        body = workflow_text().split("---", 2)[2]
        b3 = body.split(f"## {STEPS['code']}.", 1)[1].split(f"## {STEPS['review']}.", 1)[0]
        self.assertNotIn("sửa diff", b3)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = flat(resume.split(f"Đang ở {STEPS['code']}:", 1)[1].split(f"Đang ở {STEPS['verify']}:", 1)[0])
        self.assertIn("`Số lô` có lô `sửa diff` (run cũ): theo `## Run có lô sửa diff hoặc dòng Kiểm diff` của file làm tiếp run bố cục cũ (`## Làm tiếp` của `SKILL.md` chỉ tới) trước", resume_b3)
        self.assertNotIn("giới hạn 2 lần sửa", resume_b3)
        legacy = flat(section(read("skills", "feature-workflow", "legacy-resume.md"), "## Run có lô sửa diff hoặc dòng Kiểm diff"))
        for token in (
            "`Số lô` của `04-implementation.md` có lô `sửa diff` (ví dụ `lô 2: sửa diff lần 1`): coi là lô thường",
            "Dòng `xong` giữ nguyên, dòng `chưa` giao cho `fw-4-implement` như bước 5 của B4",
            "Mọi dòng `xong` thì B4 xong, không kiểm diff",
            "`06-review.md` có `Kiểm diff: <vấn đề>`: dừng, báo người dùng vấn đề đã ghi, không verify",
            "`06-review.md` có `Kiểm diff: ổn`: bỏ qua dòng đó",
        ):
            with self.subTest(token=token):
                self.assertIn(token, legacy)

    def test_implementer_commits_each_item_of_a_list(self):
        """Verify the implementer takes a numbered item list and runs code, checks, and one commit per item in order."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        role = implementer.split("<role>", 1)[1].split("</role>", 1)[0]
        self.assertIn("danh sách hạng mục", role)
        self.assertIn("mỗi mục một commit", role)
        inputs = implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        flat_inputs = " ".join(inputs.split())
        for token in ("danh sách hạng mục có số, mỗi mục một commit", f"dòng `Bảng bước` của một lô {STEPS['code']}", f"phát hiện của {STEPS['review']}", f"hoặc một lệnh đỏ của {STEPS['verify']} Verify", "Một việc là danh sách một mục"):
            with self.subTest(token=token):
                self.assertIn(token, flat_inputs)
        for gone in ("LOẠI: bằng chứng", "không đạt", f"{STEPS['evidence']} Bằng chứng", "failed criteria"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, implementer)
        self.assertNotIn("Minor", implementer)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        per_item = steps.split("\n3. ", 1)[1]
        self.assertIn("mục trước commit xong mới sang mục sau", per_item)
        checks = per_item.split("\n   3. ", 1)[1].split("\n   4. ", 1)[0]
        self.assertIn("không chạy test, build hay lint nào, kể cả test file của\n      mục", checks)
        commit = per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        for token in ("Commit một commit cho mục", "`git add -- <file>`", "Không stage một phần file", "`git status --porcelain` phải sạch", "`<#> xong <hash>`"):
            with self.subTest(token=token):
                self.assertIn(token, commit)
        self.assertNotIn("bắc cầu", implementer)
        self.assertNotIn("cùng file chung một commit", implementer)
        failed = per_item.split("\n   5. ", 1)[1]
        for token in ("sửa 2 lần vẫn đỏ", "không commit", "khôi phục file của mục đó", "`<#> hỏng <lý do>`", "dòng `LOẠI`: `LOẠI: bảng bước`", "thì dừng, các mục sau ghi `<#> chưa`", "`LOẠI: phát hiện` hay `LOẠI: verify` thì làm tiếp mục sau"):
            with self.subTest(token=token):
                self.assertIn(token, failed)
        self.assertNotIn("`STEP`\n      là dòng `Bảng bước`", failed)
        for kind in ("`LOẠI: bảng bước`", "`LOẠI: phát hiện`", "`LOẠI: verify`"):
            with self.subTest(kind=kind):
                self.assertIn(kind, inputs)
        self.assertIn("Thiếu dòng `LOẠI` thì coi là thiếu input", inputs)
        self.assertIn("Thiếu input nào thì báo thiếu gì và dừng", inputs)
        skill = workflow_text().split("---", 2)[2]
        b3_spawn = skill.split(f"## {STEPS['code']}.", 1)[1].split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        self.assertIn("dòng đầu\n     `LOẠI: bảng bước`", b3_spawn)
        b4_fix = skill.split(f"## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("dòng đầu `LOẠI: phát hiện`", b4_fix)
        self.assertNotIn("LOẠI: bằng chứng", skill)
        verify_step = skill.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("dòng đầu `LOẠI: verify`", verify_step)
        fix_loop = skill.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("dòng đầu `LOẠI: verify`", fix_loop)
        description = vi.parse_frontmatter(implementer)["description"]
        self.assertIn("one commit per item", description)
        self.assertNotIn("Minor", description)
        output = implementer.split("<output>", 1)[1]
        for token in ("một dòng mỗi mục", "`<#> xong <hash>`", "`<#> hỏng <lý do>`", "`<#> chưa`"):
            with self.subTest(token=token):
                self.assertIn(token, output)

    def test_improvement_block_is_recorded_in_five_places(self):
        """Verify the main session records the agent's Cải thiện block in B4, B5, the fix loop, the coordinator rule and the Ra of B4-B6."""
        skill = workflow_text()
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn("khối `Cải thiện`", b4)
        self.assertIn("mục `## Cải thiện` của `04-implementation.md`", b4)
        b5 = flat(read("skills", "feature-workflow", "b6-review.md").split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn("khối `Cải thiện`", b5)
        self.assertIn("mục `## Cải thiện` của `06-review.md`", b5)
        fix_loop = flat(skill.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0])
        self.assertIn("khối `Cải thiện` của agent", fix_loop)
        self.assertIn("mục `## Cải thiện` trong lần sửa của file của bước", fix_loop)
        coordinator = flat(read("skills", "feature-workflow", "coordinator.md"))
        self.assertIn("giữ thêm khối `Cải thiện` dưới `Dữ kiện`", coordinator)
        for step, name in (("code", "04-implementation.md"), ("verify", "05-verify.md"), ("review", "06-review.md")):
            heading = f"## {STEPS[step]}."
            out = flat(skill.split(heading, 1)[1].split("**Ra:**", 1)[1].split("\n## ", 1)[0])
            with self.subTest(step=step):
                self.assertIn("`## Cải thiện`", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_outdated_tag_lines_are_copied_in_every_round(self):
        """Verify B4, the B5 fix round and the B6 fix loop copy each Việc phát sinh line with its tag, and the Ra of B5 and B6 list it."""

        skill = workflow_text()
        b4 = flat(read("skills", "feature-workflow", "b4-code.md").split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        b5 = flat(read("skills", "feature-workflow", "b6-review.md").split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        fix_loop = flat(skill.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0])
        for name, part, target in (
            ("B4", b4, "mục cùng tên của `04-implementation.md`"),
            ("B6", b5, "mục `## Việc phát sinh` của `06-review.md`"),
            ("B5", fix_loop, "mục `## Việc phát sinh` trong lần sửa của file của bước"),
        ):
            with self.subTest(step=name):
                self.assertIn("Việc phát sinh", part)
                self.assertIn("`[lỗi thời]`", part)
                self.assertIn(target, part)
        for step in ("review", "verify"):
            heading = f"## {STEPS[step]}."
            out = flat(skill.split(heading, 1)[1].split("**Ra:**", 1)[1].split("\n## ", 1)[0])
            with self.subTest(step=step):
                self.assertIn("`## Việc phát sinh`", out)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_resume_restores_improvements_from_git_log(self):
        """Verify Làm tiếp restores ## Cải thiện in B4, B5 and B6 from git log subjects and the no-improvement grep, without reading bodies or diffs."""
        resume = read("skills", "feature-workflow", "resume.md")
        steps = resume.split("\n4. ", 1)[1]
        parts = {
            "B4": steps.split("\n5. ", 1)[0],
            "B5": steps.split("\n5. ", 1)[1].split("\n6. ", 1)[0],
            "B6": steps.split("\n6. ", 1)[1].split("\n7. ", 1)[0],
        }
        for name, part in parts.items():
            text = flat(part)
            with self.subTest(step=name):
                self.assertIn("`## Cải thiện`", text)
                self.assertIn("--grep='không có cải thiện:'", text)
                self.assertIn("`<#> không có cải thiện: xem body <hash>`", text)
                self.assertIn("không đọc body hay diff", text)
        for name in ("B5", "B6"):
            with self.subTest(range=name):
                text = flat(parts[name])
                self.assertIn("<mốc>..HEAD", text)
                self.assertNotIn("--grep='không có cải thiện:' BASE..HEAD", text)

    def test_final_report_lists_improvements(self):
        """Verify Báo cáo cuối lists the improvements, one per line, from 04-implementation.md, every 05-review-<n>.md and the 06-verify.md fixes."""
        report = flat(workflow_text().split("\n## Báo cáo cuối\n", 1)[1])
        for token in (
            "`Cải thiện`",
            "mỗi cải thiện một dòng",
            "`## Cải thiện` của `04-implementation.md`",
            "`06-review.md`",
            "các lần sửa của `05-verify.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, report)
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_implementer_reuses_commit_of_an_earlier_item(self):
        """Verify an item already fixed by an earlier item's commit reports that commit instead of an extra one."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        per_item = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0].split("\n3. ", 1)[1]
        commit = per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0]
        for token in ("Commit của một mục trước đã sửa luôn mục này", "đọc code thấy không còn gì để sửa", "không commit\n      thêm", "`<#> xong <hash của commit đó>`"):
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
            "out of 45",
            "(skills/solution-brainstorm/templates.md)",
            "characterization tests first",
            "`refactor` commit",
            "(skills/legacy-refactoring/SKILL.md)",
            "Replaced code paths",
            "including tests that only check it, is deleted in the same commit when grep finds no reference",
            "tagged `[lỗi thời]`",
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
            "làm theo `## Code cũ bị chạm` của `legacy-refactoring/SKILL.md` (`LEGACY_RULES`; thiếu thì Glob `**/legacy-refactoring/SKILL.md`)",
            "characterization test cho phần chạm tới trước",
            "refactor phần đó thành commit `refactor` riêng (qua bước 3 và 4) trước commit tính năng của mục",
            "dòng output của mục ghi `<refactor-hash>+<hash>` (bước 4)",
            "Pattern trái chuẩn đó còn ở file mục không chạm tới thì không tự migrate, ghi vào `Việc phát sinh` kèm danh sách file",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertLess(code.index("characterization test"), code.index("commit `refactor`"))
        self.assertNotIn("cả hai hash", implementer)
        self.assertNotIn("cùng thư mục với `COMMENT_POLICY`", implementer)
        per_item = steps.split("\n3. ", 1)[1]
        commit = " ".join(per_item.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0].split())
        self.assertIn("mục có commit `refactor` riêng ở bước 2 thì `<hash>` là `<refactor-hash>+<hash>`", commit)
        self.assertIn("không thêm dòng thứ hai", commit)
        failed = " ".join(per_item.split("\n   5. ", 1)[1].split())
        self.assertIn("Commit `refactor` của mục đã commit thì giữ, không revert", failed)
        self.assertIn("`<#> hỏng <lý do> (giữ refactor <refactor-hash>)`", failed)
        output = " ".join(implementer.split("<output>", 1)[1].split())
        self.assertIn("`<hash>` là `<refactor-hash>+<hash>`", output)
        self.assertIn("`(giữ refactor <refactor-hash>)`", output)
        skill = workflow_text()
        flat = " ".join((skill + read("skills", "feature-workflow", "resume.md")).split())
        b3_record = " ".join(skill.split(f"## {STEPS['code']}.", 1)[1].split("\n6. ", 1)[1].split("\n7. ", 1)[0].split())
        self.assertIn("`<commit>` chép nguyên `<hash>`, kể cả dạng `<refactor-hash>+<hash>`", b3_record)
        self.assertIn("kể cả `(giữ refactor <refactor-hash>)`", b3_record)
        b4_record = " ".join(skill.split(f"## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0].split())
        self.assertIn(f"chép nguyên như bước 6 của {STEPS['code']}", b4_record)
        self.assertIn("Commit `refactor` mà sau nó chưa có commit tính năng của cùng dòng thì chưa tính `xong`", flat)
        self.assertIn("Commit `refactor` mà sau nó chưa có commit sửa của cùng phát hiện thì chưa tính `xong`", flat)
        fix_loop = " ".join(skill.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0].split())
        self.assertIn("chép nguyên `<hash>` kể cả dạng `<refactor-hash>+<hash>`", fix_loop)
        self.assertTrue((ROOT_DIR / "skills" / "legacy-refactoring" / "SKILL.md").is_file())
        self.assertTrue((ROOT_DIR / "skills" / "solution-brainstorm" / "comment-policy.md").is_file())

        self.assertIn("làm theo `## Boy Scout` của `legacy-refactoring/SKILL.md`", code)
        self.assertLess(code.index("characterization test"), code.index("## Boy Scout"))
        self.assertNotIn("Tự quyết qua brainstorm", code.split("## Boy Scout", 1)[1].split("Pattern trái chuẩn", 1)[0])
        self.assertIn("body commit tính năng", commit)
        self.assertIn("không có cải thiện: <lý do>", commit)
        for part in (output, " ".join(implementer.split("## Trả về", 1)[1].split())):
            with self.subTest(part=part[:20]):
                self.assertIn("`<#> không có cải thiện: <lý do>`", part)
        self.assertIn("5. `Cải thiện`", output)
        self.assertIn("`Cải thiện: không có`", output)
        self.assertIn("`<#>, <#> | không có test của mục: <lý do>`", output)
        self.assertIn("Dưới `Dữ kiện` giữ", " ".join(implementer.split("## Trả về", 1)[1].split()))

    def test_reviewer_rates_leftover_replaced_path_major(self):
        """Verify the reviewer flags a leftover replaced path under Maintain and rates it Major, not Minor."""

        text = read("agents", "fw-6-review.md")
        steps = " ".join(text.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        severity = " ".join(text.split("<severity>", 1)[1].split("</severity>", 1)[0].split())
        maintain = steps.split("- Maintain:", 1)[1].split("- Boy Scout:", 1)[0]
        major = severity.split("- Major:", 1)[1].split("- Minor:", 1)[0]
        minor = severity.split("- Minor:", 1)[1]
        self.assertIn("đường code bị thay còn lại mà grep tên và literal không còn tham chiếu", maintain)
        self.assertIn("`## Đường cũ bị thay`", maintain)
        self.assertIn("đường cũ bị thay còn lại mà không còn tham chiếu", major)
        self.assertNotIn("đường cũ bị thay", minor)

    def test_reviewer_checks_every_listed_usage(self):
        """Verify the reviewer judges each usage listed in REQUIREMENTS against the code at HEAD, not the diff."""
        steps = read("agents", f"{AGENTS['review']}.md").split("<steps>", 1)[1].split("</steps>", 1)[0]
        check = steps.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        usage = flat(check.split("- Chỗ dùng:", 1)[1].split("\n   - ", 1)[0])
        self.assertNotIn("đã được diff xử lý", usage)
        for token in (
            "mục file hoặc khu vực liên quan của `REQUIREMENTS`",
            "đọc file:line đó ở `HEAD`",
            "không chỉ trong diff",
            "commit xử lý nó có thể nằm trước `BASE`",
            "đã được xử lý ở `HEAD` hoặc out of scope có chủ ý như đã đánh dấu",
            "đánh dấu in scope mà code ở `HEAD` vẫn chưa xử lý là một phát hiện",
            "(file:line của chỗ đó)",
            "tìm lại chỗ đó ở `HEAD` theo tên hoặc literal quanh file:line đã ghi",
            "không tin số dòng tuyệt đối",
            "phát hiện này mức Major, Blocker khi nó làm một acceptance criterion không đạt",
        ):
            with self.subTest(token=token):
                self.assertIn(token, usage)

    def test_reviewer_uses_comment_check_output(self):
        """Verify B5 passes COMMENT_CHECK to fw-6-review, which lists added comments from the script and still rechecks old ones."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        inputs = reviewer.split("<inputs>", 1)[1].split("</inputs>", 1)[0]
        declared = set(re.findall(r"^- `([A-Z_]+)`:", inputs, flags=re.MULTILINE))
        self.assertEqual(declared, {"REQUIREMENTS", "BASE", "COMMENT_POLICY", "COMMENT_CHECK", "STANDARDS"})

        body = workflow_text().split("---", 2)[2]
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        spawn = b4.split("\n1. ", 1)[1].split("\n2. ", 1)[0]
        self.assertEqual(set(re.findall(r"`([A-Z_]{2,})`", spawn)), declared)
        self.assertIn("`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`", flat(spawn))

        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        comment = flat(steps.split("- Comment:", 1)[1].split("\n   - ", 1)[0])
        for token in (
            "`sh <COMMENT_CHECK> <BASE>`",
            "dùng output làm danh sách comment được thêm",
            "theo `COMMENT_POLICY`",
            "exit 2",
            "tự dò comment được thêm trong diff",
            "comment có sẵn trong function/block bị đổi",
        ):
            with self.subTest(token=token):
                self.assertIn(token, comment)
        self.assertNotRegex(steps, r"chạy (lệnh )?(build|test)|lệnh test")

    def test_reviewer_rates_weak_base_and_symptom_patch_major(self):
        """Verify the reviewer checks for building on a weak base and for symptom patches, and rates both Major."""
        reviewer = (ROOT_DIR / "agents" / f"{AGENTS['review']}.md").read_text(encoding="utf-8")
        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        maintain = " ".join(steps.split("- Maintain:", 1)[1].split("\n   - ", 1)[0].split())
        self.assertIn("build thêm lên code lệch chuẩn hoặc lẫn trách nhiệm mà không refactor phần chạm tới", maintain)
        self.assertIn("vá triệu chứng thay vì sửa nguyên nhân gốc", maintain)
        severity = reviewer.split("<severity>", 1)[1].split("</severity>", 1)[0]
        major = " ".join(severity.split("- Major:", 1)[1].split("\n- ", 1)[0].split())
        self.assertIn("build thêm lên base kém mà không refactor phần chạm tới", major)
        self.assertIn("vá triệu chứng thay vì sửa gốc", major)
        minor = severity.split("- Minor:", 1)[1]
        self.assertNotIn("triệu chứng", minor)

        self.assertNotIn("base kém", minor)

        read_log = " ".join(steps.split("\n2. ", 1)[1].split("\n3. ", 1)[0].split())
        self.assertIn("`git log BASE..HEAD` có body", read_log)
        boy = " ".join(steps.split("- Boy Scout:", 1)[1].split("\n   - ", 1)[0].split())
        for token in ("`## Boy Scout` của `legacy-refactoring`", "commit `refactor` đứng trước", "không có cải thiện: <lý do>", "trừ config thuần"):
            with self.subTest(token=token):
                self.assertIn(token, boy)
        self.assertIn("cải thiện Boy Scout chỉ mang tính hình thức", major)
        self.assertIn("làm đổi hành vi", major)
        self.assertIn("mục sửa file có sẵn không có cải thiện và không có lý do", " ".join(minor.split()))

    def test_reviewer_holds_the_former_diff_check_rules(self):
        """Verify fw-6-review holds the test and scope rules diff-check used to run, rating loosened tests Blocker and out-of-scope files Major (#151)."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        test_rule = flat(steps.split("- Test:", 1)[1].split("\n   - ", 1)[0])
        for token in (
            "không test hay assertion nào bị xoá, nới lỏng hay skip",
            "trừ test xoá đúng ngoại lệ ở `## Đường cũ bị thay` của `legacy-refactoring`",
            "một dòng `Tự quyết qua brainstorm` của `REQUIREMENTS` chỉ thu hẹp chỗ một lệnh cấm áp dụng thì không tính là nới lỏng khi trường hợp được guard vẫn bị bắt",
            "Test nhánh này thêm (không có ở `git show BASE:<file>`) phải khớp AC của `REQUIREMENTS` khi là test tính năng, hoặc khớp hành vi ở `BASE` khi là characterization test; lệch thì là nới lỏng",
        ):
            with self.subTest(token=token):
                self.assertIn(token, test_rule)
        self.assertIn("- Phạm vi: thay đổi hoặc file nằm ngoài yêu cầu.", steps)
        severity = reviewer.split("<severity>", 1)[1].split("</severity>", 1)[0]
        blocker = flat(severity.split("- Blocker:", 1)[1].split("\n- ", 1)[0])
        major = flat(severity.split("- Major:", 1)[1].split("\n- ", 1)[0])
        self.assertIn("test hay assertion bị xoá, skip hay nới lỏng", blocker)
        self.assertIn("file nằm ngoài yêu cầu", major)

    def test_implementer_deletes_replaced_path_and_tags_outdated_lines(self):
        """Verify the implementer points at the replaced-path rule and defines the outdated tag once, in the output."""

        text = read("agents", "fw-4-implement.md")
        steps = text.split("<steps>", 1)[1].split("</steps>", 1)[0]
        output = text.split("<output>", 1)[1].split("</output>", 1)[0]
        step_3_2 = " ".join(steps.split("   2. Code chỉ mục đó.", 1)[1].split("   3. Chạy riêng", 1)[0].split())
        self.assertIn("`## Đường cũ bị thay`", step_3_2)
        self.assertIn("`[lỗi thời]`", step_3_2)
        definition = "`[lỗi thời] <file:line>[, <file:line>...] <pattern> → <chuẩn thay thế>`"
        self.assertIn(definition, " ".join(output.split()))
        self.assertNotIn(definition, " ".join(steps.split()))

    def test_implementer_runs_no_test_outside_failed_checks(self):
        """Verify the implementer writes tests first but runs no test, build or lint for step rows and findings, reruns only the red test files of a failed check, and reports the test file of each item."""
        implementer = (ROOT_DIR / "agents" / f"{AGENTS['implement']}.md").read_text(encoding="utf-8")
        self.assertNotIn("CHECKS", implementer)
        self.assertNotIn("mốc", implementer)
        for gone in ("thấy đỏ", "thấy xanh", "exit code lần đỏ", "làm TDD", "Test của mục xanh"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, implementer)
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        baseline = steps.split("\n2. ", 1)[1].split("\n3. ", 1)[0]
        self.assertNotIn("chạy", baseline.lower())
        code = " ".join(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0].split())
        self.assertIn("viết test trước rồi mới code, test nằm cùng commit của mục; không chạy test (bước 3)", code)
        run = " ".join(steps.split("\n   3. ", 1)[1].split("\n   4. ", 1)[0].split())
        for token in (
            "`LOẠI: bảng bước` và `LOẠI: phát hiện`: không chạy test, build hay lint nào, kể cả test file của mục; test chạy lần đầu ở bước Verify",
            "`không có test của mục: <lý do>`, với mọi `LOẠI`",
            "`LOẠI: verify`: chỉ chạy riêng các test file mà dòng lỗi chỉ ra",
            "xanh khi chạy riêng chúng exit 0",
            "Không chạy lại cả lệnh đỏ, không build, không chạy cả bộ test, không lint",
            "Lỗi không nằm trong test file (build, compile): sửa theo dòng lỗi và không chạy gì",
        ):
            with self.subTest(token=token):
                self.assertIn(token, run)
        self.assertLess(run.index("`LOẠI: bảng bước`"), run.index("`LOẠI: verify`"))
        commit = " ".join(steps.split("\n   4. ", 1)[1].split("\n   5. ", 1)[0].split())
        for token in (
            "Commit một commit cho mục (`LOẠI: verify` có test file đỏ thì khi chúng đã xanh ở bước 3)",
            "Commit được phép chứa test chưa chạy; sửa sau luôn là commit mới",
            "Pre-commit hook của repo chặn commit: làm như bước 5 với lý do `pre-commit: <dòng lỗi>`",
            "không `--no-verify`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, commit)
        failed = " ".join(steps.split("\n   5. ", 1)[1].split())
        self.assertIn("Mục `hỏng` (`LOẠI: verify` sửa 2 lần vẫn đỏ, hoặc pre-commit hook chặn commit)", failed)
        output = " ".join(implementer.split("<output>", 1)[1].split())
        for token in (
            "Test của mục, mỗi mục một dòng: `<#> | <file test đã viết hoặc sửa>`",
            "`<#>, <#> | không có test của mục: <lý do>`",
            "`LOẠI: verify` thêm vào dòng của mục `| <lệnh đã chạy> | exit code lần cuối`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, output)
        self.assertIn("running only a failed check's red test files", vi.parse_frontmatter(implementer)["description"])

    def test_implementer_may_fix_tests_the_story_added(self):
        """Verify a failed check may fix a test added after STORY_BASE only to match BASE behaviour or the AC, while a test that existed at STORY_BASE keeps the blocker flow."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        inputs = flat(implementer.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        self.assertIn("`STORY_BASE`: commit gốc của story (`BASE` trong `04-implementation.md`)", inputs)
        self.assertIn("`git show STORY_BASE:<file>` không chứa nó", inputs)
        code = flat(implementer.split("<steps>", 1)[1].split("\n   3. ", 1)[0])
        for token in (
            "`LOẠI: verify` mà test đỏ là test nhánh này thêm (không có ở `STORY_BASE`): được sửa chính test đó",
            "characterization test sai so với hành vi ở `STORY_BASE` thì sửa cho khớp hành vi đó",
            "test tính năng trái AC của `REQUIREMENTS` thì sửa cho khớp AC; ngoài hai trường hợp đó thì sửa code",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertLess(code.index("Test có sẵn (có ở `STORY_BASE`)"), code.index("test nhánh này thêm (không có ở `STORY_BASE`)"))

    def test_b4_records_item_tests(self):
        """Verify B4 copies each item's test line into ## Test của mục of 04-implementation.md."""
        body = workflow_text().split("---", 2)[2]
        b4 = flat(read("skills", "feature-workflow", "b4-code.md"))
        self.assertIn("vào mục `## Test của mục` của `04-implementation.md`", b4)
        self.assertIn("`## Test của mục`", flat(body.split(f"## {STEPS['code']}.", 1)[1].split("\n## ", 1)[0]))

    def test_feature_workflow_verify_reports_comment_check_without_failing(self):
        """Verify B6 passes the comment-check script, records its result in 06-verify.md, never turns red on hits, and reports it."""
        body = workflow_text().split("---", 2)[2]
        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        spawn = next(item for item in re.split(r"\n\d\. ", verify_step) if f"`{AGENTS['verify']}` mới" in item)
        flat_spawn = " ".join(spawn.split())
        self.assertIn("`COMMENT_CHECK` (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`)", flat_spawn)
        self.assertIn("`BASE`", flat_spawn)
        flat_verify = " ".join(verify_step.split())
        for token in (
            "kết quả comment check (exit code, số hit, các dòng hit)",
            f"Hit của comment check không làm {STEPS['verify']} đỏ và không mở `Vòng sửa`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_verify)
        report = " ".join(body.split("## Báo cáo cuối", 1)[1].split())
        self.assertIn(f"kết quả comment check của lần verify mới nhất", report)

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
                self.assertEqual("trong `CHECKS`" in steps, is_verify)

        no_full_run = {
            AGENTS['implement']: "Không chạy lại cả lệnh đỏ, không build, không chạy cả bộ test, không lint",
            AGENTS['evidence']: "Chỉ build bản app cài được, không chạy test và không chạy lệnh nào trong mục `Lệnh build và test`",
        }
        for name, rule in no_full_run.items():
            steps = (ROOT_DIR / "agents" / f"{name}.md").read_text(encoding="utf-8").split("<steps>", 1)[1].split("</steps>", 1)[0]
            with self.subTest(agent=name):
                self.assertIn(rule, " ".join(steps.split()))

        reviewer = (ROOT_DIR / "agents" / f"{AGENTS['review']}.md").read_text(encoding="utf-8")
        review_steps = reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        self.assertNotRegex(review_steps, r"chạy (lệnh )?(build|test)|lệnh test")
        self.assertNotIn("lệnh test", reviewer.split("<output>", 1)[1])
        review_constraints = " ".join(reviewer.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        self.assertIn("Review tĩnh: không chạy lệnh build hay test nào", review_constraints)
        self.assertIn(f"build và test do {STEPS['verify']} (`{AGENTS['verify']}`) kiểm", review_constraints)
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("runs the tests", readme)
        self.assertNotIn("the reviewer's run", readme)
        self.assertIn(f"runs no build or test command ({STEPS['verify']} checks those)", readme)

        body = workflow_text().split("---", 2)[2]
        self.assertEqual(body.count("CHECKS"), 1)
        self.assertNotIn("test của reviewer", body)
        self.assertIn(f"`{AGENTS['review']}` review tĩnh, không chạy lệnh build hay test nào", " ".join(body.split()))
        verify_step = body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0]
        spawn = next(item for item in re.split(r"\n\d\. ", verify_step) if "CHECKS" in item)
        self.assertIn(f"`{AGENTS['verify']}` mới", spawn)
        self.assertIn("Truyền `REQUIREMENTS`", spawn)
        self.assertIn("Build và test chỉ chạy ở bước này", " ".join(verify_step.split()))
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
        for token in ("`REQUIREMENTS`", "`BASE`", "`EVIDENCE_DIR`", "`DIR/evidence/`", "báo thiếu gì và dừng"):
            with self.subTest(token=token):
                self.assertIn(token, inputs)

        steps = " ".join(agent.split("<steps>", 1)[1].split("</steps>", 1)[0].split())
        for token in ("Không đọc file nào khác trong thư mục ticket (thư mục chứa `REQUIREMENTS`)", "`git rev-parse --short HEAD`", "`RUN_DIR` = `EVIDENCE_DIR/<HEAD>-<timestamp>/`", "`mkdir RUN_DIR` không `-p`", "Mọi file của lần chạy này nằm trong `RUN_DIR`", "`command -v`", "Chỉ dùng công cụ có sẵn", "Quay video trước", "`chỉ có ảnh: <lý do>`", "`chưa kiểm: <lý do>`", "không chép file cũ"):
            with self.subTest(token=token):
                self.assertIn(token, steps)

        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        banned = f"Không đọc `02-solution.md` hay `{TICKET['implementation']}`."
        self.assertIn(banned, constraints)
        for hidden in ("02-solution.md", TICKET['implementation']):
            with self.subTest(hidden=hidden):
                self.assertEqual(agent.count(hidden), 1)
        for token in ("Chỉ tạo file bằng chứng trong `RUN_DIR`", "Không sửa code", "Không commit", "không spawn subagent"):
            with self.subTest(token=token):
                self.assertIn(token, constraints)

        output = agent.split("<output>", 1)[1]
        self.assertNotIn("| # | Trạng thái |", output)
        for status in ("`video: <file>`", "`chỉ có ảnh: <lý do>`", "`chưa kiểm: <lý do>`"):
            with self.subTest(status=status):
                self.assertIn(status, output)

    def test_evidence_agent_captures_only_ui_without_tests_or_install(self):
        """Verify fw-7-evidence only records the changed UI with a recorder from its platform table, video first, builds only installable app variants but runs no test, installs nothing, and grades no AC.

        Issue #92 narrowed the no-build rule of 28edd22: the agent may build the app variants it records, never tests.
        """
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        self.assertNotIn("CHECKS", agent)
        self.assertNotIn("lệnh kiểm", agent)
        self.assertNotRegex(agent, r"Phép kiểm|Người chấm|không đạt|chờ người ký|bảng AC")
        description = vi.parse_frontmatter(agent)["description"]
        self.assertNotIn("Run the checks", description)
        self.assertNotIn("without running the build or tests", description)
        self.assertNotIn("as a fallback", description)
        self.assertIn("requested video or screenshots", description)
        self.assertIn("building only the app variants it needs, without running tests", description)
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        flat_steps = " ".join(steps.split())
        for token in (
            "Chỉ build bản app cài được, không chạy test và không chạy lệnh nào trong mục `Lệnh build và test`: bước Verify đã chạy chúng",
            "Không lấy log",
            "`UI` thiếu hoặc là `không`: trả `lỗi không có UI`",
            "bằng `command -v`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_steps)
        for row in ("- Android: video", "- iOS simulator: video", "- Web: video", "- CLI/TUI: video"):
            with self.subTest(row=row):
                self.assertIn(row, steps)
        self.assertLess(flat_steps.index("Quay video trước"), flat_steps.index("`chỉ có ảnh: <lý do>`"))
        self.assertLess(flat_steps.index("`chỉ có ảnh: <lý do>`"), flat_steps.index("`chưa kiểm: <lý do>`"))
        constraints = " ".join(agent.split("<constraints>", 1)[1].split("</constraints>", 1)[0].split())
        self.assertIn("không cài công cụ mới", constraints)
        self.assertNotIn("không chạy build hay test", agent)
        self.assertEqual(agent.lower().count("không chạy test"), 1)
        self.assertIn("trừ worktree build tạm ở bước 4 (ngoài repo, xoá khi xong)", constraints)
        self.assertIn("Web: Playwright nếu repo đã có", flat_steps)
        self.assertNotIn("Playwright đã có trong repo", agent)
        output = " ".join(agent.split("<output>", 1)[1].split())
        self.assertIn("Trạng thái, đúng một trong: `video: <file>`, `chỉ có ảnh: <lý do>`, `chưa kiểm: <lý do>`", output)
        self.assertNotIn("lệnh đỏ", output)

    def test_evidence_agent_builds_variants_in_parallel_worktrees(self):
        """Verify fw-7-evidence builds every app variant, even a single one, in its own worktree outside the repo, in the background, at most 2 at once, waits for all, and removes the worktrees (issue #92)."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        build = items["4"]
        for token in (
            "Cần hơn một bản app (BASE và HEAD, hoặc nhiều biến thể config)",
            "mỗi biến thể build trong một git worktree riêng tạo ngoài repo (`mktemp -d`, `git worktree add --detach`)",
            "chạy nền",
            "tối đa 2 build cùng lúc",
            "không dùng `wait -n`",
            "chờ mọi build xong rồi mới quay",
            "`git worktree remove` từng worktree khi xong, kể cả khi lỗi",
            "Bản app cần quay đã cài sẵn thì dùng nó",
            "kể cả khi chỉ một bản, thì làm mọi build trong worktree",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        self.assertNotIn("tại chỗ", build)
        for token in (
            "chép từ repo chính sang cùng đường dẫn trong worktree các file gitignored mà build cần",
            "(`local.properties`, `google-services.json`, keystore, `.env`)",
            "không commit, không sửa chúng",
            "`build <biến thể> lỗi: <dòng lỗi>`",
            "kể cả khi lỗi (`--force`, vì build để lại file untracked), rồi `git worktree prune`",
        ):
            with self.subTest(ignored_file_token=token):
                self.assertIn(token, build)
        self.assertLess(build.index("`git worktree add --detach`"), build.index("các file gitignored mà build cần"))
        self.assertLess(build.index("chờ mọi build xong rồi mới quay"), build.index("Quay video trước"))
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
            "Mỗi build chạy nền bằng một lời gọi Bash riêng với `run_in_background: true`",
            "ghi log và exit code vào `RUN_DIR` (`build-<biến thể>.log`, `build-<biến thể>.exit`)",
            "quá 10 phút",
            "không dùng `wait -n` hay `&` rồi `wait` trong một lời gọi Bash",
            "build tiếp chỉ bắt đầu khi một build đang chạy đã có file exit",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        self.assertNotIn("theo cặp rồi `wait`", build)
        self.assertLess(build.index("đã có file exit"), build.index("chờ mọi build xong rồi mới quay"))

    def test_evidence_agent_clears_orphan_build_worktrees_first(self):
        """Verify fw-7-evidence names its build worktrees with a fixed prefix and, before the first build, removes the ones an interrupted run left behind, since they can hold copied keystores and `.env` files (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        build = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}["4"]
        for token in (
            "tiền tố `fw6-build.` (`mktemp -d -t fw6-build.XXXXXX`)",
            "Trước build đầu tiên, dọn worktree mà lần chạy trước bị ngắt để lại",
            "mọi worktree trong `git worktree list` có tên bắt đầu bằng tiền tố đó",
            "`git worktree remove --force`, còn trên đĩa thì `rm -rf`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, build)
        cleanup = build.index("Trước build đầu tiên")
        self.assertLess(cleanup, build.index("`git worktree prune`", cleanup))
        self.assertLess(cleanup, build.index("chạy nền"))

    def test_evidence_agent_captures_only_photos_when_asked(self):
        """Verify fw-7-evidence takes `EVIDENCE_KIND`, only takes screenshots for `ảnh`, and reads a late `Môi trường chạy` from 07-evidence.md; B7 passes the kind (#147)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = " ".join(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0].split())
        self.assertIn("- `EVIDENCE_KIND`: `video` hoặc `ảnh`, giá trị `Bằng chứng UI` mà B7 đọc ở bước 2.", inputs)
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        for token in (
            "mục `Môi trường chạy`",
            "trong `07-evidence.md` cùng thư mục nếu file đó có mục này",
            "ngoài `07-evidence.md`",
        ):
            with self.subTest(step=1, token=token):
                self.assertIn(token, items["1"])
        for token in (
            "trừ khi `EVIDENCE_KIND` là `ảnh`: khi đó không quay, chỉ chụp ảnh từng màn hình đã đổi",
            "ghi `chỉ có ảnh: người dùng chỉ yêu cầu ảnh`",
        ):
            with self.subTest(step=4, token=token):
                self.assertIn(token, items["4"])
        self.assertEqual(agent.count("người dùng chỉ yêu cầu ảnh"), 1)
        self.assertNotIn("người dùng chỉ yêu cầu ảnh", agent.split("<output>", 1)[1])

        body = workflow_text().split("---", 2)[2]
        section = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        spawn = " ".join(next(item for item in re.split(r"\n\d\. ", section) if f"`{AGENTS['evidence']}` mới" in item).split())
        self.assertIn("`EVIDENCE_KIND` = giá trị `Bằng chứng UI` ở bước 2", spawn)
        self.assertNotIn("Có UI: spawn", " ".join(section.split()))
        self.assertTrue(spawn.startswith("Còn lại: spawn"))

    def test_evidence_agent_uses_recorded_run_environment(self):
        """Verify fw-7-evidence reads `Môi trường chạy` from REQUIREMENTS, uses the recorded device, account and config, and does not return `chưa kiểm` for information that section already gives."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        steps = agent.split("<steps>", 1)[1].split("</steps>", 1)[0]
        items = {item[0]: " ".join(item.split()) for item in re.split(r"\n(?=\d\. )", steps.strip())}
        for token in ("mục `Môi trường chạy` (thiết bị, tài khoản test, cách đưa config) trong `REQUIREMENTS`",):
            with self.subTest(step=1, token=token):
                self.assertIn(token, items["1"])
        for token in (
            "bằng thiết bị, tài khoản và cách đưa config ghi ở `Môi trường chạy`",
            "(thiết bị đã ghi không dùng được, không mở được app) thì ghi `chưa kiểm: <lý do>`",
            "không vì thiếu thông tin `Môi trường chạy` đã có",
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
        self.assertNotIn("`UI` cần emulator", branch_step)

        boot = flat(read("skills", "feature-workflow", "b4-device-boot.md"))
        for token in (
            f"Đọc bởi {STEPS['code']} của `/feature-workflow`",
            "Chỉ khi `Bằng chứng UI` khác `không` (trường thiếu tính là `không`)",
            "`Bằng chứng UI` là `không` hoặc thiếu: không boot, không ghi dòng `Thiết bị`, kể cả khi `UI` là Android hay iOS",
            "`UI` là Android hoặc iOS",
            "`Môi trường chạy` ghi emulator hoặc simulator",
            "Thiết bị thật, Web, CLI/TUI hay `UI: không`: không boot",
            "`run_in_background: true`",
            f"không chờ boot xong, không chặn {STEPS['code']}",
            "`emulator -avd <avd> -port <port>`",
            "`sys.boot_completed`",
            "`xcrun simctl boot <udid>`",
            "`xcrun simctl bootstatus <udid>`",
            "`Thiết bị: <id>, boot <giờ bắt đầu>`",
            "`sẵn sàng sau <s>s`",
            f"cùng lúc với `BASE` ở bước 4 của {STEPS['code']}, khi ghi `{TICKET['implementation']}` lần đầu",
        ):
            with self.subTest(token=token):
                self.assertIn(token, boot)
        self.assertNotIn(f"Ghi ngay vào `{TICKET['implementation']}`", boot)

        b6 = flat(section(skill, f"## {STEPS['evidence']}. Bằng chứng"))
        spawn = b6.split(" 3. ", 1)[1].split(" 4. ", 1)[0]
        self.assertIn(f"`DEVICE` = id trong dòng `Thiết bị` mà {STEPS['code']} ghi, nếu có", spawn)

        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = flat(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        for token in (
            f"- `DEVICE` (tuỳ chọn): id emulator hoặc simulator session chính boot sớm ở {STEPS['code']}",
            "online (`adb devices`, `xcrun simctl list devices booted`) thì dùng nó",
            "không thì dùng thiết bị ghi ở `Môi trường chạy`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, inputs)

    def test_evidence_agent_waits_for_early_boot_device(self):
        """Verify fw-7-evidence waits for a listed but still booting DEVICE and times that wait, instead of recording on it as soon as `adb devices` or `simctl` lists it (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        inputs = flat(agent.split("<inputs>", 1)[1].split("</inputs>", 1)[0])
        device = inputs.split("- `DEVICE` (tuỳ chọn)", 1)[1]
        for token in (
            "Online ở đây là id có trong danh sách đó, kể cả khi chưa boot xong",
            "`adb -s <DEVICE> wait-for-device`",
            "`sys.boot_completed` là `1`",
            "`xcrun simctl bootstatus <DEVICE>`",
            "cho `chờ thiết bị`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, device)
        self.assertLess(device.index("chờ nó boot xong"), device.index("cho `chờ thiết bị`"))

    def test_evidence_timing_line_is_reported_and_copied(self):
        """Verify fw-7-evidence returns a `Thời gian` line with each build and the device wait in seconds, and B7 copies it and the boot time of the `Thiết bị` line B4 wrote into 07-evidence.md (issue #92)."""
        agent = read("agents", f"{AGENTS['evidence']}.md")
        output = flat(agent.split("<output>", 1)[1].split("</output>", 1)[0])
        for token in (
            "`Thời gian: build <biến thể>=<s>s, ...; chờ thiết bị=<s>s`",
            "`build không có`",
            "`date +%s`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, output)
        self.assertIn("Trả tối đa 20 dòng.", output)

        b6 = flat(section(workflow_text(), f"## {STEPS['evidence']}. Bằng chứng"))
        spawn = b6.split(" 3. ", 1)[1].split(" 4. ", 1)[0]
        self.assertIn(f"dòng `Thiết bị` mà {STEPS['code']} ghi, nếu có (bước 4 chép cả thời gian boot của dòng đó)", spawn)
        record = b6.split(" 4. ", 1)[1].split(" 5. ", 1)[0]
        for token in (f"Ghi lần chạy vào `{TICKET['evidence']}`", "và các file, dòng `Thời gian` agent trả"):
            with self.subTest(token=token):
                self.assertIn(token, record)
        exit_line = b6.split("**Ra:**", 1)[1]
        self.assertIn(f"trạng thái {STEPS['evidence']}, các file, dòng `Thời gian` và thời gian boot)", exit_line)

    def test_evidence_step_stays_under_line_budget(self):
        """Verify fw-7-evidence, without its shared `## Trả về` frame, plus the B7 section of SKILL.md stay under 124 lines.

        The ceiling was 97, below the 63 + 34 baseline of the per-AC evidence step; issue #92 raised it to the
        measured size plus 1 for the parallel variant build rule, the early-boot `DEVICE` input, the
        `Thời gian` line, copying the gitignored build files into each worktree, waiting for a still booting
        `DEVICE`, running each build as its own background call, and clearing build worktrees an interrupted run
        left behind. Issue #147 raised it from 117 to 124 (measured 123 plus 1) for the opt-in rule of B7 step 2:
        `Bằng chứng UI` read before `UI`, the `không yêu cầu bằng chứng` status, and the `Môi trường chạy` questions
        asked when a late request meets `không cần`; then for the `EVIDENCE_KIND` input, its `ảnh` branch and
        reading `Môi trường chạy` from 07-evidence.md in the agent. Keep a fixed ceiling so the step cannot grow
        unseen. The `## Trả về` frame is guarded by check_return_frame, so it does not count.
        """
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        frame = vi.section(agent, vi.RETURN_HEADING)
        agent = agent.replace(frame, "").rstrip("\n")
        lines = workflow_text().splitlines()
        b6 = lines.index("## Không làm") - lines.index(f"## {STEPS['evidence']}. Bằng chứng")
        total = len(agent.splitlines()) + b6
        self.assertLess(total, 124)

    def test_feature_workflow_b6_status_set_is_shared(self):
        """Verify the B7 statuses defined by fw-7-evidence are copied verbatim by B7, Làm tiếp, and Báo cáo cuối, and that `chưa kiểm` holds back done."""
        agent = (ROOT_DIR / "agents" / f"{AGENTS['evidence']}.md").read_text(encoding="utf-8")
        statuses = re.findall(r"`((?:video|chỉ có ảnh|chưa kiểm): <[^>]+>)`", agent.split("<output>", 1)[1])
        self.assertEqual(statuses, ["video: <file>", "chỉ có ảnh: <lý do>", "chưa kiểm: <lý do>"])
        body = workflow_text().split("---", 2)[2]
        evidence = body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0]
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        report = " ".join(body.split("\n## Báo cáo cuối\n", 1)[1].split())
        for status in statuses:
            for name, part in ((STEPS['evidence'], evidence), ("Làm tiếp", resume)):
                with self.subTest(status=status, part=name):
                    self.assertIn(f"`{status}`", part)
        for name, part in ((STEPS['evidence'], evidence), ("Làm tiếp", resume)):
            with self.subTest(part=name):
                self.assertIn("`không có UI`", part)
                self.assertIn("`không yêu cầu bằng chứng`", part)
        for token in ("đường dẫn tuyệt đối tới từng file video hoặc ảnh", f'Trạng thái {STEPS["evidence"]} là `chưa kiểm: <lý do>` thì báo "chờ kiểm UI" kèm lý do, không báo xong'):
            with self.subTest(token=token):
                self.assertIn(token, report)
        for name, part in (("Làm tiếp", resume), ("Báo cáo cuối", report)):
            for gone in ("AC `không đạt`", "chờ người ký", "người ký", "chờ kiểm N AC"):
                with self.subTest(part=name, gone=gone):
                    self.assertNotIn(gone, part)
        for gone in ("`đạt`", "`không đạt`", "bảng trạng thái AC"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, evidence)

    def test_feature_workflow_verify_and_evidence_run_once_before_final_report(self):
        """Verify B5 runs the build and tests once after B4, B7 runs only on a green B5 at the current HEAD, and each step owns a fix loop that reruns B5 first."""
        body = workflow_text().split("---", 2)[2]
        self.assertLess(body.index(f"\n## {STEPS['verify']}. Verify\n"), body.index(f"\n## {STEPS['review']}."))
        self.assertLess(body.index(f"\n## {STEPS['review']}."), body.index(f"\n## {STEPS['evidence']}. Bằng chứng\n"))
        legacy = read("skills", "feature-workflow", "legacy-resume.md")
        self.assertEqual(body.count("`## Bằng chứng cuối`") + read("skills", "feature-workflow", "resume.md").count("`## Bằng chứng cuối`"), 0)
        self.assertIn("(kể cả có `## Bằng chứng cuối`)", legacy)
        self.assertIn("mục `## Bằng chứng cuối` không tính vào giới hạn lần sửa", legacy)
        verify_step = " ".join(body.split(f"\n## {STEPS['verify']}. Verify\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            f"Build và test chỉ chạy ở bước này, sau {STEPS['code']}: một lần, cộng các lần chạy lại sau mỗi lần sửa của {STEPS['verify']}.",
            f"{STEPS['code']}, bước 1-3 của {STEPS['review']} và agent code không chạy chúng; verify sau sửa của {STEPS['review']} dùng lại bước 1-2",
            f"Ghi lần chạy vào `{TICKET['verify']}` ngay khi agent trả về",
            f"Có lệnh đỏ: không sang {STEPS['review']}, không báo xong",
            f"Sửa theo `Vòng sửa` với file của bước là `{TICKET['verify']}`, dòng đầu `LOẠI: verify`, `STEP` là các lệnh đỏ",
            "Ghi `Trạng thái: xong` khi lần chạy mới nhất không có lệnh đỏ",
            "Lần chạy mới có lệnh đỏ thì bỏ dòng `Trạng thái: xong` đã ghi",
        ):
            with self.subTest(token=token):
                self.assertIn(token, verify_step)
        evidence_step = " ".join(body.split(f"\n## {STEPS['evidence']}. Bằng chứng\n", 1)[1].split("\n## ", 1)[0].split())
        for token in (
            f"Chỉ chạy khi lần verify mới nhất (`## Verify sau sửa` của `{TICKET['review']}` nếu có, không thì `{TICKET['verify']}`) không có lệnh đỏ và có `HEAD` bằng `git rev-parse --short HEAD`",
            f"Không thì verify lại",
            "không lấy bằng chứng trên code chưa qua build và test",
            f"Ghi lần chạy vào `{TICKET['evidence']}`",
            "`RUN_DIR` agent trả, trạng thái chép nguyên",
        ):
            with self.subTest(token=token):
                self.assertIn(token, evidence_step)
        self.assertNotIn("Sửa theo `Vòng sửa`", evidence_step)
        self.assertLess(evidence_step.index("Không thì verify lại"), evidence_step.index(f"`{AGENTS['evidence']}` mới"))
        fix_loop = body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        flat_fix = " ".join(fix_loop.split())
        for token in (
            f"Luật sửa lệnh đỏ của bước verify; {STEPS['evidence']} không có vòng sửa",
            f"File của bước là file của bước gọi `Vòng sửa` ({STEPS['verify']} gọi với `{TICKET['verify']}`, verify sau sửa của {STEPS['review']} gọi với `{TICKET['review']}`)",
            f"Spawn một `{AGENTS['implement']}` mới, truyền như bước 5 của {STEPS['code']} với `STEP` là các mục đỏ của bước",
            f"rồi chạy lại verify của bước gọi bằng một `{AGENTS['verify']}` mới.",
            "Agent sửa trả có mục `<#> hỏng` thì vẫn chạy lại để có kết quả mới; lần sửa đó vẫn tính vào giới hạn",
            "Tối đa 2 lần sửa, đếm trong file của bước",
            "Sau 2 lần sửa vẫn đỏ thì dừng và báo người dùng",
        ):
            with self.subTest(token=token):
                self.assertIn(token, flat_fix)
        for part in (fix_loop, evidence_step):
            self.assertNotIn(TICKET['implementation'], part)
        self.assertEqual(verify_step.count(TICKET['implementation']), 1)
        self.assertTrue(verify_step.startswith(f"**Vào:** `{TICKET['implementation']}`"))
        self.assertNotIn("chạy đúng một lần", body)
        outside = body.replace(fix_loop, "")
        self.assertNotIn("Sau 2 lần sửa vẫn đỏ", outside)
        report = body.split("## Báo cáo cuối", 1)[1]
        self.assertIn(f"Chạy sau {STEPS['evidence']}, kể cả khi {STEPS['review']} không sửa gì, rồi báo người dùng", report)
        for token in ("lượt Minor cuối", f"như bước 7 của {STEPS['code']}", "mở agent mới"):
            with self.subTest(token=token):
                self.assertNotIn(token, report)
        self.assertIn("mục `## Phát hiện` của", report)
        self.assertIn("\"Phát hiện thiếu bằng chứng\" (các dòng `thiếu bằng chứng` trong `## Phát hiện`", flat(report))

    def test_feature_workflow_fix_loop_reruns_verify_without_diff_check(self):
        """Verify each fix records HEAD first and reruns verify in a fresh agent with no diff check in between, and says which review covers the fix commits (#151)."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        section = body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        fix = " ".join(section.split())
        for token in (
            "ghi `HEAD` lúc đó vào file của bước làm mốc của lần sửa",
            f"rồi chạy lại verify của bước gọi bằng một `{AGENTS['verify']}` mới. Không kiểm diff giữa hai bước đó",
            f"Commit sửa của {STEPS['verify']} được `{AGENTS['review']}` review ở {STEPS['review']}",
            "được liệt kê ở dòng `chưa review` của `Báo cáo cuối`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, fix)
        for gone in ("git diff", "Diff có vấn đề", "Diff ổn", "diff-check"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, fix)
        self.assertLess(fix.index("làm mốc"), fix.index("Ghi lần sửa"))

    def test_feature_workflow_fixer_error_without_items_stops(self):
        """Verify a B6 or B7 fixer that returns an error with no item lines stops the loop like B4 step 6."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        section = body.split("\n## Vòng sửa\n", 1)[1].split("\n## ", 1)[0]
        bullet = next(b for b in section.split("\n- ") if b.startswith(f"`{AGENTS['implement']}` của vòng sửa"))
        self.assertIn(f"trả `lỗi` mà không có dòng `<#>` nào: dừng và báo người dùng như bước 6\n  của {STEPS['code']}", bullet)

    def test_feature_workflow_b6_fix_goes_straight_to_verify_before_b7(self):
        """Verify B6 reruns verify on fix commits with no diff check and no second review, the final report lists the unreviewed fix range, and Làm tiếp has one row per state (#146, #151)."""
        review = flat(section(read("skills", "feature-workflow", "b6-review.md"), f"## {STEPS['review']}. Review và sửa"))
        step = review.split(" 4. ", 1)[1].split("**Ra:**", 1)[0]
        for token in (
            f"spawn ngay một `{AGENTS['verify']}` mới",
            "không kiểm diff trước",
            "mục `## Verify sau sửa` của `06-review.md`",
            "sửa theo `Vòng sửa` với file của bước là `06-review.md`",
            f"Không spawn `{AGENTS['review']}` lần nữa: commit sửa chỉ qua verify, không review lại",
            "dải `Mốc sửa..HEAD` ở dòng `chưa review`",
            "`HEAD` khác `Mốc sửa`, kể cả khi agent ở bước 3 không trả dòng `xong` nào",
        ):
            with self.subTest(token=token):
                self.assertIn(token, step)
        for gone in ("Kiểm diff", "diff-check", "fw-5-review-check"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, review)
        self.assertLess(step.index(f"spawn ngay một `{AGENTS['verify']}` mới"), step.index("`Vòng sửa`"))
        self.assertEqual(review.count(f"Spawn agent `{AGENTS['review']}`"), 1)
        skill = read("skills", "feature-workflow", "SKILL.md")
        out = flat(section(skill, f"## {STEPS['review']}. Review và sửa").split("**Ra:**", 1)[1])
        for token in ("`## Verify sau sửa`", "dòng `Mốc sửa: <hash>` khi có commit sửa", "không có commit sửa (`HEAD` bằng `Mốc sửa`, hoặc không có `Mốc sửa`)", "lần chạy mới nhất trong `## Verify sau sửa` không có lệnh đỏ"):
            with self.subTest(out=token):
                self.assertIn(token, out)
        self.assertNotIn("Kiểm diff", out)
        report = flat(skill.split("\n## Báo cáo cuối\n", 1)[1])
        self.assertIn("dòng `chưa review: <Mốc sửa>..HEAD` khi `06-review.md` có `Mốc sửa` khác `HEAD`", report)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b6 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        rows = (
            "Có dòng `Kiểm diff: <vấn đề>` (run cũ): theo `## Run có lô sửa diff hoặc dòng Kiểm diff` của file làm tiếp run bố cục cũ",
            "Có `Mốc sửa` và `HEAD` khác `Mốc sửa` (có commit sửa, kể cả khi không có dòng `xong` nào), chưa có lần chạy trong `## Verify sau sửa`: một `fw-5-verify` mới",
            "Lần chạy mới nhất trong `## Verify sau sửa` đỏ: `Vòng sửa` với file của bước là `06-review.md`",
            "không spawn `fw-6-review` lần nữa",
        )
        for row in rows:
            with self.subTest(row=row):
                self.assertIn(row, resume_b6)
        positions = [resume_b6.index(row) for row in rows[:3]]
        self.assertEqual(positions, sorted(positions))

    def test_legacy_resume_is_linked_from_skill_and_keeps_old_layout_runs_off_the_new_review(self):
        """Verify SKILL.md Làm tiếp links legacy-resume.md while resume.md does not, and an old-layout run with a finished 05-review-<n>.md and a green 06-verify.md reaches B7 and the final report without a second review (#146 AC6)."""
        skill = read("skills", "feature-workflow", "SKILL.md")
        resume_section = flat(section(skill, "## Làm tiếp"))
        self.assertIn("`DIR` có `05-review-<n>.md`", resume_section)
        self.assertIn("[`legacy-resume.md`](legacy-resume.md) (`${CLAUDE_SKILL_DIR}/legacy-resume.md`)", resume_section)
        self.assertNotIn("legacy-resume.md", read("skills", "feature-workflow", "resume.md"))
        self.assertEqual(vi.SHARED_REFERENCE_FILES.get("legacy-resume.md"), "skills/feature-workflow/legacy-resume.md")
        self.assertIn("(skills/feature-workflow/legacy-resume.md)", read("README.md"))
        legacy = read("skills", "feature-workflow", "legacy-resume.md")
        legacy_flat = flat(legacy)
        self.assertNotIn(f"spawn `{AGENTS['review']}`", legacy_flat.replace("không bao giờ spawn", ""))
        self.assertIn(f"Run bố cục cũ không bao giờ spawn `{AGENTS['review']}`", legacy_flat)
        for file_out in (TICKET["verify"], TICKET["review"]):
            self.assertNotIn(f"ghi `{file_out}`", legacy_flat)
            self.assertNotIn(f"ghi lần chạy vào `{file_out}`", legacy_flat)
        for row in (
            "| B7 Vào: `06-review.md` có `Trạng thái: xong` | `05-review-<n>.md` mới nhất có `Trạng thái: xong` và `06-verify.md` cũ có `Trạng thái: xong` |",
            "| B7 bước 1: lần verify mới nhất | lần chạy mới nhất trong `06-verify.md` cũ;",
            "| `Báo cáo cuối`: lần verify mới nhất | `06-verify.md` cũ |",
            "thì dòng `chưa review: <mốc>..HEAD` |",
            "| `06-verify.md` cũ xanh, `HEAD` khớp | chạy B7 theo `b7-evidence.md`, nguồn theo bảng map |",
            "| `07-evidence.md` có trạng thái B7, `HEAD` khớp | `Báo cáo cuối` theo bảng map, không chạy lại B7 |",
            "Blocker hoặc Major mở sau vòng 1 không chạy vòng 2",
        ):
            with self.subTest(row=row):
                self.assertIn(row, legacy_flat)
        self.assertIn("run bố cục cũ: theo `legacy-resume.md`", flat(section(skill, f"## {STEPS['evidence']}. Bằng chứng")))
        self.assertIn("Run bố cục cũ lấy nguồn theo bảng map của `legacy-resume.md`, kèm dòng `chưa review` nếu có", flat(skill.split("\n## Báo cáo cuối\n", 1)[1]))
        self.assertIn("run bố cục cũ: theo `legacy-resume.md`", flat(read("skills", "feature-workflow", "b7-evidence.md")))

    def test_review_once_tokens_remain_only_in_legacy_resume(self):
        """Verify the round-2 and old fix-review tokens stay only in legacy-resume.md, and one place spawns the reviewer (#146 AC1)."""
        tokens = ("vòng 2", "Không có vòng 3", "Review lần sửa", "Mốc sửa vòng")
        allowed = {"legacy-resume.md"}
        paths = sorted(ROOT_DIR.glob("skills/*/*.md")) + sorted(ROOT_DIR.glob("agents/*.md")) + [ROOT_DIR / "README.md"]
        for path in paths:
            if path.name in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            for token in tokens:
                with self.subTest(file=str(path.relative_to(ROOT_DIR)), token=token):
                    self.assertNotIn(token, text)
        self.assertIn("vòng 2", read("skills", "feature-workflow", "legacy-resume.md"))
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
        self.assertNotIn("Sửa Minor khi sửa nhỏ", body)
        self.assertNotIn("\n5. ", b4)
        self.assertNotIn("chờ lượt cuối", b4)
        self.assertNotIn("lượt Minor cuối", b4)
        fix_step = b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        for token in (f"Spawn đúng một `{AGENTS['implement']}` mới cho mọi Blocker, Major và mọi Minor có file nằm trong\n   `git diff --name-only BASE..HEAD` (file story đã chạm)", "Minor có file ngoài danh sách đó ghi `không sửa: ngoài diff` vào cột `Trạng thái` của `## Phát hiện`", f"truyền như bước 5 của {STEPS['code']}", "`STEP` là danh sách các phát hiện đó", "file:line, vấn đề, bằng chứng, gợi ý sửa", "mỗi phát hiện bằng một commit mới", "theo đúng dòng agent trả", "`<#> xong <hash>` ghi `xong <commit>`", "`<#> hỏng <lý do>` ghi `hỏng <lý do>`", "Blocker hoặc Major\n   `hỏng`: dừng và hỏi người dùng làm lại hay dừng", "Minor `hỏng` chỉ ghi, không dừng"):
            with self.subTest(token=token):
                self.assertIn(token, fix_step)
        self.assertIn("chỉ khi danh sách đó\n   không rỗng (rỗng thì không spawn)", fix_step)
        self.assertNotIn("file:line nằm trong diff", fix_step)
        self.assertNotIn("Minor nhỏ", body)
        self.assertNotIn("không mở\n   rộng phạm vi", fix_step)
        resume_b4 = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split(f"Đang ở {STEPS['review']}:", 1)[1].split("\n6. ", 1)[0]
        self.assertIn(f"xử lý như bước 3 của {STEPS['review']}: Minor có file ngoài\n   `git diff --name-only BASE..HEAD` ghi `không sửa: ngoài diff`", resume_b4)
        self.assertNotIn("chép các Minor", b4)
        out = b4.split("**Ra:**", 1)[1]
        for token in ("\n   ## Phát hiện\n", "| # | Mức | file:line | Vấn đề | Bằng chứng | Loại sửa | Trạng thái |", "Trạng thái: trống (chưa sửa), `xong <commit>`, `hỏng <lý do>`, `không sửa: <lý do>`"):
            with self.subTest(token=token):
                self.assertIn(token, out)
        self.assertNotIn("\n   ## Minor\n", out)

    def test_no_step_spawns_the_removed_diff_check(self):
        """Verify fw-5-review-check and its diff-check are gone: the agent file is deleted and only the old-run rules of resume.md and legacy-resume.md may name them (#151)."""
        self.assertFalse((ROOT_DIR / "agents" / "fw-5-review-check.md").exists())
        self.assertNotIn("fw-5-review-check", vi.ROLE_SKILLS)
        allowed = {"skills/feature-workflow/resume.md", "skills/feature-workflow/legacy-resume.md"}
        paths = [ROOT_DIR / "README.md"] + sorted((ROOT_DIR / "skills").rglob("*.md")) + sorted((ROOT_DIR / "agents").glob("*.md")) + sorted((ROOT_DIR / "scripts").glob("*.py"))
        for path in paths:
            rel = str(path.relative_to(ROOT_DIR))
            if rel in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            for gone in ("fw-5-review-check", "diff-check"):
                with self.subTest(file=rel, gone=gone):
                    self.assertNotIn(gone, text)

    def test_legacy_resume_stops_an_old_plan_review_with_open_findings(self):
        """Verify a run from before #170 whose 03-plan.md has an old plan review stops on an open Blocker or Major and otherwise ignores the section."""
        old = flat(section(read("skills", "feature-workflow", "legacy-resume.md"), "## Run có review kế hoạch cũ"))
        for token in ("`## Review kế hoạch`", "Blocker hoặc Major", "`mở`", "dừng", "sửa tay `03-plan.md` hoặc dùng plugin bản cũ", "không sang B4", "bỏ qua mục đó", "Không spawn reviewer"):
            with self.subTest(token=token):
                self.assertIn(token, old)

    def test_plan_review_is_gone(self):
        """Verify fw-3-plan-review and plan-review.md are deleted and only the old-run rules of legacy-resume.md may name the plan review (#170)."""
        self.assertFalse((ROOT_DIR / "agents" / "fw-3-plan-review.md").exists())
        self.assertFalse((ROOT_DIR / "skills" / "feature-workflow" / "plan-review.md").exists())
        self.assertNotIn("fw-3-plan-review", vi.ROLE_SKILLS)
        self.assertNotIn("plan-review.md", vi.SHARED_REFERENCE_FILES)
        allowed = {"skills/feature-workflow/legacy-resume.md"}
        paths = [ROOT_DIR / "README.md"] + sorted((ROOT_DIR / "skills").rglob("*.md")) + sorted((ROOT_DIR / "agents").glob("*.md")) + sorted((ROOT_DIR / "scripts").glob("*.py"))
        for path in paths:
            rel = str(path.relative_to(ROOT_DIR))
            if rel in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            for gone in ("fw-3-plan-review", "plan-review.md", "Review kế hoạch"):
                with self.subTest(file=rel, gone=gone):
                    self.assertNotIn(gone, text)

    def test_feature_workflow_b6_sends_every_finding_without_a_finding_check(self):
        """Verify B6 spawns no finding checker, records every finding with its evidence or `thiếu bằng chứng`, sends it to the fixer, and lists implementer rejections under `## Phát hiện bị bác` without stopping (#153)."""
        body = workflow_text().split("---", 2)[2]
        b6 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        record = flat(b6.split("\n2. ", 1)[1].split("\n3. ", 1)[0])
        for token in (
            f"Ghi mọi phát hiện của reviewer vào mục `## Phát hiện` của `{TICKET['review']}` theo khung ở **Ra**",
            "ngay khi reviewer trả về, trước khi sửa",
            "giữ nguyên số `#`, `Bằng chứng` và `Loại sửa` reviewer ghi",
            "Không có bước kiểm phát hiện: không spawn agent nào để bác phát hiện",
            "thì ghi `thiếu bằng chứng`",
            "phát hiện đó vẫn vào danh sách sửa",
            "Ô `Loại sửa` trống thì là `sửa rõ`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, record)
        for gone in ("`FINDINGS`", "verdict", "`chưa rõ`", "## Verdict"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, b6)
        self.assertNotIn("`fw-5-review-check` mới (trong plugin", b6)
        fix_step = flat(b6.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        for token in (
            "`<#> không sửa <lý do>; bằng chứng: <file:line>`",
            "ghi `không sửa: bị bác` vào `Trạng thái`",
            "chép phát hiện vào mục `## Phát hiện bị bác` theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`",
            "và chạy tiếp, không hỏi người dùng",
            "phát hiện bị bác không tính là Blocker hay Major còn lại",
        ):
            with self.subTest(token=token):
                self.assertIn(token, fix_step)
        self.assertEqual(b6.count("\n4. "), 1)
        out = flat(b6.split("**Ra:**", 1)[1])
        self.assertIn("`## Phát hiện bị bác`", out)
        ra = flat(body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0].split("**Ra:**", 1)[1])
        self.assertIn("mục `## Phát hiện bị bác` (các dòng `không sửa` của agent sửa)", ra)

    def test_implementer_may_reject_a_wrong_finding_with_evidence(self):
        """Verify fw-4-implement may return `không sửa` with checkable evidence only for LOẠI: phát hiện, without a commit, and keeps going (#153)."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = flat(implementer.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in (
            "`LOẠI: phát hiện`: đọc file:line và bằng chứng của phát hiện ở `HEAD` trước khi sửa",
            "không sửa, không commit, ghi `<#> không sửa <lý do>; bằng chứng: <file:line>` và làm tiếp mục sau",
            "Bằng chứng phải kiểm được (file:line, đường gọi hoặc `input → output`); không có thì sửa như mọi mục",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        output = flat(implementer.split("<output>", 1)[1])
        self.assertIn("(chỉ `LOẠI: phát hiện`) `<#> không sửa <lý do>; bằng chứng: <file:line>`", output)
        coordinator = flat(read("skills", "feature-workflow", "coordinator.md"))
        self.assertIn("`<#> không sửa <lý do>; bằng chứng: <file:line>` dưới `Dữ kiện`", coordinator)
        self.assertNotIn("B6 kiểm phát hiện", coordinator)

    def test_confirmed_findings_are_labeled_and_intent_changes_go_to_the_user(self):
        """Verify fw-6-review labels each finding sửa rõ or đổi ý định, B5 keeps đổi ý định out of STEP and always asks via blocker-decision.md, fw-0-blocker takes SUBJECT ý định with (c) never met, and coordinator.md names the third blocker kind."""
        reviewer = flat(read("agents", f"{AGENTS['review']}.md").split("<output>", 1)[1])
        for token in (
            "`| # | Mức | file:line | Vấn đề | Bằng chứng | Loại sửa | Gợi ý sửa |`",
            "`Loại sửa`: `đổi ý định` khi sửa phát hiện buộc đổi một AC, `Ngoài phạm vi`, ràng buộc bất biến hay một dòng `Các quyết định` của `REQUIREMENTS`; còn lại `sửa rõ`",
        ):
            with self.subTest(file="reviewer", token=token):
                self.assertIn(token, reviewer)
        b5 = flat(section(read("skills", "feature-workflow", "b6-review.md"), f"## {STEPS['review']}. Review và sửa"))
        for token in (
            "Phát hiện `đổi ý định` không vào `STEP`",
            "với `SUBJECT` `ý định`, luôn hỏi người dùng, không tự quyết",
            "như một phát hiện `sửa rõ` của cùng lần sửa",
            "`đổi ý định: <phương án> (người dùng chọn)`",
        ):
            with self.subTest(file="b5", token=token):
                self.assertIn(token, b5)
        decision = flat(read("skills", "feature-workflow", "blocker-decision.md"))
        for token in ("`SUBJECT` là `ý định`", "bỏ bước 3 (không tự quyết), luôn hỏi người dùng ở bước 4"):
            with self.subTest(file="blocker-decision", token=token):
                self.assertIn(token, decision)
        blocker = flat(read("agents", "fw-0-blocker.md"))
        for token in ("`ý định`", "`auto-decide: không đạt (c)`", "phát hiện `đổi ý định`"):
            with self.subTest(file="fw-0-blocker", token=token):
                self.assertIn(token, blocker)
        row = [l for l in read("skills", "feature-workflow", "coordinator.md").splitlines() if "`fw-0-blocker`" in l][0]
        self.assertIn("phát hiện `đổi ý định`", row)

    def test_reviewer_findings_carry_checkable_evidence(self):
        """Verify fw-6-review asks for file:line and a failing scenario per finding, writes `thiếu bằng chứng` when it has none, and B6 keeps one `## Phát hiện` table with that evidence (#153)."""
        reviewer = read("agents", f"{AGENTS['review']}.md")
        steps = flat(reviewer.split("<steps>", 1)[1].split("</steps>", 1)[0])
        for token in (
            "Không có bước kiểm phát hiện sau review",
            "file:line, và input hoặc kịch bản làm nó sai (`input → output`, hoặc đường gọi `a() file:line → b() file:line`)",
            "ô `Bằng chứng` ghi `thiếu bằng chứng`",
            "tìm guard, validate hay test đã phủ chỗ đó; tìm thấy thì không báo",
        ):
            with self.subTest(token=token):
                self.assertIn(token, steps)
        b6 = read("skills", "feature-workflow", "b6-review.md")
        out = b6.split("**Ra:**", 1)[1]
        self.assertIn("| <# của reviewer> | <Blocker, Major hoặc Minor> | <file:line> | <vấn đề> | <input → output, đường gọi, hoặc thiếu bằng chứng> | <sửa rõ hoặc đổi ý định> | xong <commit> |", out)
        self.assertNotIn("## Verdict", out)

    def test_final_report_writes_cleanup_issue_only_for_outdated_lines(self):
        """Verify the final report drafts cleanup-issue.md from `[lỗi thời]` lines of the three sources and never creates the issue."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Báo cáo cuối\n", 1)[1])
        for token in (
            f"`Việc phát sinh` của `{TICKET['implementation']}`, `{TICKET['review']}` và các lần sửa của `{TICKET['verify']}`",
            "có dòng bắt đầu bằng `[lỗi thời]`",
            "ghi `DIR/cleanup-issue.md`",
            "khung `## Task / Chore`",
            "issue-writing/templates.md",
            "dòng đầu `# <Title>` (động từ + đối tượng)",
            "file, pattern, chuẩn thay thế",
            "báo đường dẫn và tiêu đề",
            "không có dòng nào thì không ghi file và không có dòng đó",
            "Không tự tạo issue",
        ):
            with self.subTest(token=token):
                self.assertIn(token, report)
        implementer = flat(read("agents", "fw-4-implement.md").split("<output>", 1)[1])
        self.assertIn("`[lỗi thời] <file:line>", implementer)
        self.assertIn("## Task / Chore", read("skills", "issue-writing", "templates.md"))
        self.assertLess(len(read("skills", "feature-workflow", "SKILL.md").splitlines()), 300)

    def test_final_report_lists_rejected_findings(self):
        """Verify the final report lists every rejected finding with its evidence so the user can review it."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Báo cáo cuối\n", 1)[1])
        self.assertIn(f"\"Phát hiện bị bác\" (các dòng trong mục `## Phát hiện bị bác` của `{TICKET['review']}`, kèm bằng chứng bác, để người dùng tự xem lại)", report)
        self.assertIn("Blocker hoặc Major còn lại (không tính phát hiện bị bác)", report)

    def test_feature_workflow_b4_keeps_reviewer_numbers(self):
        """Verify B5 passes findings with the reviewer's numbers and the Minor table keeps those numbers instead of renumbering from 1."""
        body = workflow_text().split("---", 2)[2]
        b4 = body.split(f"## {STEPS['review']}.", 1)[1].split("\n## ", 1)[0]
        fix_step = b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("kèm số `#` reviewer đặt", fix_step)
        self.assertIn("không đánh số lại", fix_step)
        out = b4.split("**Ra:**", 1)[1]
        self.assertIn("cột `#` giữ đúng số\n`#` reviewer đặt (cũng là số trong `STEP`)", out)
        self.assertIn("| <# của reviewer> | <Blocker, Major hoặc Minor> | <file:line> | <vấn đề> |", out)
        self.assertNotIn("| 1 | <file:line>", out)

    def test_feature_workflow_checks_history_before_changing_test_expectations(self):
        """Verify one rule section makes the main session look up git history before proposing to change an existing test's expectations, and B4 and B5 point to it."""
        body = workflow_text().split("---", 2)[2]
        heading = "## Đổi kỳ vọng của test có sẵn"
        moved = read("skills", "feature-workflow", "test-expectation-change.md")
        self.assertEqual(moved.count(f"\n{heading}\n"), 1)
        rule = flat(section(moved, heading))
        for token in (
            "assertion hay expected value của một test có sẵn, hoặc hành vi production mà test đó kiểm",
            "`git log -S '<code hoặc literal chính>'`",
            "`git log -L <range>:<file>`",
            "trên code bị test và trên test",
            "commit tìm được (hash + subject)",
            "hành vi hiện tại có được đặt có chủ ý không",
            '"không tìm thấy commit liên quan"',
            "đặt có chủ ý thì đề xuất mặc định là giữ, trừ khi story nói khác",
            "Dòng `hỏng test có sẵn cần đổi kỳ vọng` của agent code: không hỏi người dùng ngay, xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md` với history ở bước 1",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        self.assertNotIn("Trước khi hỏi:", rule)
        self.assertNotIn("Câu hỏi đề xuất đổi kỳ vọng của test có sẵn thì làm theo", flat(body))
        b3 = section(body, f"## {STEPS['code']}. Code")
        b3_report = flat(b3.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn(
            "Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>` và dòng `hỏng không đưa được vào harness: <vùng>`: "
            "xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md` trước khi hỏi người dùng.",
            b3_report,
        )
        pointer = "Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>`: xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`"
        b4 = section(body, f"## {STEPS['review']}. Review và sửa")
        b4_fix = flat(b4.split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn(pointer + ", ở mọi mức kể cả Minor.", b4_fix)
        self.assertLess(b4_fix.index("Minor `hỏng` chỉ ghi, không dừng"), b4_fix.index(pointer))

    def test_feature_workflow_records_agreed_test_expectation_change(self):
        """Verify an agreed change to an existing test's expectations is recorded in the requirements file and lets a new implementer change only that test."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        rule = flat(section(read("skills", "feature-workflow", "test-expectation-change.md"), "## Đổi kỳ vọng của test có sẵn"))
        for token in (
            "Người dùng đồng ý đổi kỳ vọng thì ghi dòng `Đổi kỳ vọng được đồng ý: <test>` vào `Các quyết định` của `01-requirements.md`",
            "rồi giao lại như bước 3 của `## Quyết định khi bị chặn` của `blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        blocker = flat(section(read("skills", "feature-workflow", "blocker-decision.md"), "## Quyết định khi bị chặn"))
        for token in (
            f"giao lại cho một `{AGENTS['implement']}` mới",
            f"ở {STEPS['code']} `STEP` chỉ có dòng đó; dòng đó `xong` rồi mới giao các dòng `chưa` còn lại của lô như bước 5 của {STEPS['code']} với `DESIGN` gốc",
            f"ở {STEPS['review']} (blocker của review) giao lại phát hiện đó",
        ):
            with self.subTest(token=token):
                self.assertIn(token, blocker)
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        code = flat(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0])
        self.assertIn(
            "không đổi, trừ khi `Các quyết định` của `REQUIREMENTS` có dòng `Đổi kỳ vọng được đồng ý` phủ "
            "test đó thì chỉ đổi kỳ vọng của riêng test đó, hoặc có dòng `Tự quyết qua brainstorm` phủ test đó "
            "thì làm đúng phương án của dòng đó trong `DESIGN`, chỉ đổi kỳ vọng khi phương án đó đổi",
            code,
        )

    def test_feature_workflow_asks_on_test_expectation_hong_in_fix_loop_and_resume(self):
        """Verify a hỏng line asking to change an existing test's expectations makes the main session ask the user in the B6 fix loop and on resume, not just rerun."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        fix_loop = flat(section(body, "## Vòng sửa"))
        self.assertIn(
            "Mục `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng`: trước lần sửa sau, "
            "xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`; mục giao lại vẫn là lần sửa đó. Người dùng không chọn "
            "phương án nào thì dừng và báo người dùng",
            fix_loop,
        )
        blocker = flat(section(read("skills", "feature-workflow", "blocker-decision.md"), "## Quyết định khi bị chặn"))
        self.assertIn(f"ở `Vòng sửa` ({STEPS['verify']} hoặc verify sau sửa của {STEPS['review']}) giao lại mục đó, vẫn là lần sửa đó", blocker)
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Làm tiếp")
        resume_b3 = flat(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0])
        self.assertIn(
            "dòng `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo "
            "bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`",
            resume_b3,
        )
        resume_b4 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn(
            "Phát hiện ghi `hỏng test có sẵn cần đổi kỳ vọng` ở mọi mức, kể cả Minor, thì xử lý theo "
            "bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`",
            resume_b4,
        )

    def test_resume_b3_points_only_to_existing_b3_steps(self):
        """Verify the resume rule for B3 names only steps that exist in B3, spawns no reviewer, and sends an old plan review to the old-run rules."""
        skill = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        b3 = skill.split(f"\n## {STEPS['plan']}.", 1)[1].split("\n## ", 1)[0]
        last = max(int(n) for n in re.findall(r"(?m)^(\d+)\. ", b3))
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Làm tiếp")
        resume_b3 = flat(resume.split("\n4. ", 1)[1].split("\n5. ", 1)[0])
        self.assertIn(f"bước 1-{last - 1} của {STEPS['plan']} rồi bước {last}", resume_b3)
        self.assertIn("`## Run có review kế hoạch cũ` của file làm tiếp run bố cục cũ (`## Làm tiếp` của `SKILL.md` chỉ tới)", resume_b3)
        self.assertNotIn("Spawn reviewer", resume_b3)
        for n in re.findall(rf"bước (?:\d+-)?(\d+) của {STEPS['plan']}", resume_b3):
            self.assertLessEqual(int(n), last)

    def test_feature_workflow_decides_blockers_with_brainstorm(self):
        """Verify one rule section runs solution-brainstorm on a design blocker, decides alone only on a clear and safe winner, and otherwise asks with a shortlist."""
        body = workflow_text().split("---", 2)[2]
        heading = "## Quyết định khi bị chặn"
        moved = read("skills", "feature-workflow", "blocker-decision.md")
        self.assertEqual(moved.count(f"\n{heading}\n"), 1)
        rule = flat(section(moved, heading))
        for token in (
            "`hỏng test có sẵn cần đổi kỳ vọng` và `hỏng không đưa được vào harness`",
            "Chạy trước mọi câu hỏi gửi người dùng về blocker đó",
            "Dòng `hỏng` khác vẫn theo luật của bước đó",
            "theo bước 1 của `## Đổi kỳ vọng của test có sẵn` của `test-expectation-change.md`",
            "Tra history do `fw-0-blocker` làm ở bước 2",
            "`REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`)",
            "`OUT` là `DIR/blocker-<bước>-<#>.md`",
            "với `CALLER: feature-workflow`",
            "không đụng `02-solution.md`",
            "phương án đứng đầu theo Total trong dòng `Top 2:` của `Recommendation` của file đó",
            "hơn phương án thứ hai ít nhất **Auto-decide margin** điểm Total",
            "`## Counts` của `<Base directory của skill này>/../solution-brainstorm/templates.md`",
            "trường hợp guard chặn vẫn bị bắt, không chỉ xoá hay nới guard",
            "không đổi AC, `Ngoài phạm vi` hay ràng buộc bất biến",
            "`Tự quyết qua brainstorm: <blocker> → <phương án> (<Total>, margin <n>); history: <hash> <subject>`",
            "vào `Các quyết định` của `01-requirements.md`",
            "không hỏi người dùng",
            "với `DESIGN` là file blocker kèm heading của phương án đó",
            "shortlist các phương án `⭐ top` của file blocker (số phương án là **Detailed** trong `## Counts`; Total và một dòng mỗi phương án), khuyến nghị, history ở bước 1",
            "`<n>` là chênh Total giữa phương án đứng đầu và phương án thứ hai",
            "Không hỏi câu chỉ đồng ý hay không đồng ý một thay đổi",
            f"chọn sửa tại chỗ thì làm theo bước 6 của {STEPS['code']}",
        ):
            with self.subTest(token=token):
                self.assertIn(token, rule)
        self.assertNotRegex(rule, r"margin\*{0,2} ?(≥|>=)? ?\d")
        expectation = read("skills", "feature-workflow", "test-expectation-change.md")
        for name, text in (("## Đổi kỳ vọng của test có sẵn", expectation), ("## Vòng sửa", body), (f"## {STEPS['code']}. Code", body), (f"## {STEPS['review']}. Review và sửa", body)):
            with self.subTest(section=name):
                self.assertIn("`## Quyết định khi bị chặn` của `blocker-decision.md`", section(text, name))

    def test_feature_workflow_resume_and_diff_check_handle_auto_decisions(self):
        """Verify resume reuses an existing blocker file without rerunning brainstorm, re-hands an auto-decided hỏng item, and the reviewer does not count a narrowed guard as loosening."""
        body = workflow_text().split("---", 2)[2]
        rule = section(read("skills", "feature-workflow", "blocker-decision.md"), "## Quyết định khi bị chặn")
        resume_rule = flat(rule.split("\n5. ", 1)[1])
        for token in (
            "Làm tiếp: chưa có file blocker thì làm từ bước 1",
            "file blocker đã có mà `Các quyết định` chưa có quyết định cho blocker đó thì không chạy lại brainstorm, "
            "kiểm điều kiện ở bước 3 trên file đó rồi làm bước 3 hoặc 4",
            "Đã có dòng `Tự quyết qua brainstorm` cho blocker đó mà dòng, phát hiện hay mục vẫn `hỏng` thì giao "
            f"cho một `{AGENTS['implement']}` mới như bước 3, không hỏi lại",
        ):
            with self.subTest(token=token):
                self.assertIn(token, resume_rule)
        resume = section(read("skills", "feature-workflow", "resume.md"), "## Làm tiếp")
        pointer = "bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`"
        for n in ("4", "5", "6"):
            with self.subTest(step=n):
                step = flat(resume.split(f"\n{n}. ", 1)[1].split(f"\n{int(n) + 1}. ", 1)[0])
                self.assertIn(pointer, step)
        self.assertNotIn(f"hỏi như bước 6 của {STEPS['code']}", flat(resume))

        reviewer_test = flat(read("agents", f"{AGENTS['review']}.md").split("- Test:", 1)[1].split("\n   - ", 1)[0])
        self.assertIn(
            "Thay đổi theo một dòng `Tự quyết qua brainstorm` của `REQUIREMENTS` chỉ thu hẹp chỗ một lệnh cấm áp dụng thì "
            "không tính là nới lỏng khi trường hợp được guard vẫn bị bắt",
            reviewer_test,
        )
        b3_check = flat(section(body, f"## {STEPS['code']}. Code").split("\n7. ", 1)[1])
        b4_fix = flat(section(body, f"## {STEPS['review']}. Review và sửa").split("\n4. ", 1)[1].split("**Ra:**", 1)[0])
        fix_loop = flat(section(body, "## Vòng sửa"))
        for name, text in ((STEPS['code'], b3_check), (STEPS['review'], b4_fix), ("Vòng sửa", fix_loop)):
            with self.subTest(section=name):
                self.assertNotIn("luật thay đổi tự quyết", text)

    def test_final_report_lists_auto_decisions_for_pr_body(self):
        """Verify the final report copies every auto-decided blocker line with its history into one block for the PR body."""
        body = read("skills", "feature-workflow", "SKILL.md").split("---", 2)[2]
        report = flat(body.split("\n## Báo cáo cuối\n", 1)[1])
        self.assertIn(
            "Báo cáo có một khối riêng chép nguyên mọi dòng `Tự quyết qua brainstorm` trong `Các quyết định` của "
            "`01-requirements.md`, kèm history, để người dùng chép vào PR body",
            report,
        )

    def test_implementer_reports_history_instead_of_changing_test_expectations(self):
        """Verify fw-4-implement does not change an existing test's expectations to go green, and puts the git history it found into the hỏng line."""
        implementer = read("agents", f"{AGENTS['implement']}.md")
        steps = implementer.split("<steps>", 1)[1].split("</steps>", 1)[0]
        code = flat(steps.split("\n   2. ", 1)[1].split("\n   3. ", 1)[0])
        for token in (
            "Test có sẵn (có ở `STORY_BASE`) đỏ vì mục mà cách sửa là đổi kỳ vọng của nó (assertion, expected value) hoặc đổi hành vi nó kiểm trái với mục: không đổi",
            "`git log -S '<code hoặc literal chính>'` và/hoặc `git log -L <range>:<file>` trên code bị test và trên test",
            "không commit mục, khôi phục và dừng hay làm tiếp như bước 5",
            "`<#> hỏng test có sẵn cần đổi kỳ vọng: <test>; history: <hash> <subject>, <hash> <subject>`",
            "tối đa 3 commit, ngăn bằng `, `",
            "`<#> hỏng test có sẵn cần đổi kỳ vọng: <test>; history: không tìm thấy commit liên quan`",
            "để session chính xử lý theo `## Quyết định khi bị chặn` của `feature-workflow/blocker-decision.md`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, code)
        self.assertEqual(code.count("`Tự quyết qua brainstorm`"), 2)
        self.assertNotIn("để session chính hỏi người dùng", code)
        self.assertIn("Trả tối đa 45 dòng", implementer.split("<output>", 1)[1])

    def test_feature_workflow_resume_matches_batches_and_single_evidence(self):
        """Verify resume records commits before handing leftover rows or findings to a new implementer, and resumes the final evidence loop."""
        skill = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8")
        body = skill.split("---", 2)[2]
        for gone in ("Mỗi dòng một agent", "mỗi dòng một agent", "lượt Minor cuối", "Lượt Minor cuối", "chờ lượt cuối"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, body)
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b3 = resume.split(f"Đang ở {STEPS['code']}:", 1)[1].split(f"Đang ở {STEPS['verify']}:", 1)[0]
        for token in ("`Số lô`", "ghi `xong <commit>` vào dòng\n   tương ứng trước", f"Các dòng `chưa` còn lại giao cho\n   `{AGENTS['implement']}` mới theo bước 5 của {STEPS['code']}", "giữ lô đã ghi"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b3)
        self.assertLess(resume_b3.index("tương ứng trước"), resume_b3.index("Các dòng `chưa` còn lại"))
        resume_b4 = resume.split(f"Đang ở {STEPS['review']}:", 1)[1].split("\n7. ", 1)[0]
        for token in ("ghi `xong <commit>` vào phát hiện tương ứng trước", "Blocker hoặc Major ghi `hỏng` thì hỏi người dùng", "Minor `hỏng` vào \"Minor đã bỏ qua\"", "không hỏi", "Các phát hiện còn lại chưa ghi gì", f"như bước 3 của {STEPS['review']}", f"giao cho một `{AGENTS['implement']}` mới"):
            with self.subTest(token=token):
                self.assertIn(token, resume_b4)
        self.assertLess(resume_b4.index("tương ứng trước"), resume_b4.index("Các phát hiện còn lại"))
        after_b4 = " ".join(resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0].split())
        for token in (f"File Ra `01` tới `04` đều `xong` và chưa có `{TICKET['verify']}` thì chạy {STEPS['verify']}",):
            with self.subTest(token=token):
                self.assertIn(token, after_b4)
        final = " ".join(resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0].split())
        for token in (f"Đã có `{TICKET['verify']}`: đọc nó và `git log --oneline BASE..HEAD`", "ghi vào lần sửa tương ứng trước", f"chạy lại {STEPS['verify']} bằng một `{AGENTS['verify']}` mới", f"Các lần sửa đã ghi trong `{TICKET['verify']}` được tính vào giới hạn lần sửa của {STEPS['verify']}"):
            with self.subTest(token=token):
                self.assertIn(token, final)
        evidence_step = " ".join(resume.split("\n7. ", 1)[1].split("\n8. ", 1)[0].split())
        self.assertIn(f"Đang ở {STEPS['evidence']}: đọc `{TICKET['verify']}`, `{TICKET['review']}` và `{TICKET['evidence']}`", evidence_step)

    def test_feature_workflow_resume_sends_unfixed_findings_without_a_checker(self):
        """Verify resuming B6 records unrecorded fix commits first, never spawns a finding checker, routes a run with `## Verdict` to its legacy rules, and never re-sends a finding the implementer rejected (#153)."""
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b6 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        for token in (
            f"`{TICKET['review']}` có mục `## Verdict` (run có bước kiểm phát hiện cũ) thì áp mục `## Run có mục Verdict`",
            "không spawn agent nào để kiểm phát hiện",
            f"Phát hiện `không sửa: bị bác` không bao giờ giao cho `{AGENTS['implement']}`",
            "chưa có trong `## Phát hiện bị bác` (bị ngắt giữa hai lần ghi ở bước 3 của B6) thì chép sang",
            "Phát hiện `đổi ý định` mà chưa có trạng thái thì xử lý theo bước 5 của `## Quyết định khi bị chặn`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, resume_b6)
        for gone in ("verdict", "`bác` trong"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, resume_b6)
        self.assertLess(resume_b6.index("Commit sửa chưa ghi vào file đó"), resume_b6.index("## Verdict"))

    def test_legacy_resume_keeps_runs_with_a_verdict_section(self):
        """Verify legacy-resume.md keeps a run that already has `## Verdict`: verdicts stay, `bác` is never fixed and is listed, `đổi ý định` still asks, and an unchecked finding goes to the fixer without a checker (#153)."""
        legacy = read("skills", "feature-workflow", "legacy-resume.md")
        verdict_run = flat(section(legacy, "## Run có mục Verdict"))
        for token in (
            "Verdict đã ghi giữ nguyên, không kiểm lại và không chạy lại reviewer",
            f"Phát hiện `bác` không bao giờ giao cho `{AGENTS['implement']}`",
            "Dòng `bác` mà chưa có trong `## Phát hiện bị bác` thì chép sang theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`",
            "`Loại sửa` `đổi ý định` mà chưa có trạng thái thì xử lý theo bước 5 của `## Quyết định khi bị chặn`",
            "Phát hiện chưa có dòng trong `## Verdict` và chưa ghi trạng thái sửa (`xong`, `hỏng`, `không sửa`) thì không kiểm: coi là `sửa rõ`",
            "`Báo cáo cuối` lấy \"Minor đã bỏ qua\" từ `## Minor` của run đó",
        ):
            with self.subTest(token=token):
                self.assertIn(token, verdict_run)
        self.assertIn("áp `## Run có mục Verdict` bên dưới", flat(legacy))
        self.assertNotIn("kiểm phát hiện chưa có verdict", flat(legacy))

    def test_feature_workflow_out_of_diff_minor_skips_rejected_findings(self):
        """Verify B6 marks out-of-diff Minor findings `không sửa: ngoài diff` before the fixer runs, so only findings sent to the fixer can be rejected, and resume keeps rejected findings out."""
        body = workflow_text().split("---", 2)[2]
        fix_step = flat(body.split(f"\n## {STEPS['review']}.", 1)[1].split("\n3. ", 1)[1].split("\n4. ", 1)[0])
        self.assertIn("Minor có file ngoài danh sách đó ghi `không sửa: ngoài diff`", fix_step)
        self.assertLess(fix_step.index("không sửa: ngoài diff"), fix_step.index("ghi `không sửa: bị bác`"))
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        resume_b4 = flat(resume.split("\n6. ", 1)[1].split("\n7. ", 1)[0])
        self.assertIn("Các phát hiện còn lại chưa ghi gì và không bị bác", resume_b4)

    def test_feature_workflow_resume_covers_each_fix_loop_state(self):
        """Verify resuming B6 or B7 handles an interrupted fixer, a finished fix not yet rerun, a red B6 run with no fix yet, a recorded B7 run without a report, and an old-format B7 file."""
        body = (ROOT_DIR / "skills" / "feature-workflow" / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[2]
        resume = read("skills", "feature-workflow", "resume.md").split("\n## Làm tiếp\n", 1)[1].split("\n## ", 1)[0]
        verify_step = resume.split("\n5. ", 1)[1].split("\n6. ", 1)[0]
        record = verify_step.index("ghi vào lần sửa tương ứng trước")
        bullets = [" ".join(b.split()) for b in verify_step.split("\n   - ")[1:]]
        self.assertEqual(len(bullets), 3)
        self.assertLess(record, verify_step.index("\n   - "))
        interrupted = next(b for b in bullets if b.startswith("Lần sửa bị ngắt"))
        for token in ("chưa `xong` hay `hỏng`", f"giao cho một `{AGENTS['implement']}` mới", "vẫn là lần sửa đó", f"rồi chạy lại {STEPS['verify']} bằng một `{AGENTS['verify']}` mới"):
            with self.subTest(token=token):
                self.assertIn(token, interrupted)
        not_rerun = next(b for b in bullets if b.startswith("Lần sửa đã xong mà chưa chạy lại"))
        self.assertIn(f"chạy lại {STEPS['verify']} bằng một `{AGENTS['verify']}` mới", not_rerun)
        no_fix = next(b for b in bullets if "và chưa có lần sửa" in b)
        for token in (f"Lần chạy mới nhất trong `{TICKET['verify']}` có lệnh đỏ", "mà `HEAD` của lần chạy đó bằng `HEAD` hiện tại", "sửa theo `Vòng sửa`", "nếu chưa hết giới hạn", "dừng và báo người dùng"):
            with self.subTest(token=token):
                self.assertIn(token, no_fix)
        self.assertNotIn(TICKET['evidence'], no_fix)
        final = resume.split("\n7. ", 1)[1].split("\n8. ", 1)[0]
        final_bullets = [" ".join(b.split()) for b in final.split("\n   - ")[1:]]
        self.assertEqual(len(final_bullets), 1)
        green = next(b for b in final_bullets if b.startswith(f"Lần chạy {STEPS['evidence']} mới nhất có trạng thái {STEPS['evidence']}"))
        self.assertIn("có `HEAD` bằng `HEAD` hiện tại", green)
        self.assertIn("sang `Báo cáo cuối`, không chạy lại", green)
        self.assertIn("`không yêu cầu bằng chứng` mà người dùng giờ yêu cầu video hay ảnh", green)
        self.assertIn("chạy lại B7 từ bước 2", green)
        self.assertNotIn(AGENTS['evidence'], green)
        self.assertIn(f"Không rơi vào trường hợp nào ở trên thì chạy {STEPS['evidence']}; bước 1 của {STEPS['evidence']} verify lại khi cần", " ".join(final.split()))
        self.assertIn(f"Run cũ có `{TICKET['evidence']}` theo khung cũ (bảng trạng thái AC, không có trạng thái {STEPS['evidence']}) thì chạy lại {STEPS['evidence']} theo luật mới", " ".join(final.split()))

    def test_readme_describes_batched_implementers_and_one_verify_and_evidence_run(self):
        """Verify README's step list keeps B4 batches, one fixer per B5 round, one B6 verify run, and a UI-only B7 that grades no AC."""
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertNotIn(f"fixed together by one `{AGENTS['implement']}` after the last round", readme)
        feature = flat(readme.split("\n## Feature Workflow\n", 1)[1].split("\n## ", 1)[0])
        for token in ("about 9 rows per batch by default", "batches run one after another", f"one fresh `{AGENTS['implement']}` fixes the findings", f"a fresh `{AGENTS['verify']}` runs every build and test command once", f"only on a green latest verify ({STEPS['verify']}, or the verify after the {STEPS['review']} fixes) at the current `HEAD`, only when you asked for a video or screenshots and the story has UI", "`không có UI`", "`không yêu cầu bằng chứng` and no emulator is booted early", "whether you asked for a video or screenshots (default: none)", "It grades no acceptance criterion", f"B3-{STEPS['evidence']} then run on their own"):
            with self.subTest(token=token):
                self.assertIn(token, feature)
        self.assertNotIn("max 3 batches", feature)
        for gone in ("checks each AC", "sign-off", "grade the machine", "who grades it", "waiting for checks on N ACs", "a failed AC", "one per step", "reruns every build and test command", "Footprint"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, readme)

    def test_readme_describes_b6_without_finding_check(self):
        """Verify README's B6 step says findings carry evidence and a fix label, no finding check runs, the implementer may reject a finding, the reviewer rates loosened tests and out-of-scope files, unreviewed fix commits are listed, and the Subagents table has no fw-5-review-check."""
        readme = read("README.md")
        feature = flat(readme.split("\n## Feature Workflow\n", 1)[1].split("\n## ", 1)[0])
        b6 = feature.split(f"**{STEPS['review']} ", 1)[1].split(f"**{STEPS['evidence']} ", 1)[0]
        for token in (
            "each finding carries checkable evidence (file:line and the input or scenario that fails, or `thiếu bằng chứng`)",
            "`sửa rõ`",
            "`đổi ý định`",
            "There is no separate finding check",
            "may reject a wrong one with `không sửa` and file:line evidence",
            "Rejected findings and findings without evidence are listed in the final report",
        ):
            with self.subTest(token=token):
                self.assertIn(token, b6)
        for gone in ("tries to disprove each finding", "confirm, unclear, or reject"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, readme)
        for token in ("a deleted, skipped or loosened test is a Blocker and a file outside the requirements is a Major", "`chưa review: <Mốc sửa>..HEAD`"):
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
        for heading in ("## Mặc định", "## Được giữ (chỉ WHY)", "## Không viết", "## Phạm vi", "## Mức độ khi review"):
            self.assertIn(heading, policy)

        self.assertIn("comment-policy.md", read("skills", "solution-brainstorm", "SKILL.md"))
        self.assertIn("comment-policy.md", read("skills", "solution-brainstorm", "templates.md"))
        self.assertIn("COMMENT_POLICY", workflow_text())
        reviewer = read("agents", f"{AGENTS['review']}.md")
        self.assertIn("COMMENT_POLICY", reviewer)
        self.assertNotIn("nhãn/banner", reviewer)
        self.assertIn("comment-policy.md", vi.SHARED_REFERENCE_FILES)
        self.assertIn("comment-policy.md", read("README.md"))

    def test_comment_policy_narrows_kept_list_and_rechecks_old_comments(self):
        """Verify the policy orders WHY replacements, narrows what is kept, rechecks old comments, and names the script."""

        policy = read("skills", "solution-brainstorm", "comment-policy.md")
        sections = {
            heading: policy.split(f"\n{heading}\n", 1)[1].split("\n## ", 1)[0]
            for heading in (
                "## Thay comment WHY",
                "## Được giữ (chỉ WHY)",
                "## Phạm vi",
                "## Mức độ khi review",
                "## Kiểm máy",
            )
        }

        replace = sections["## Thay comment WHY"]
        steps = re.findall(r"(?m)^(\d+)\. (.*)$", replace)
        self.assertEqual([number for number, _ in steps], ["1", "2", "3"])
        for (_, text), token in zip(steps, ("tên", "test fail", "commit message")):
            with self.subTest(token=token):
                self.assertIn(token, text)

        kept = sections["## Được giữ (chỉ WHY)"]
        items = re.findall(r"(?m)^- ", kept)
        self.assertEqual(len(items), 6)
        for token in (
            "Giới hạn ẩn của API/thiết bị",
            "link issue",
            "điều kiện gỡ",
            "License header",
            "Doc API công khai",
            "`TODO` kèm issue",
            "`// pseudo`",
        ):
            with self.subTest(token=token):
                self.assertIn(token, kept)
        for token in ("thứ tự gọi bắt buộc", "yêu cầu thread", "spec, RFC"):
            with self.subTest(token=token):
                self.assertNotIn(token, kept)

        scope = flat(sections["## Phạm vi"])
        self.assertIn("comment có sẵn trong mọi function/block mà diff đổi", scope)
        self.assertIn("không còn đúng", scope)

        severity = sections["## Mức độ khi review"]
        self.assertRegex(severity, r"(?m)^\| Major \| .*stale.*code bị đổi")

        machine = flat(sections["## Kiểm máy"])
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

    def test_skill_file_names_are_case_unique(self):
        """Verify no skill folder has two files whose names differ only by case (they collide on macOS)."""
        for folder in (ROOT_DIR / "skills").iterdir():
            if folder.is_dir():
                names = [p.name.lower() for p in folder.iterdir()]
                self.assertEqual(len(names), len(set(names)), folder.name)


if __name__ == "__main__":
    unittest.main()
