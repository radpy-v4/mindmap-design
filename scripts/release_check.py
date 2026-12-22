"""Zero-dependency release hygiene verifier (roadmap A12).

Prevents duplicate release commits / split-branch release merges by verifying before tagging:
1. ``pyproject.toml`` version == ``mindmap_design/__init__.py`` ``__version__`` (== ``--tag`` if given).
2. ``CHANGELOG.md`` has a non-empty ``## [X.Y.Z]`` section.
3. Working tree is clean, current branch matches ``--branch`` (default ``master``), tag does not exist yet,
   ``HEAD`` has not diverged behind ``<remote>/<branch>``, and no duplicate ``Release vX.Y.Z`` commit exists.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

_PYPROJECT_VER_RE = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.MULTILINE)
_INIT_VER_RE = re.compile(r'^\s*__version__\s*=\s*"([^"]+)"', re.MULTILINE)


def _read_versions(repo: Path) -> tuple[str, str]:
    pyproj = (repo / "pyproject.toml").read_text(encoding="utf-8")
    init_py = (repo / "mindmap_design" / "__init__.py").read_text(encoding="utf-8")
    m_py = _PYPROJECT_VER_RE.search(pyproj)
    m_in = _INIT_VER_RE.search(init_py)
    return (m_py.group(1).strip() if m_py else ""), (m_in.group(1).strip() if m_in else "")


def _changelog_has_version(repo: Path, version: str) -> bool:
    changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    header_re = re.compile(rf"^##\s+\[{re.escape(version)}\]", re.MULTILINE)
    m = header_re.search(changelog)
    if not m:
        return False
    rest = changelog[m.end():]
    next_sec = re.search(r"^##\s+\[", rest, re.MULTILINE)
    body = rest[: next_sec.start()] if next_sec else rest
    return bool(body.strip())


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _check_git_state(repo: Path, version: str, branch: str, remote: str, errors: list[str]) -> None:
    status = _git(repo, "status", "--porcelain")
    if status.returncode != 0:
        errors.append(f"git status failed: {status.stderr.strip() or 'not a git repository'}")
        return
    if status.stdout.strip():
        errors.append("working tree is dirty; commit or stash all changes before releasing")

    cur_branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch and cur_branch != branch:
        errors.append(f"current branch is '{cur_branch}', expected release branch '{branch}'")

    tag_name = f"v{version}"
    if _git(repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag_name}").returncode == 0:
        errors.append(f"tag '{tag_name}' already exists locally")

    remote_ref = f"refs/remotes/{remote}/{branch}"
    if remote and branch and _git(repo, "rev-parse", "-q", "--verify", remote_ref).returncode == 0:
        counts = _git(repo, "rev-list", "--left-right", "--count", f"{remote}/{branch}...HEAD")
        if counts.returncode == 0:
            parts = counts.stdout.strip().split()
            if len(parts) == 2 and int(parts[0]) > 0:
                errors.append(
                    f"HEAD is {parts[0]} commit(s) behind '{remote}/{branch}' (diverged history); "
                    "fast-forward/rebase onto a single linear branch before tagging to avoid duplicate release commits"
                )

    log_proc = _git(repo, "log", "-n", "40", "--no-merges", "--format=%s")
    if log_proc.returncode == 0:
        prefix = f"release v{version}".lower()
        matches = [ln.strip() for ln in log_proc.stdout.splitlines() if ln.strip().lower().startswith(prefix)]
        if len(matches) > 1:
            errors.append(f"found {len(matches)} duplicate 'Release v{version}' commits in history")


def check_release_hygiene(
    repo: Path = ROOT,
    *,
    expected_tag: str | None = None,
    branch: str = "master",
    remote: str = "origin",
    skip_git: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    py_ver, init_ver = _read_versions(repo)
    if not py_ver:
        errors.append("could not find version in pyproject.toml")
    if not init_ver:
        errors.append("could not find __version__ in mindmap_design/__init__.py")
    if py_ver and init_ver and py_ver != init_ver:
        errors.append(f"version mismatch: pyproject.toml has '{py_ver}' != __init__.py '{init_ver}'")

    version = py_ver or init_ver
    if expected_tag:
        norm_tag = expected_tag.strip().lstrip("v")
        if version and norm_tag != version:
            errors.append(f"tag '{expected_tag}' does not match package version '{version}'")

    if version and not _changelog_has_version(repo, version):
        errors.append(f"CHANGELOG.md is missing a non-empty '## [{version}]' section")

    if version and not skip_git:
        _check_git_state(repo, version, branch, remote, errors)

    return {
        "ok": not errors,
        "version": version,
        "tag": f"v{version}" if version else "",
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify single-branch release hygiene before tagging.")
    parser.add_argument("--repo", default=str(ROOT), help="Path to repository root.")
    parser.add_argument("--tag", help="Expected git tag (e.g. v2.6.0).")
    parser.add_argument("--branch", default="master", help="Expected release branch (default: master).")
    parser.add_argument("--remote", default="origin", help="Git remote to check for divergence (default: origin).")
    parser.add_argument("--skip-git", action="store_true", help="Only check version and CHANGELOG parity.")
    args = parser.parse_args(argv)

    res = check_release_hygiene(
        Path(args.repo).resolve(),
        expected_tag=args.tag,
        branch=args.branch,
        remote=args.remote,
        skip_git=args.skip_git,
    )
    if not res["ok"]:
        for err in res["errors"]:
            print(f"release-check error: {err}", file=sys.stderr)
        return 1
    print(f"release-check ok: {res['tag']} is consistent and ready to tag on '{args.branch}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
