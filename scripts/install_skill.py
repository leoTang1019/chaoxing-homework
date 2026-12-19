#!/usr/bin/env python3
"""Install this Agent Skill into a supported agent's user or project skill directory."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

SKILL_NAME = "chaoxing-homework"
REPO_ROOT = Path(__file__).resolve().parent.parent

TARGETS = {
    "codex": {
        "user": Path.home() / ".codex" / "skills",
        "project": Path(".codex") / "skills",
    },
    "claude": {
        "user": Path.home() / ".claude" / "skills",
        "project": Path(".claude") / "skills",
    },
    "agents": {
        "user": Path.home() / ".agents" / "skills",
        "project": Path(".agents") / "skills",
    },
    "copilot": {
        "user": Path.home() / ".copilot" / "skills",
        "project": Path(".github") / "skills",
    },
    "gemini": {
        "user": Path.home() / ".gemini" / "skills",
        "project": Path(".gemini") / "skills",
    },
    "opencode": {
        "user": Path.home() / ".config" / "opencode" / "skills",
        "project": Path(".opencode") / "skills",
    },
    "cursor": {
        "user": None,
        "project": Path(".cursor") / "skills",
    },
}

PACKAGE_FILES = {"SKILL.md", "README.md", "LICENSE", "requirements.txt", "references", "agents", "scripts"}


def ignore_local_files(directory, names):
    if Path(directory).resolve() == REPO_ROOT:
        return set(names) - PACKAGE_FILES
    return shutil.ignore_patterns("__pycache__", "*.pyc", "*.html", "*.json", "*.js", "*.xlsx", "*.docx")(directory, names)


def remove_existing(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def install(target: str, scope: str, project_dir: Path, force: bool, link: bool) -> Path:
    if target not in TARGETS:
        raise ValueError(f"unsupported target: {target}")
    base = TARGETS[target][scope]
    if base is None:
        raise ValueError(f"target {target!r} does not support scope {scope!r}")

    if scope == "project":
        base = project_dir.resolve() / base
    destination = base / SKILL_NAME

    if destination.resolve() == REPO_ROOT or destination.resolve() in REPO_ROOT.parents:
        raise ValueError("源目录与目标目录相同，已跳过安装。")
    if destination.exists() or destination.is_symlink():
        if not force:
            raise FileExistsError(
                f"destination already exists: {destination} (use --force to replace it)"
            )
        remove_existing(destination)

    base.mkdir(parents=True, exist_ok=True)
    if link:
        try:
            os.symlink(REPO_ROOT, destination, target_is_directory=True)
        except OSError as exc:
            raise RuntimeError(
                f"could not create symlink at {destination}: {exc}; retry without --link"
            ) from exc
    else:
        shutil.copytree(REPO_ROOT, destination, ignore=ignore_local_files)
    return destination


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=sorted(TARGETS))
    parser.add_argument("--scope", choices=("user", "project"), default="user")
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=Path.cwd(),
        help="Project root used with --scope project (default: current directory)",
    )
    parser.add_argument("--force", action="store_true", help="Replace an existing installation")
    parser.add_argument("--link", action="store_true", help="Create a symlink instead of copying")
    args = parser.parse_args()

    try:
        destination = install(
            args.target,
            args.scope,
            args.project_dir,
            args.force,
            args.link,
        )
    except (FileExistsError, RuntimeError, ValueError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        return 1

    print(f"Installed {SKILL_NAME} for {args.target} ({args.scope}) -> {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
