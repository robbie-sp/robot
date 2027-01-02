import subprocess
from typing import TYPE_CHECKING

from fakes.memory_github import MemoryGitHub

from core.tools.github import GitHubError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from fakes.github_state import FakeGitHub

    from core.tools.github import (
        BranchChecks,
        BranchUpdate,
        GitHubTool,
        PrState,
        RebaseResult,
        RemoteCheck,
        RemoteComment,
    )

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
    fake: FakeGitHub | MemoryGitHub,
    tool: GitHubTool,
    repo: str,
    worktree: Path,
    branch: str,
    files: dict[str, str],
) -> int:
    """Commit `files` on a new branch in a worktree, push it and open a PR."""
    if isinstance(fake, MemoryGitHub):
        return fake.open_pr(repo, branch, files)
    tool.ensure_worktree(repo, worktree, branch, "origin/main")
    for name, content in files.items():
        file = worktree / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
    git(worktree, "add", "-A")
    git(worktree, "commit", "-m", f"work on {branch}")
    git(worktree, "push", "-u", "origin", branch)
    created = subprocess.run(
        [
            str(fake.bin_dir / "gh"),
            "pr",
            "create",
            "--draft",
            "--title",
            "T",
            "--body",
            "B",
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=worktree,
    )
    return int(created.stdout.strip().rsplit("/", 1)[1])


class FailingPrTool:
    """A GitHub Tool whose reads of the `failing` PRs raise `GitHubError`."""

    def __init__(self, tool: GitHubTool, failing: set[int]) -> None:
        self._tool = tool
        self.failing = failing

    def ensure_clone(self, repo: str) -> Path:
        return self._tool.ensure_clone(repo)

    def fetch(self, repo: str) -> None:
        self._tool.fetch(repo)

    def ensure_worktree(
        self, repo: str, path: Path, branch: str | None, start: str
    ) -> None:
        self._tool.ensure_worktree(repo, path, branch, start)

    def pr_view(self, repo: str, number: int) -> PrState:
        return self._tool.pr_view(repo, number)

    def pr_files(self, repo: str, number: int) -> list[str]:
        return self._tool.pr_files(repo, number)

    def pr_merge(
        self, repo: str, number: int, method: str, *, head_sha: str | None = None
    ) -> None:
        self._tool.pr_merge(repo, number, method, head_sha=head_sha)

    def pr_close(self, repo: str, number: int) -> None:
        self._tool.pr_close(repo, number)

    def pr_reopen(self, repo: str, number: int) -> None:
        self._tool.pr_reopen(repo, number)

    def pr_closed_with_base(self, repo: str, number: int) -> bool:
        return self._tool.pr_closed_with_base(repo, number)

    def open_prs_onto(self, repo: str, branch: str) -> list[int]:
        return self._tool.open_prs_onto(repo, branch)

    def pr_ready(self, repo: str, number: int) -> None:
        if number in self.failing:
            msg = f"gh pr ready {number} -R {repo}: HTTP 502"
            raise GitHubError(msg)
        self._tool.pr_ready(repo, number)

    def pr_comments(self, repo: str, number: int) -> list[RemoteComment]:
        if number in self.failing:
            msg = f"gh api repos/{repo}/issues/{number}/comments: HTTP 502"
            raise GitHubError(msg)
        return self._tool.pr_comments(repo, number)

    def commit_checks(self, repo: str, sha: str) -> list[RemoteCheck]:
        return self._tool.commit_checks(repo, sha)

    def pr_checks(self, repo: str, number: int) -> list[RemoteCheck]:
        if number in self.failing:
            msg = f"gh api repos/{repo}/commits/HEAD/check-runs: HTTP 502"
            raise GitHubError(msg)
        return self._tool.pr_checks(repo, number)

    def branch_checks(self, repo: str, branch: str) -> BranchChecks:
        return self._tool.branch_checks(repo, branch)

    def pr_set_base(self, repo: str, number: int, base: str) -> None:
        self._tool.pr_set_base(repo, number, base)

    def pr_update_branch(self, repo: str, number: int) -> BranchUpdate:
        return self._tool.pr_update_branch(repo, number)

    def branch_tip(self, repo: str, branch: str) -> str:
        return self._tool.branch_tip(repo, branch)

    def fork_point(self, repo: str, branch: str, candidates: Sequence[str]) -> str:
        return self._tool.fork_point(repo, branch, candidates)

    def rebase_branch(
        self, repo: str, branch: str, onto: str, old_base_sha: str
    ) -> RebaseResult:
        return self._tool.rebase_branch(repo, branch, onto, old_base_sha)
