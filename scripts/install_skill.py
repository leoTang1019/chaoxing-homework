#!/usr/bin/env python3
"""Install this Agent Skill into a common agent or any custom skills directory."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

SKILL_NAME = "chaoxing-homework"
REPO_ROOT = Path(__file__).resolve().parent.parent


def _env_home(name: str, default: str) -> Path:
    value = os.environ.get(name)
    return (Path(value).expanduser() if value else Path.home() / default) / "skills"


TARGETS = {
    "codex": {
        "user": Path.home() / ".codex" / "skills",
        "project": Path(".codex") / "skills",
    },
    "claude": {
        "user": Path.home() / ".claude" / "skills",
        "project": Path(".claude") / "skills",
    },
    "dsh": {
        "user": _env_home("DSH_HOME", ".dsh"),
        "project": Path(".dsh") / "skills",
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


def _install_destination(destination: Path, force: bool, link: bool) -> Path:
    resolved = destination.resolve()
    if resolved == REPO_ROOT or resolved in REPO_ROOT.parents or REPO_ROOT in resolved.parents:
        raise ValueError("目标目录不能与源目录相同、包含源目录或位于源目录内部。")
    if destination.exists() or destination.is_symlink():
        if not force:
            raise FileExistsError(
                f"destination already exists: {destination} (use --force to replace it)"
            )
        remove_existing(destination)

    destination.parent.mkdir(parents=True, exist_ok=True)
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


def install(target: str, scope: str, project_dir: Path, force: bool, link: bool) -> Path:
    if target not in TARGETS:
        raise ValueError(f"unsupported target: {target}")
    base = TARGETS[target][scope]
    if base is None:
        raise ValueError(f"target {target!r} does not support scope {scope!r}")
    if scope == "project":
        base = project_dir.resolve() / base
    return _install_destination(base / SKILL_NAME, force, link)


def install_at(skills_dir: Path, force: bool, link: bool) -> Path:
    """Install under an explicit directory that contains one folder per skill."""
    return _install_destination(skills_dir.expanduser().resolve() / SKILL_NAME, force, link)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    destination_group = parser.add_mutually_exclusive_group(required=True)
    destination_group.add_argument("--target", choices=sorted(TARGETS), help="已知 Agent 的 skills 根目录")
    destination_group.add_argument(
        "--skills-dir",
        type=Path,
        help="任意 Agent 的 skills 根目录（脚本会在其中创建 chaoxing-homework）",
    )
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
        if args.skills_dir:
            destination = install_at(args.skills_dir, args.force, args.link)
            target_label = str(args.skills_dir.expanduser().resolve())
        else:
            destination = install(
                args.target,
                args.scope,
                args.project_dir,
                args.force,
                args.link,
            )
            target_label = f"{args.target} ({args.scope})"
    except (FileExistsError, RuntimeError, ValueError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        return 1

    print(f"Installed {SKILL_NAME} for {target_label} -> {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
