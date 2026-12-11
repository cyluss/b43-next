"""Unit tests of tools/confirm_repo_staged.py (#58). Run: python3 -m unittest discover -s tools/tests"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "confirm_repo_staged.py"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=repo,
                   check=True, capture_output=True)


def write(repo: Path, rel: str, text: str) -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def run_script(repo: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(repo.parent)}
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=repo, capture_output=True, text=True, env=env,
                          check=False)


class ConfirmRepoStaged(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        write(self.repo, "docs/old.md", "old\n")
        write(self.repo, "notes/move.md", "a moved file with enough text for rename detection\n")
        git(self.repo, "add", "docs/old.md", "notes/move.md")
        git(self.repo, "commit", "-q", "-m", "base")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_added_under_fork_folder_passes(self) -> None:
        write(self.repo, "docs/bcm43602/x.md", "x\n")
        git(self.repo, "add", "docs/bcm43602/x.md")
        self.assertEqual(run_script(self.repo).returncode, 0)

    def test_added_at_docs_root_fails(self) -> None:
        write(self.repo, "docs/x.md", "x\n")
        git(self.repo, "add", "docs/x.md")
        run = run_script(self.repo)
        self.assertEqual(run.returncode, 1)
        self.assertIn("docs/x.md", run.stdout)
        self.assertIn("docs/bcm43602/", run.stdout)

    def test_changed_existing_docs_file_passes(self) -> None:
        write(self.repo, "docs/old.md", "changed\n")
        git(self.repo, "add", "docs/old.md")
        self.assertEqual(run_script(self.repo).returncode, 0)

    def test_rename_into_docs_root_fails(self) -> None:
        git(self.repo, "mv", "notes/move.md", "docs/move.md")
        run = run_script(self.repo)
        self.assertEqual(run.returncode, 1)
        self.assertIn("docs/move.md", run.stdout)

    def test_git_failure_exits_2(self) -> None:
        outside = Path(self.tmp.name) / "not-a-repo"
        outside.mkdir()
        self.assertEqual(run_script(outside).returncode, 2)


if __name__ == "__main__":
    unittest.main()
