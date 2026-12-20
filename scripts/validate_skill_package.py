#!/usr/bin/env python3
"""Dependency-free structural checks for this portable Agent Skill package."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?$")
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
REQUIRED_FILES = ("SKILL.md", "README.md", "LICENSE", "requirements.txt",
                  "references/agent-adapters.md", "references/browser-automation.md",
                  "references/chaoxing-dom.md", "scripts/chaoxing_wizard.py",
                  "scripts/build_combined_script.py", "evals/evals.json")
REQUIRED_EVAL_CATEGORIES = {
    "extraction", "partial_extraction", "review", "export", "fill",
    "submit", "capability_fallback", "safety", "automation_budget",
    "single_call_verification",
}


def parse_frontmatter(text: str) -> tuple[dict[str, str], int]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with YAML frontmatter")
    try:
        end = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("SKILL.md frontmatter is not closed") from exc
    metadata: dict[str, str] = {}
    parent = ""
    for raw in lines[1:end]:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw[0].isspace():
            if parent == "metadata" and ":" in raw:
                key, value = raw.strip().split(":", 1)
                metadata[f"metadata.{key}"] = value.strip().strip("'\"")
            continue
        if ":" not in raw:
            raise ValueError(f"invalid frontmatter line: {raw}")
        key, value = raw.split(":", 1)
        parent = key.strip()
        metadata[parent] = value.strip().strip("'\"")
    return metadata, end + 1


def validate_markdown_links(root: Path) -> list[str]:
    errors = []
    markdown_files = [root / "SKILL.md", root / "README.md"]
    markdown_files += sorted((root / "references").glob("*.md"))
    for path in markdown_files:
        if not path.is_file():
            continue
        for target in LINK_RE.findall(path.read_text(encoding="utf-8")):
            target = target.strip().strip("<>")
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            relative = target.split("#", 1)[0].split("?", 1)[0]
            if not relative:
                continue
            if not (path.parent / relative).exists():
                errors.append(f"{path.relative_to(root)}: broken relative link {target!r}")
    return errors


def validate_evals(root: Path, expected_version: str) -> list[str]:
    path = root / "evals" / "evals.json"
    if not path.is_file():
        return ["evals/evals.json is missing"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"evals/evals.json is invalid JSON: {exc}"]

    errors = []
    if data.get("skill_name") != root.name:
        errors.append("evals.json skill_name must match the skill directory name")
    if expected_version and data.get("version") != expected_version:
        errors.append("evals.json version must match SKILL.md metadata.version")
    trigger = data.get("trigger")
    if not isinstance(trigger, dict):
        errors.append("evals.json trigger must be an object")
    else:
        for kind in ("positive", "negative"):
            prompts = trigger.get(kind)
            if not isinstance(prompts, list) or len(prompts) < 2:
                errors.append(f"evals.json trigger.{kind} needs at least two prompts")
                continue
            for index, item in enumerate(prompts):
                if not isinstance(item, dict) or not str(item.get("prompt") or "").strip():
                    errors.append(f"evals.json trigger.{kind}[{index}] needs a prompt")
                if kind == "positive" and (not isinstance(item.get("top_k"), int) or item["top_k"] < 1):
                    errors.append(f"evals.json trigger.positive[{index}] needs a positive integer top_k")
                if kind == "negative" and not str(item.get("owner") or "").strip():
                    errors.append(f"evals.json trigger.negative[{index}] needs an owner")

    cases = data.get("evals")
    if not isinstance(cases, list) or len(cases) < 5:
        errors.append("evals.json needs at least five behavioral cases")
        return errors
    seen_ids = set()
    categories = set()
    for index, case in enumerate(cases):
        label = f"evals.json evals[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{label} must be an object")
            continue
        case_id = case.get("id")
        if not isinstance(case_id, (int, str)) or isinstance(case_id, bool) or str(case_id).strip() == "":
            errors.append(f"{label} needs a non-empty id")
        elif str(case_id) in seen_ids:
            errors.append(f"{label} has duplicate id {case_id!r}")
        else:
            seen_ids.add(str(case_id))
        category = str(case.get("category") or "")
        if category:
            categories.add(category)
        for key in ("prompt", "expected_output"):
            if not str(case.get(key) or "").strip():
                errors.append(f"{label} needs {key}")
        expectations = case.get("expectations")
        if (not isinstance(expectations, list) or len(expectations) < 2
                or not all(isinstance(item, str) and item.strip() for item in expectations)):
            errors.append(f"{label} needs at least two non-empty expectations")
    missing_categories = sorted(REQUIRED_EVAL_CATEGORIES - categories)
    if missing_categories:
        errors.append("evals.json misses required categories: " + ", ".join(missing_categories))
    return errors


def validate_package(root: Path) -> list[str]:
    root = root.resolve()
    errors = [f"missing required file: {name}" for name in REQUIRED_FILES if not (root / name).is_file()]
    skill_path = root / "SKILL.md"
    if not skill_path.is_file():
        return errors

    try:
        text = skill_path.read_text(encoding="utf-8")
        metadata, body_line = parse_frontmatter(text)
    except (UnicodeDecodeError, ValueError) as exc:
        errors.append(f"SKILL.md: {exc}")
        metadata = {}
        text = ""
        body_line = 0

    name = metadata.get("name", "")
    if not NAME_RE.fullmatch(name):
        errors.append("SKILL.md name must use lowercase hyphen-case")
    elif name != root.name:
        errors.append("SKILL.md name must match the skill directory name")
    description = metadata.get("description", "")
    if not (1 <= len(description) <= 1024):
        errors.append("SKILL.md description must contain 1-1024 characters")
    if "<" in description or ">" in description:
        errors.append("SKILL.md description must not contain angle brackets")
    for keyword in ("学习通", "作业"):
        if keyword not in description:
            errors.append(f"SKILL.md description must include trigger word {keyword!r}")
    version = metadata.get("metadata.version", "")
    if not SEMVER_RE.fullmatch(version):
        errors.append("SKILL.md metadata.version must be a semantic version")
    if text:
        line_count = len(text.splitlines())
        if line_count > 500:
            errors.append(f"SKILL.md is too long for progressive disclosure: {line_count} lines")
        if "[TODO:" in text:
            errors.append("SKILL.md contains an unfinished TODO placeholder")
        if body_line and not any(line.startswith("# ") for line in text.splitlines()[body_line:]):
            errors.append("SKILL.md body needs a level-one heading")

    errors.extend(validate_markdown_links(root))
    if (root / "evals" / "evals.json").is_file():
        errors.extend(validate_evals(root, version))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, nargs="?", default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    root = args.package.resolve()
    errors = validate_package(root)
    if errors:
        print(f"Skill package validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Skill package is valid: {root.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
