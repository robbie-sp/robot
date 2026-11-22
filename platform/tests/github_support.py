import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from fakes.github_state import FakeGitHub

    from core.tools.github import GitHubTool

GIT_IDENTITY = ["-c", "user.name=test", "-c", "user.email=test@localhost"]


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *GIT_IDENTITY, "-C", str(path), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def open_pr(  # noqa: PLR0913, PLR0917
    fake: FakeGitHub,
    tool: GitHubTool,
    repo: str,
    worktree: Path,
    branch: str,
    files: dict[str, str],
) -> int:
    """Commit `files` on a new branch in a worktree, push it and open a PR."""
    tool.ensure_worktree(repo, worktree, branch, "main")
    for name, content in files.items():
        file = worktree / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
    git(worktree, "add", "-A")
    git(worktree, "commit", "-m", f"work on {branch}")
    git(worktree, "push", "-u", "origin", branch)
    created = subprocess.run(
        [str(fake.bin_dir / "gh"), "pr", "create", "--title", "T", "--body", "B"],
        check=True,
        capture_output=True,
        text=True,
        cwd=worktree,
    )
    return int(created.stdout.strip().rsplit("/", 1)[1])
