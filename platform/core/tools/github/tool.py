from typing import TYPE_CHECKING, Literal, Protocol

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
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


class MergeConflict(BaseModel):
    """A merge into a branch that conflicted, and was not made.

    `merge` is the commit to merge into the branch, resolving `files`, to bring it
    level with `onto`. It is in the clone every worktree of the repository shares.
    """

    model_config = ConfigDict(frozen=True)

    onto: str
    merge: str
    files: list[str]


class BranchUpdate(BaseModel):
    """What updating a branch did: merged its base in, or met a conflict.

    `head_sha` is the commit pushed, None when nothing was, and `replaced_sha` the
    branch's tip on origin until then, empty with it.
    """

    updated: bool
    conflict: MergeConflict | None = None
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
        self, repo: str, path: Path, branch: str | None, base: str
    ) -> None:
        """Make `path` a worktree of `repo` on `branch`, or detached at `origin/base`.

        With `branch=None` the worktree is detached and hard-reset to
        `origin/<base>`. An existing branch is checked out; a new one is created
        from `origin/<base>` and left for the agent's first `push -u`.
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
        """Return the check runs on commit `sha`, even one an update has replaced.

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
        """Update pull request `number`'s branch from its base (`update_branch`).

        A pull request that is not open is a `GitHubError`, as is a branch of one
        that is not on origin.
        """
        ...

    def update_branch(
        self, repo: str, branch: str, onto: str, replaced: int | None = None
    ) -> BranchUpdate:
        """Merge `origin/<onto>` into `branch`, and push it if it is on origin.

        Nothing is rewritten: the push is never forced. A branch that already holds
        `onto` is left alone, as is one that exists nowhere. One only a worktree
        holds (no push yet) is merged into its local ref. A conflict merges and
        pushes nothing.

        `replaced` names the pull request whose branch `branch` was built on, once
        `onto` is to stand in for it (it merged, or its work is dropped). The merge
        then keeps what `branch` added to that work and takes the rest from `onto`,
        once: a branch that has done it is updated as any other.
        """
        ...

    def branch_holds(self, repo: str, branch: str, commit: str) -> bool:
        """Whether `commit` is in `branch`'s history, read as an update reads it."""
        ...
