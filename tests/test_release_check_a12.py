"""Unit tests for single-branch release hygiene checker (roadmap A12)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mindmap_design import __version__  # noqa: E402
from scripts.release_check import check_release_hygiene  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True)
    return proc.stdout.strip()


def _seed_repo(base: Path, *, py_ver: str = "2.6.0", init_ver: str = "2.6.0", changelog_ver: str = "2.6.0") -> None:
    (base / "mindmap_design").mkdir(parents=True, exist_ok=True)
    (base / "pyproject.toml").write_text(f'[project]\nname = "mindmap-design"\nversion = "{py_ver}"\n', encoding="utf-8")
    (base / "mindmap_design" / "__init__.py").write_text(f'__version__ = "{init_ver}"\n', encoding="utf-8")
    (base / "CHANGELOG.md").write_text(
        f"# Changelog\n\n## [{changelog_ver}] - 2026-12-22\n\n- Added remediation plan.\n",
        encoding="utf-8",
    )


class ReleaseHygieneTests(unittest.TestCase):
    def test_current_repo_passes_version_and_changelog_parity(self):
        res = check_release_hygiene(ROOT, expected_tag=f"v{__version__}", skip_git=True)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["version"], __version__)

    def test_catches_version_tag_and_changelog_mismatches(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            repo = Path(tmp)
            _seed_repo(repo, py_ver="2.6.0", init_ver="2.5.0", changelog_ver="2.5.0")
            res = check_release_hygiene(repo, expected_tag="v2.7.0", skip_git=True)
            self.assertFalse(res["ok"])
            joined = "\n".join(res["errors"])
            self.assertIn("version mismatch", joined)
            self.assertIn("does not match package version", joined)
            self.assertIn("CHANGELOG.md is missing", joined)

    def test_git_checks_detect_diverged_remote_duplicate_release_and_existing_tag(self):
        try:
            subprocess.run(["git", "--version"], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git binary not available")

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "work"
            repo.mkdir()
            _git(repo, "init", "-b", "master")
            _git(repo, "config", "user.email", "test@example.com")
            _git(repo, "config", "user.name", "Test")

            _seed_repo(repo)
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "Release v2.6.0: initial")
            base_sha = _git(repo, "rev-parse", "HEAD")
            _git(repo, "update-ref", "refs/remotes/origin/master", base_sha)

            # Clean linear state passes
            clean_res = check_release_hygiene(repo, expected_tag="v2.6.0")
            self.assertTrue(clean_res["ok"], clean_res)

            # Existing local tag is rejected
            _git(repo, "tag", "v2.6.0")
            tag_res = check_release_hygiene(repo, expected_tag="v2.6.0")
            self.assertFalse(tag_res["ok"])
            self.assertTrue(any("tag 'v2.6.0' already exists" in e for e in tag_res["errors"]), tag_res)
            _git(repo, "tag", "-d", "v2.6.0")

            # Duplicate Release v2.6.0 commit is rejected
            (repo / "NOTES.txt").write_text("extra\n", encoding="utf-8")
            _git(repo, "add", "NOTES.txt")
            _git(repo, "commit", "-m", "Release v2.6.0: duplicate commit")
            dup_res = check_release_hygiene(repo, expected_tag="v2.6.0")
            self.assertFalse(dup_res["ok"])
            self.assertTrue(any("duplicate 'Release v2.6.0'" in e for e in dup_res["errors"]), dup_res)

            # Simulate diverged origin/master (origin/master has a commit not in local HEAD -> behind > 0)
            _git(repo, "reset", "--hard", base_sha)
            (repo / "OTHER.txt").write_text("remote-advance\n", encoding="utf-8")
            _git(repo, "add", "OTHER.txt")
            _git(repo, "commit", "-m", "chore: remote commit")
            remote_sha = _git(repo, "rev-parse", "HEAD")
            _git(repo, "update-ref", "refs/remotes/origin/master", remote_sha)
            _git(repo, "reset", "--hard", base_sha)
            (repo / "LOCAL.txt").write_text("local-diverged\n", encoding="utf-8")
            _git(repo, "add", "LOCAL.txt")
            _git(repo, "commit", "-m", "chore: local diverged commit")

            div_res = check_release_hygiene(repo, expected_tag="v2.6.0")
            self.assertFalse(div_res["ok"])
            self.assertTrue(any("behind 'origin/master'" in e for e in div_res["errors"]), div_res)


if __name__ == "__main__":
    unittest.main()
