#!/usr/bin/env python3
"""Pre-commit check of this fork: no new file directly under docs/ (#58).

The shared pre-commit hook runs this file in the top folder with the staged paths as arguments. A non-zero exit
refuses the commit. The script reads the staged change itself (git diff --cached) and refuses each added, copied
or renamed-to path whose parent folder is docs/ itself. Fork documents go under docs/bcm43602/. A changed file
that already exists under docs/ passes. During a merge (MERGE_HEAD exists), a path whose staged content equals its
content in MERGE_HEAD comes from the merged branch and passes (#119).

Output: one line per refused path. Exit 0 when nothing is refused, 1 on a refusal, 2 when git fails.

    tools/confirm_repo_staged.py docs/bcm43602/x.md            # as the hook runs it
    tools/confirm_repo_staged.py --repo DIR                    # check the index of the repository in DIR
"""
from __future__ import annotations

import argparse
from pathlib import Path, PurePosixPath
import subprocess
import sys

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_GIT = 2
DOCS_ROOT = "docs"
ALLOWED_DIR = "docs/bcm43602/"
NEW_STATUSES = ("A", "C", "R")


class GitError(Exception):
    """git exited non-zero."""


def staged_new_paths(repo: Path) -> list[str]:
    """The added, copied and renamed-to paths of the staged change in repo."""
    run = subprocess.run(["git", "diff", "--cached", "-M", "--name-status", "-z"], cwd=repo,
                         capture_output=True, check=False)
    if run.returncode != 0:
        raise GitError(run.stderr.decode("utf-8", errors="replace").strip() or f"git exit {run.returncode}")
    fields = [field for field in run.stdout.decode("utf-8", errors="replace").split("\0") if field]
    found = []
    index = 0
    while index < len(fields):
        status = fields[index]
        width = 3 if status[0] in ("R", "C") else 2
        if status[0] in NEW_STATUSES:
            found.append(fields[index + width - 1])
        index += width
    return sorted(found)


def git_out(repo: Path, *, args: list[str]) -> subprocess.CompletedProcess:
    """Run git with args in repo and capture its output."""
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=False)


def own_paths(repo: Path, *, paths: list[str]) -> list[str]:
    """The paths, less those whose staged content equals MERGE_HEAD while a merge is in progress (#119)."""
    if not paths or git_out(repo, args=["rev-parse", "-q", "--verify", "MERGE_HEAD"]).returncode != 0:
        return paths
    run = git_out(repo, args=["diff", "--cached", "--name-only", "-z", "MERGE_HEAD", "--", *paths])
    if run.returncode != 0:
        raise GitError(run.stderr.decode("utf-8", errors="replace").strip() or f"git exit {run.returncode}")
    differs = {field for field in run.stdout.decode("utf-8", errors="replace").split("\0") if field}
    return [path for path in paths if path in differs]


def refused_paths(paths: list[str]) -> list[str]:
    """The paths whose parent folder is docs/ itself."""
    return [path for path in paths if PurePosixPath(path).parent.as_posix() == DOCS_ROOT]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", help="staged repo-relative paths (the hook passes them)")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="the repository whose index is read")
    args = parser.parse_args(argv)
    try:
        new_paths = own_paths(args.repo, paths=staged_new_paths(args.repo))
    except (GitError, OSError) as exc:
        print(f"confirm_repo_staged: git failed: {exc}")
        return EXIT_GIT
    refused = refused_paths(new_paths)
    for path in refused:
        print(f"docs_root: {path}: new file directly under docs/; put fork documents under {ALLOWED_DIR}")
    return EXIT_REFUSED if refused else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
