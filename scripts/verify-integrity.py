#!/usr/bin/env python3
"""
Zero-dependency semantic and structural integrity verification script.
Validates:
1. Version synchronization between plugin.json and marketplace.json (and optional git tag).
2. Subagent references between skills and agents/.
3. Least-privilege tool isolation for review and verify subagents (no Edit or Write tool).
4. Token budget guardrails for subagent frontmatter descriptions (<= 40 words).
5. Size budget for model-invocable skill descriptions (<= 400 characters).
6. Hook configuration: hooks/hooks.json is valid and its scripts exist and are executable.
7. Shared reference files that skills/agents point to actually exist.
8. No GitHub Actions workflow is triggered by pull_request_target.
9. Subagent `skills:` frontmatter matches the role table and names real skills/<name>/SKILL.md.
10. No Vietnamese text in skills/, agents/ and README.md.

Usage:
  python3 scripts/verify-integrity.py
  python3 scripts/verify-integrity.py --check-tag v1.0.0
"""

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path


def parse_frontmatter(content: str) -> dict:
    """
    Safely extract YAML frontmatter from markdown content without external dependencies.
    Supports scalars, folded scalars (>), literal scalars (|), and string lists (- item).
    """
    if not content.startswith("---"):
        return {}
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}
    fm_text = parts[1]

    data = {}
    lines = fm_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" in line and not line.startswith(" ") and not line.startswith("\t"):
            key, _, val = line.partition(":")
            key = key.strip()
            val = val.strip()

            if val in (">", "|"):
                i += 1
                multi_lines = []
                while i < len(lines) and (
                    lines[i].startswith("  ")
                    or lines[i].startswith("\t")
                    or not lines[i].strip()
                ):
                    if lines[i].strip():
                        multi_lines.append(lines[i].strip())
                    i += 1
                data[key] = " ".join(multi_lines)
                continue
            elif not val:
                i += 1
                items = []
                while i < len(lines) and (
                    lines[i].startswith("  ")
                    or lines[i].startswith("\t")
                    or lines[i].strip().startswith("- ")
                ):
                    s = lines[i].strip()
                    if s.startswith("- "):
                        items.append(s[2:].strip())
                    i += 1
                data[key] = items
                continue
            else:
                data[key] = val
                i += 1
                continue
        i += 1
    return data


def find_repo_root() -> Path:
    """Locate the repository root directory."""
    current = Path(__file__).resolve().parent
    while current != current.parent:
        if (current / ".git").exists() or (current / ".claude-plugin").exists():
            return current
        current = current.parent
    return Path.cwd()


def check_version_sync(repo_root: Path, check_tag: str = None) -> bool:
    """
    Check that versions in plugin.json and marketplace.json match.
    Optionally check that both match an expected git tag.
    """
    print("[INFO] Running Version Synchronization Check...")
    plugin_path = repo_root / ".claude-plugin" / "plugin.json"
    marketplace_path = repo_root / ".claude-plugin" / "marketplace.json"

    if not plugin_path.exists():
        print(f"[FAIL] Missing plugin manifest at: {plugin_path}")
        return False
    if not marketplace_path.exists():
        print(f"[FAIL] Missing marketplace manifest at: {marketplace_path}")
        return False

    try:
        with open(plugin_path, "r", encoding="utf-8") as f:
            plugin_data = json.load(f)
    except Exception as e:
        print(f"[FAIL] Error parsing {plugin_path}: {e}")
        return False

    try:
        with open(marketplace_path, "r", encoding="utf-8") as f:
            marketplace_data = json.load(f)
    except Exception as e:
        print(f"[FAIL] Error parsing {marketplace_path}: {e}")
        return False

    plugin_version = plugin_data.get("version")
    if not plugin_version:
        print("[FAIL] Missing 'version' field in plugin.json")
        return False

    plugin_name = plugin_data.get("name")
    if not plugin_name:
        print("[FAIL] Missing 'name' field in plugin.json")
        return False

    plugins_list = marketplace_data.get("plugins", [])
    if not plugins_list:
        print("[FAIL] Missing or empty 'plugins' array in marketplace.json")
        return False

    marketplace_version = None
    for entry in plugins_list:
        if isinstance(entry, dict) and entry.get("name") == plugin_name:
            marketplace_version = entry.get("version")
            break

    if marketplace_version is None:
        print(
            f"[FAIL] Plugin '{plugin_name}' declared in plugin.json not found in marketplace.json"
        )
        return False

    if plugin_version != marketplace_version:
        print(
            f"[FAIL] Version mismatch: plugin.json={plugin_version} vs marketplace.json={marketplace_version}"
        )
        return False

    print(f"[PASS] Version synchronized: {plugin_version} (plugin.json == marketplace.json)")

    if check_tag:
        tag_to_check = check_tag
        if "--" in tag_to_check:
            tag_plugin, _, tag_ver = tag_to_check.partition("--")
            if tag_plugin != plugin_name:
                print(
                    f"[FAIL] Git tag '{check_tag}' plugin prefix '{tag_plugin}' does not match plugin name '{plugin_name}'"
                )
                return False
            tag_to_check = tag_ver

        expected_version = tag_to_check[1:] if tag_to_check.startswith("v") else tag_to_check
        if plugin_version != expected_version:
            print(
                f"[FAIL] Git tag '{check_tag}' (normalized '{expected_version}') does not match manifest version '{plugin_version}'"
            )
            return False
        print(f"[PASS] Tag version '{check_tag}' matches manifest version '{plugin_version}'")

    return True


def check_agent_references(repo_root: Path) -> bool:
    """
    Check that all subagent references in skills/*/SKILL.md have a corresponding
    definition file in agents/<agent-name>.md.
    """
    print("[INFO] Running Subagent Reference Integrity Check...")
    skills_dir = repo_root / "skills"
    agents_dir = repo_root / "agents"

    if not skills_dir.exists():
        print(f"[FAIL] Skills directory not found: {skills_dir}")
        return False
    if not agents_dir.exists():
        print(f"[FAIL] Agents directory not found: {agents_dir}")
        return False

    skill_files = list(skills_dir.glob("*/SKILL.md"))
    if not skill_files:
        print("[FAIL] No skill files found in skills/*/SKILL.md")
        return False

    # Collect existing agent definitions
    existing_agents = set()
    for agent_file in agents_dir.glob("*.md"):
        existing_agents.add(agent_file.stem)

    all_valid = True
    total_refs = 0

    for skill_file in skill_files:
        skill_rel = skill_file.relative_to(repo_root)
        try:
            content = skill_file.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[FAIL] Could not read {skill_rel}: {e}")
            all_valid = False
            continue

        referenced_agents = sorted(
            set(re.findall(r"`([a-z]+-[0-9]+-[a-z0-9-]+)`", content))
        )
        if not referenced_agents:
            print(f"[WARN] No subagent references found in {skill_rel}")
            continue

        for agent_name in referenced_agents:
            total_refs += 1
            if agent_name not in existing_agents:
                print(
                    f"[FAIL] {skill_rel} references nonexistent agent '{agent_name}' (expected agents/{agent_name}.md)"
                )
                all_valid = False
            else:
                agent_path = agents_dir / f"{agent_name}.md"
                agent_content = agent_path.read_text(encoding="utf-8")
                fm = parse_frontmatter(agent_content)
                declared_name = fm.get("name")
                if declared_name != agent_name:
                    print(
                        f"[FAIL] Agent file agents/{agent_name}.md declares name '{declared_name}', expected '{agent_name}'"
                    )
                    all_valid = False

    if all_valid:
        print(
            f"[PASS] All {total_refs} subagent references across {len(skill_files)} skills are valid and exist in agents/"
        )
    return all_valid


def check_read_only_tool_isolation(repo_root: Path) -> bool:
    """
    Check that read-only subagents, review (e.g., fw-6-review) and verify
    (e.g., fw-5-verify), adhere to the least privilege principle and MUST NOT
    declare the Edit or Write tool. At least one review subagent must exist.
    """
    print("[INFO] Running Least Privilege Tool Isolation Audit...")
    agents_dir = repo_root / "agents"
    if not agents_dir.exists():
        print(f"[FAIL] Agents directory not found: {agents_dir}")
        return False

    review_agents = list(agents_dir.glob("*-review*.md"))
    if not review_agents:
        print("[FAIL] No review subagent definitions found (*-review*.md)")
        return False

    read_only_agents = [(f, "review") for f in review_agents]
    read_only_agents += [(f, "verify") for f in agents_dir.glob("*-verify*.md")]

    all_valid = True
    for agent_file, kind in read_only_agents:
        agent_rel = agent_file.relative_to(repo_root)
        try:
            content = agent_file.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[FAIL] Could not read {agent_rel}: {e}")
            all_valid = False
            continue

        fm = parse_frontmatter(content)
        tools = fm.get("tools", [])

        if isinstance(tools, str):
            tools = [t.strip() for t in tools.split(",") if t.strip()]

        forbidden = [t for t in ("Edit", "Write") if t in tools]
        if forbidden:
            print(
                f"[FAIL] Security violation in {agent_rel}: {kind} subagent must not declare {', '.join(forbidden)}"
            )
            all_valid = False
        else:
            print(
                f"[PASS] {agent_rel}: tools properly isolated ({', '.join(tools)})"
            )

    return all_valid


def check_token_budgets(repo_root: Path, max_words: int = 40) -> bool:
    """
    Check that all subagent descriptions in YAML frontmatter do not exceed
    the token budget limit (default 40 words).
    """
    print(f"[INFO] Running Subagent Description Token Budget Check (limit: {max_words} words)...")
    agents_dir = repo_root / "agents"
    if not agents_dir.exists():
        print(f"[FAIL] Agents directory not found: {agents_dir}")
        return False

    agent_files = sorted(list(agents_dir.glob("*.md")))
    if not agent_files:
        print("[FAIL] No agent markdown files found in agents/")
        return False

    all_valid = True
    for agent_file in agent_files:
        agent_rel = agent_file.relative_to(repo_root)
        try:
            content = agent_file.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[FAIL] Could not read {agent_rel}: {e}")
            all_valid = False
            continue

        fm = parse_frontmatter(content)
        description = fm.get("description", "")
        if not description:
            print(f"[FAIL] {agent_rel}: missing 'description' in YAML frontmatter")
            all_valid = False
            continue

        words = description.split()
        word_count = len(words)

        if word_count > max_words:
            print(
                f"[FAIL] {agent_rel}: description exceeded token budget ({word_count} words > {max_words} words max)"
            )
            all_valid = False
        else:
            print(
                f"[PASS] {agent_rel}: {word_count}/{max_words} words"
            )

    if all_valid:
        print(
            f"[PASS] All {len(agent_files)} subagent descriptions are within token budget limits"
        )
    return all_valid


def check_skill_description_budget(repo_root: Path, max_chars: int = 400) -> bool:
    """
    Check that every model-invocable skill description fits in max_chars
    Unicode characters. Skills with disable-model-invocation: true are
    skipped because their description is not loaded into the session.
    """
    print(f"[INFO] Running Skill Description Budget Check (limit: {max_chars} chars)...")
    all_valid = True
    for skill_file in sorted((repo_root / "skills").glob("*/SKILL.md")):
        skill_rel = skill_file.relative_to(repo_root)
        try:
            content = skill_file.read_text(encoding="utf-8")
        except Exception as e:
            print(f"[FAIL] Could not read {skill_rel}: {e}")
            all_valid = False
            continue

        fm = parse_frontmatter(content)
        if str(fm.get("disable-model-invocation", "")).lower() == "true":
            print(f"[SKIP] {skill_rel}: disable-model-invocation")
            continue

        description = fm.get("description", "")
        if not isinstance(description, str):
            print(f"[FAIL] {skill_rel}: description is not a string")
            all_valid = False
            continue
        if not description:
            print(f"[FAIL] {skill_rel}: missing 'description' in YAML frontmatter")
            all_valid = False
            continue

        length = len(description)
        if length > max_chars:
            print(f"[FAIL] {skill_rel}: description {length} chars > {max_chars} chars max")
            all_valid = False
        else:
            print(f"[PASS] {skill_rel}: {length}/{max_chars} chars")
    return all_valid


def check_hooks(repo_root: Path) -> bool:
    """
    Check that hooks/hooks.json is well-formed and that every script it
    references via ${CLAUDE_PLUGIN_ROOT} exists and is executable.
    """
    hooks_file = repo_root / "hooks" / "hooks.json"
    if not hooks_file.exists():
        print("[SKIP] hooks/hooks.json not found")
        return True

    try:
        config = json.loads(hooks_file.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        print(f"[FAIL] hooks/hooks.json is not valid JSON: {e}")
        return False

    events = config.get("hooks") if isinstance(config, dict) else None
    if not isinstance(events, dict):
        print("[FAIL] hooks/hooks.json must have a top-level 'hooks' object")
        return False

    all_valid = True
    script_pattern = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"'\s]+)")
    hook_count = 0
    for event, entries in events.items():
        if not isinstance(entries, list) or not all(
            isinstance(e, dict) and isinstance(e.get("hooks"), list) for e in entries
        ):
            print(f"[FAIL] hooks/hooks.json: event '{event}' must be a list of entries with a 'hooks' list")
            all_valid = False
            continue
        for entry in entries:
            for hook in entry["hooks"]:
                if not isinstance(hook, dict) or hook.get("type") != "command":
                    continue
                hook_count += 1
                command = hook.get("command", "")
                match = script_pattern.search(command) if isinstance(command, str) else None
                if not match:
                    print(f"[FAIL] hooks/hooks.json: {event} command must reference ${{CLAUDE_PLUGIN_ROOT}}/<script>")
                    all_valid = False
                    continue
                script = repo_root / match.group(1)
                if not script.is_file():
                    print(f"[FAIL] hooks/hooks.json: {event} script not found: {match.group(1)}")
                    all_valid = False
                elif not os.access(script, os.X_OK):
                    print(f"[FAIL] hooks/hooks.json: {event} script is not executable: {match.group(1)}")
                    all_valid = False

    if all_valid:
        print(f"[PASS] hooks/hooks.json: {hook_count} command hook(s) reference executable scripts")
    return all_valid


SHARED_REFERENCE_FILES = {
    "legacy-refactoring/SKILL.md": "skills/legacy-refactoring/SKILL.md",
    "legacy-refactoring/techniques.md": "skills/legacy-refactoring/techniques.md",
    "legacy-refactoring/references.md": "skills/legacy-refactoring/references.md",
    "comment-policy.md": "skills/solution-brainstorm/comment-policy.md",
    "performance-policy.md": "skills/solution-brainstorm/performance-policy.md",
    "comment-check.sh": "skills/solution-brainstorm/comment-check.sh",
    "standards-lookup.md": "skills/solution-brainstorm/standards-lookup.md",
    "direct-implement.md": "skills/solution-brainstorm/direct-implement.md",
    "plan-mode-handoff.md": "skills/solution-brainstorm/plan-mode-handoff.md",
    "questions.md": "skills/requirements-interview/questions.md",
    "ticket-dir.md": "skills/feature-workflow/ticket-dir.md",
    "deliverable-routing.md": "skills/feature-workflow/deliverable-routing.md",
    "resume.md": "skills/feature-workflow/resume.md",
    "plan-mode.md": "skills/feature-workflow/plan-mode.md",
    "agreed-requirements.md": "skills/feature-workflow/agreed-requirements.md",
    "chosen-solution.md": "skills/feature-workflow/chosen-solution.md",
    "test-expectation-change.md": "skills/feature-workflow/test-expectation-change.md",
    "blocker-decision.md": "skills/feature-workflow/blocker-decision.md",
    "story-size.md": "skills/feature-workflow/story-size.md",
    "coordinator.md": "skills/feature-workflow/coordinator.md",
    "run-time.md": "skills/feature-workflow/run-time.md",
    "run-commands.sh": "skills/feature-workflow/run-commands.sh",
    "baseline.md": "skills/feature-workflow/baseline.md",
    "b4-code.md": "skills/feature-workflow/b4-code.md",
    "b5-verify.md": "skills/feature-workflow/b5-verify.md",
    "b6-review.md": "skills/feature-workflow/b6-review.md",
    "b7-evidence.md": "skills/feature-workflow/b7-evidence.md",
    "lenses.md": "skills/solution-brainstorm/lenses.md",
    "evidence-domains.md": "skills/distill-expertise/evidence-domains.md",
    "knowledge-filters.md": "skills/distill-expertise/knowledge-filters.md",
}
SCANNED_GLOBS = ("skills/*/*.md", "agents/*.md")


def check_catalog_references(repo_root: Path) -> bool:
    """
    Check that every shared reference file mentioned by a skill or agent
    exists at its registered location.
    """
    print("[INFO] Running Shared Catalog Reference Check...")
    all_valid = True
    contents = {}
    for pattern in SCANNED_GLOBS:
        for md_file in sorted(repo_root.glob(pattern)):
            try:
                contents[md_file] = md_file.read_text(encoding="utf-8")
            except Exception as e:
                print(f"[FAIL] Could not read {md_file.relative_to(repo_root)}: {e}")
                all_valid = False

    for name, rel_path in SHARED_REFERENCE_FILES.items():
        target = repo_root / rel_path
        referrers = [
            md_file.relative_to(repo_root)
            for md_file, content in contents.items()
            if md_file != target and name in content
        ]

        if referrers and not target.is_file():
            listed = ", ".join(str(r) for r in referrers)
            print(f"[FAIL] {rel_path} is referenced by {listed} but does not exist")
            all_valid = False
        else:
            print(f"[PASS] {name}: {len(referrers)} referrer(s), catalog consistent")
    return all_valid


STANDARD_SKILLS = ["android-standards", "kmp-standards", "legacy-refactoring"]
ROLE_SKILLS = {
    "fw-3-plan": STANDARD_SKILLS,
    "fw-4-implement": STANDARD_SKILLS + ["atomic-commit"],
    "fw-6-review": STANDARD_SKILLS,
}


def check_agent_skills(repo_root: Path, role_skills: dict = None) -> bool:
    """
    Check that each role agent preloads exactly its skills (frontmatter `skills:`)
    and that every preloaded name matches a skills/<name>/SKILL.md in the repo,
    since an unresolved name is skipped silently at runtime.
    """
    print("[INFO] Running Agent Preloaded Skills Check...")
    role_skills = ROLE_SKILLS if role_skills is None else role_skills
    agents_dir = repo_root / "agents"
    all_valid = True

    for agent_name, expected in role_skills.items():
        agent_file = agents_dir / f"{agent_name}.md"
        if not agent_file.is_file():
            print(f"[FAIL] agents/{agent_name}.md not found")
            all_valid = False
            continue
        skills = parse_frontmatter(agent_file.read_text(encoding="utf-8")).get("skills", [])
        if skills != expected:
            print(f"[FAIL] agents/{agent_name}.md: skills {skills} != expected {expected}")
            all_valid = False
        else:
            print(f"[PASS] agents/{agent_name}.md: skills match role ({', '.join(expected)})")

    for agent_file in sorted(agents_dir.glob("*.md")):
        skills = parse_frontmatter(agent_file.read_text(encoding="utf-8")).get("skills", [])
        for skill in skills:
            if not (repo_root / "skills" / skill / "SKILL.md").is_file():
                print(f"[FAIL] agents/{agent_file.name}: preloaded skill '{skill}' has no skills/{skill}/SKILL.md")
                all_valid = False
    return all_valid


RETURN_HEADING = "## Return"
RETURN_FRAME = (
    "`Status: done | failed <reason> | error <reason>`",
    "`Facts: <at most 5 lines, file:line when there is one>`",
    "`File: <absolute path in DIR, or none>`",
)


def section(content: str, heading: str) -> str:
    """Return the block from the `heading` line up to the next `## ` heading or the end, or "" when absent."""
    lines = content.splitlines(keepends=True)
    for start, line in enumerate(lines):
        if line.rstrip("\n") == heading:
            end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
            return "".join(lines[start:end])
    return ""


def check_return_frame(repo_root: Path) -> bool:
    """
    Check that every agents/fw-*.md has a `## Return` section with the shared
    frame lines, so the coordinator session parses every fw agent the same way.
    """
    print("[INFO] Running Agent Return Frame Check...")
    all_valid = True
    for agent_file in sorted((repo_root / "agents").glob("fw-*.md")):
        block = section(agent_file.read_text(encoding="utf-8"), RETURN_HEADING)
        missing = [line for line in RETURN_FRAME if line not in block]
        if not block or missing:
            print(f"[FAIL] agents/{agent_file.name}: '{RETURN_HEADING}' missing or lacks {missing}")
            all_valid = False
    if all_valid:
        print("[PASS] every fw-* agent has the shared return frame")
    return all_valid


COORDINATOR_HEADING = "## The main session is the coordinator"
COORDINATOR_LINK = "[`coordinator.md`](coordinator.md) (`${CLAUDE_SKILL_DIR}/coordinator.md`)"
COORDINATOR_RULES = (
    "only asks the user, hands work to subagents, records state in `DIR`, and reports",
    "`git status --porcelain`",
    "`git log --oneline`",
    "`git diff --name-only`",
    "does not read source",
    "does not read `git diff` content",
    "does not edit code",
    "does not run builds or tests",
    "does not load standards skills",
)


def check_coordinator_rules(repo_root: Path) -> bool:
    """
    Check that feature-workflow SKILL.md keeps every coordinator rule and links
    coordinator.md, and that coordinator.md names every fw-* agent and the
    shared return frame.
    """
    print("[INFO] Running Coordinator Rules Check...")
    folder = repo_root / "skills" / "feature-workflow"
    skill_file = folder / "SKILL.md"
    if not skill_file.is_file():
        print("[FAIL] skills/feature-workflow/SKILL.md is missing")
        return False
    block = " ".join(section(skill_file.read_text(encoding="utf-8"), COORDINATOR_HEADING).split())
    all_valid = True
    if not block:
        print(f"[FAIL] SKILL.md lacks the '{COORDINATOR_HEADING}' section")
        return False
    for token in (*COORDINATOR_RULES, COORDINATOR_LINK):
        if token not in block:
            print(f"[FAIL] SKILL.md coordinator section lacks: {token}")
            all_valid = False
    table_file = folder / "coordinator.md"
    if not table_file.is_file():
        print("[FAIL] skills/feature-workflow/coordinator.md is missing")
        return False
    table = " ".join(table_file.read_text(encoding="utf-8").split())
    agents = [f.stem for f in sorted((repo_root / "agents").glob("fw-*.md"))]
    for needed in (*(f"`{name}`" for name in agents), *RETURN_FRAME):
        if needed not in table:
            print(f"[FAIL] coordinator.md lacks: {needed}")
            all_valid = False
    if all_valid:
        print("[PASS] SKILL.md has the coordinator rules and coordinator.md has the table and return frame")
    return all_valid


FORBIDDEN_WORKFLOW_TRIGGERS = ("pull_request_target",)
WORKFLOW_GLOBS = (".github/workflows/*.yml", ".github/workflows/*.yaml")
YAML_COMMENT = re.compile(r"(^|\s)#.*$")
ON_KEY = re.compile(r"""^['"]?on['"]?\s*:(.*)$""")


def _forbidden_triggers_in(line: str) -> list:
    line = YAML_COMMENT.sub("", line).rstrip()
    found = []
    for trigger in FORBIDDEN_WORKFLOW_TRIGGERS:
        as_key_or_item = re.match(rf"""^\s*(?:-\s*)?['"]?{trigger}['"]?\s*:?$""", line)
        on_value = ON_KEY.match(line)
        in_on_value = on_value and re.search(rf"\b{trigger}\b", on_value.group(1))
        if as_key_or_item or in_on_value:
            found.append(trigger)
    return found


def check_workflow_triggers(repo_root: Path) -> bool:
    """
    Check that no GitHub Actions workflow uses a forbidden trigger.
    GitHub blocks pull_request_target by default in public repositories since
    2026-12-02, so such a workflow ends in startup_failure and a required check
    never reports.
    """
    print("[INFO] Running Workflow Trigger Check...")
    workflows = sorted(f for pattern in WORKFLOW_GLOBS for f in repo_root.glob(pattern))
    all_valid = True
    for workflow in workflows:
        rel = workflow.relative_to(repo_root)
        for number, line in enumerate(workflow.read_text(encoding="utf-8").splitlines(), 1):
            for trigger in _forbidden_triggers_in(line):
                print(f"[FAIL] {rel}:{number} uses the forbidden trigger '{trigger}'; use pull_request, plus workflow_run for write access")
                all_valid = False
    if all_valid:
        print(f"[PASS] {len(workflows)} workflow(s) use no forbidden trigger")
    return all_valid


VIETNAMESE = re.compile(
    "[\u00c0-\u00c3\u00c8-\u00ca\u00cc\u00cd\u00d2-\u00d5\u00d9\u00da\u00dd"
    "\u00e0-\u00e3\u00e8-\u00ea\u00ec\u00ed\u00f2-\u00f5\u00f9\u00fa\u00fd"
    "\u0102\u0103\u0110\u0111\u0128\u0129\u0168\u0169\u01a0\u01a1\u01af\u01b0\u1ea0-\u1ef9"
    "\u0300\u0301\u0303\u0309\u0323]"
)
ENGLISH_ONLY_NAMES = ("Di\u00e1taxis",)


def check_english_only(repo_root: Path) -> bool:
    """
    Check that skills/, agents/ and README.md hold no Vietnamese text.
    Lines are NFC-normalized first. Proper names in ENGLISH_ONLY_NAMES are allowed.
    """
    print("[INFO] Running English Only Check...")
    files = sorted(
        path
        for folder in ("skills", "agents")
        for path in (repo_root / folder).rglob("*")
        if path.is_file() and not path.name.startswith(".")
    )
    readme = repo_root / "README.md"
    if readme.is_file():
        files.append(readme)

    all_valid = True
    for path in files:
        rel = path.relative_to(repo_root)
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as error:
            print(f"[FAIL] {rel}: cannot read as UTF-8: {error}")
            all_valid = False
            continue
        for number, line in enumerate(lines, 1):
            line = unicodedata.normalize("NFC", line)
            for name in ENGLISH_ONLY_NAMES:
                line = line.replace(name, "")
            if VIETNAMESE.search(line):
                print(f"[FAIL] {rel}:{number}: Vietnamese text")
                all_valid = False
    if all_valid:
        print(f"[PASS] {len(files)} file(s) hold no Vietnamese text")
    return all_valid


def main():
    parser = argparse.ArgumentParser(
        description="Verify semantic and structural integrity of Claude Workflow plugin."
    )
    parser.add_argument(
        "--repo-root",
        type=str,
        default=None,
        help="Path to repository root (auto-detected if omitted)",
    )
    parser.add_argument(
        "--check-tag",
        type=str,
        default=None,
        help="Git tag to verify against manifest versions (e.g., v1.0.0)",
    )
    args = parser.parse_args()

    if args.repo_root:
        repo_root = Path(args.repo_root).resolve()
    else:
        repo_root = find_repo_root()

    print(f"[INFO] Target repository root: {repo_root}")

    checks = [
        ("Version Synchronization", lambda: check_version_sync(repo_root, args.check_tag)),
        ("Subagent References", lambda: check_agent_references(repo_root)),
        ("Least Privilege Tool Isolation", lambda: check_read_only_tool_isolation(repo_root)),
        ("Token Budget Guardrails", lambda: check_token_budgets(repo_root)),
        ("Skill Description Budget", lambda: check_skill_description_budget(repo_root)),
        ("Hook Configuration", lambda: check_hooks(repo_root)),
        ("Shared Catalog References", lambda: check_catalog_references(repo_root)),
        ("Workflow Triggers", lambda: check_workflow_triggers(repo_root)),
        ("Agent Preloaded Skills", lambda: check_agent_skills(repo_root)),
        ("Agent Return Frame", lambda: check_return_frame(repo_root)),
        ("Coordinator Rules", lambda: check_coordinator_rules(repo_root)),
        ("English Only", lambda: check_english_only(repo_root)),
    ]

    failed_checks = []
    for name, check_fn in checks:
        print("-" * 60)
        success = check_fn()
        if not success:
            failed_checks.append(name)

    print("=" * 60)
    if failed_checks:
        print(f"[SUMMARY] FAILED: {len(failed_checks)} check(s) failed:")
        for name in failed_checks:
            print(f"  - {name}")
        sys.exit(1)
    else:
        print("[SUMMARY] PASSED: All integrity checks passed successfully.")
        sys.exit(0)


if __name__ == "__main__":
    main()
