from typing import TYPE_CHECKING

from core.history import FactRow, append, ctx_of
from core.tools.github.facts import (
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.tool import GitHubError, GitHubTool

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.route import Handler, Request, Router, Validator

GITHUB_PRINCIPAL = "core:tools"


def touches(repo: str, core_repo: str, files: list[str]) -> tuple[bool, bool]:
    """Return whether the files touch `platform/`, and whether they touch Core.

    Only `core_repo` holds Core, so any other repo touches neither. GitHub repo
    names are case-insensitive, and so is the comparison.
    """
    if repo.lower() != core_repo.lower():
        return (False, False)
    platform = any(file.startswith("platform/") for file in files)
    return (platform, platform or any(file.startswith("apps/") for file in files))


def _expect[R: Request](request: Request, request_type: type[R]) -> R:
    if not isinstance(request, request_type):
        msg = f"expected {request_type.__name__}, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _make_merge_check(tool: GitHubTool, core_repo: str) -> Validator:
    """Set a merge Request's `touches_*` flags from the PR's files on GitHub.

    The gate is Core's to derive, so whatever the requester sent is overwritten.
    """

    def check(_db: Session, request: Request) -> Request:
        merge = _expect(request, PrMergeRequested)
        files = tool.pr_files(merge.repo, merge.pr_number)
        touches_platform, touches_core = touches(merge.repo, core_repo, files)
        return merge.model_copy(
            update={"touches_platform": touches_platform, "touches_core": touches_core}
        )

    return check


def _merge(tool: GitHubTool, repo: str, number: int, method: str) -> None:
    """Merge the PR, after moving the open PRs built on its branch onto its base.

    Merging deletes the branch, and GitHub can close a PR whose base branch is
    deleted. If one cannot be moved nothing is merged. If nothing is merged they
    are put back, so that what GitHub says each is built on stays true. `gh` can
    fail after the merge went through (a timeout, say): GitHub is asked, and a PR
    it calls merged is merged.
    """
    pr = tool.pr_view(repo, number)
    moved: list[int] = []
    try:
        for above in tool.open_prs_onto(repo, pr.head_ref):
            # First, since a move that failed may still have reached GitHub.
            moved.append(above)
            tool.pr_set_base(repo, above, pr.base_ref)
        tool.pr_merge(repo, number, method)
    except GitHubError as error:
        if _is_merged(tool, repo, number):
            return
        failures = _put_back(tool, repo, moved, pr.head_ref)
        raise GitHubError("\n".join([str(error), *failures])) from error


def _is_merged(tool: GitHubTool, repo: str, number: int) -> bool:
    """Whether GitHub calls the PR merged; False when it will not say."""
    try:
        return tool.pr_view(repo, number).state == "merged"
    except GitHubError:
        return False


def _put_back(
    tool: GitHubTool, repo: str, numbers: list[int], branch: str
) -> list[str]:
    """Move each PR back onto `branch`; return what to say of those that failed."""
    failures = []
    for number in numbers:
        try:
            tool.pr_set_base(repo, number, branch)
        except GitHubError as error:
            failures.append(f"#{number} could not be put back on {branch}: {error}")
    return failures


def _make_merge_handler(tool: GitHubTool, merge_method: str) -> Handler:
    """Merge the PR; the Facts take their context from the Request."""

    def merge(db: Session, row: FactRow, request: Request) -> None:
        merge = _expect(request, PrMergeRequested)
        ctx = ctx_of(row, GITHUB_PRINCIPAL, request_id=row.id)
        try:
            _merge(tool, merge.repo, merge.pr_number, merge_method)
        except GitHubError as error:
            append(
                db,
                PrMergeFailed(
                    repo=merge.repo, pr_number=merge.pr_number, error=str(error)
                ),
                ctx,
            )
            return
        append(
            db,
            PrMerged(
                repo=merge.repo,
                pr_number=merge.pr_number,
                touched_core=merge.touches_core,
            ),
            ctx,
        )

    return merge


def _make_close_handler(tool: GitHubTool) -> Handler:
    """Close the PR; a GitHub failure is recorded as a Fact, never raised."""

    def close(db: Session, row: FactRow, request: Request) -> None:
        close = _expect(request, PrCloseRequested)
        ctx = ctx_of(row, GITHUB_PRINCIPAL, request_id=row.id)
        try:
            tool.pr_close(close.repo, close.pr_number)
        except GitHubError as error:
            append(
                db,
                PrCloseFailed(
                    repo=close.repo, pr_number=close.pr_number, error=str(error)
                ),
                ctx,
            )
            return
        append(db, PrClosed(repo=close.repo, pr_number=close.pr_number), ctx)

    return close


def register(
    router: Router, tool: GitHubTool, merge_method: str, core_repo: str
) -> None:
    """Register the handlers that merge and close pull requests through `tool`.

    Each merge Request first has its gate derived from GitHub (`_make_merge_check`).
    """
    router.register(
        PrMergeRequested,
        _make_merge_handler(tool, merge_method),
        validate=_make_merge_check(tool, core_repo),
    )
    router.register(PrCloseRequested, _make_close_handler(tool))
