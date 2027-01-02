from typing import TYPE_CHECKING, Literal, Protocol

from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


CHECK_OUTPUT_LIMIT = 4000


class GitHubError(Exception):
    """A `gh` or `git` command failed."""


class PrState(BaseModel):
    """A pull request as GitHub reports it."""

    number: int
    url: str
    state: Literal["open", "merged", "closed"]
    head_ref: str
    base_ref: str
    merged_by: str | None
    head_sha: str
    mergeable: Literal["mergeable", "conflicting", "unknown"]
    body: str


class RemoteCheck(BaseModel):
    """One check run on a pull request's head commit, as GitHub holds it."""

    run_id: int
    name: str
    app: str
    state: Literal["pass", "fail", "pending"]
    url: str
    output: str


class BranchChecks(BaseModel):
    """The checks of a branch's latest commit, as GitHub holds them.

    A check of a cancelled run that did not pass says nothing of the commit, so
    it is `pending`, as a cancelled check is. `running` while a run holding one of
    `checks` has not completed, and so may still add to them.
    """

    sha: str
    checks: list[RemoteCheck]
    running: bool


class RemoteComment(BaseModel):
    """A comment or review on a pull request, as GitHub holds it."""

    external_id: str
    kind: Literal["pr_comment", "review_comment", "review"]
    author: str
    body: str
    url: str
    path: str | None
    line: int | None


class RebaseResult(BaseModel):
    """What `rebase_branch` did: the conflicting files, or the new base.

    `head_sha` is the commit it pushed, None when it pushed nothing.
    """

    conflicts: list[str]
    base_sha: str
    head_sha: str | None = None


class BranchUpdate(BaseModel):
    """What `pr_update_branch` did: rebased, or the files that conflicted.

    `old_base_sha` is where the branch forked from its base, which is where a
    conflict is resolved from; it is empty when the branch was level.
    `head_sha` is the commit pushed, None unless the branch was updated, and
    `replaced_sha` the branch's tip until then, empty unless it was.
    """

    updated: bool
    conflicts: list[str]
    old_base_sha: str
    head_sha: str | None = None
    replaced_sha: str = ""


class GitHubTool(Protocol):
    """The Tool over GitHub: local clones and worktrees, and pull requests."""

    def ensure_clone(self, repo: str) -> Path:
        """Clone `repo` if it is not cloned yet; return the clone's path."""
        ...

    def fetch(self, repo: str) -> None:
        """Fetch `repo`'s clone from origin."""
        ...

    def ensure_worktree(
        self, repo: str, path: Path, branch: str | None, start: str
    ) -> None:
        """Make `path` a worktree of `repo` on `branch`, or detached at `start`.

        `start` is a commit id or a ref such as `origin/main`. With `branch=None`
        the worktree is detached and hard-reset to it. An existing branch is
        checked out; a new one is created there and left for the agent's first
        `push -u`.
        """
        ...

    def pr_view(self, repo: str, number: int) -> PrState:
        """Return pull request `number` of `repo`."""
        ...

    def pr_files(self, repo: str, number: int) -> list[str]:
        """Return the paths pull request `number` changes, renames' old paths too."""
        ...

    def pr_merge(
        self, repo: str, number: int, method: str, *, head_sha: str | None = None
    ) -> None:
        """Merge pull request `number` by `method` and delete its branch.

        With `head_sha`, GitHub refuses if the branch's tip is any other commit.
        GitHub may close an open pull request still based on that branch.
        """
        ...

    def open_prs_onto(self, repo: str, branch: str) -> list[int]:
        """Return the numbers of the open pull requests of `repo` based on `branch`."""
        ...

    def pr_close(self, repo: str, number: int) -> None:
        """Close pull request `number` of `repo`."""
        ...

    def pr_closed_with_base(self, repo: str, number: int) -> bool:
        """Return whether deleting its base branch is what closed a pull request."""
        ...

    def pr_reopen(self, repo: str, number: int) -> None:
        """Reopen closed pull request `number` of `repo`.

        GitHub refuses if its branch was force-pushed while it was closed.
        """
        ...

    def pr_ready(self, repo: str, number: int) -> None:
        """Mark draft pull request `number` of `repo` ready for review."""
        ...

    def pr_comments(self, repo: str, number: int) -> list[RemoteComment]:
        """Return the comments, review comments and reviews of a pull request."""
        ...

    def pr_checks(self, repo: str, number: int) -> list[RemoteCheck]:
        """Return the check runs on the head commit of a pull request."""
        ...

    def commit_checks(self, repo: str, sha: str) -> list[RemoteCheck]:
        """Return the check runs on commit `sha`, even one a rebase has replaced.

        A run not yet completed is `pending`; the output is cut at
        `CHECK_OUTPUT_LIMIT` characters. Runs of a cancelled check suite that another
        suite replaced are left out.
        """
        ...

    def branch_checks(self, repo: str, branch: str) -> BranchChecks:
        """Return the latest commit of `branch` and its checks.

        Runs of a cancelled check suite that another suite replaced are left out.
        """
        ...

    def pr_set_base(self, repo: str, number: int, base: str) -> None:
        """Retarget pull request `number` of `repo` onto branch `base`."""
        ...

    def pr_update_branch(self, repo: str, number: int) -> BranchUpdate:
        """Rebase pull request `number`'s branch onto its base if the base moved on.

        A branch that was behind is rebased and pushed with `--force-with-lease`
        (`updated`). One that conflicts with its base is left as it is and
        `conflicts` names the files. A pull request that is not open is a
        `GitHubError`: GitHub reopens none that was pushed to like this.
        """
        ...

    def branch_tip(self, repo: str, branch: str) -> str:
        """Return the tip of `branch` on origin, as git has it now.

        A pull request's `head_sha` can be behind a push; this is not.
        """
        ...

    def fork_point(self, repo: str, branch: str, candidates: Sequence[str]) -> str:
        """Return the one of `candidates` in `branch`'s history nearest its tip.

        The branch is read as `rebase_branch` reads it. One that exists nowhere
        yet gives the first. None of them in it is a `GitHubError`.
        """
        ...

    def rebase_branch(
        self, repo: str, branch: str, onto: str, old_base_sha: str
    ) -> RebaseResult:
        """Rebase `branch` from `old_base_sha` onto `origin/<onto>` and push it.

        Runs in a temporary worktree and pushes with `--force-with-lease`, only
        `branch`. A conflict aborts the rebase and pushes nothing: `conflicts`
        names the files and `base_sha` is the tip of `onto` tried. A clean
        rebase has no `conflicts` and `base_sha` is the tip of `onto` now
        under the branch.
        """
        ...
