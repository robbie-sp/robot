from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow, append, ctx_of, payload_of
from core.route import RequestApproved
from core.tools.github.facts import (
    CarriedApproval,
    MergeConflict,
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMergeAwaitingChecks,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.tool import GitHubError, GitHubTool

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactPayload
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


def _expect[P: FactPayload](payload: FactPayload, payload_type: type[P]) -> P:
    if not isinstance(payload, payload_type):
        msg = f"expected {payload_type.__name__}, got {type(payload).__name__}"
        raise TypeError(msg)
    return payload


def _make_merge_check(tool: GitHubTool, core_repo: str) -> Validator:
    """Set a merge Request's `touches_*` flags, and the approval that covers it.

    Both decide whether the owner is asked, so they are Core's to derive, from
    GitHub and the log: whatever the requester sent is overwritten.
    """

    def check(db: Session, request: Request) -> Request:
        merge = _expect(request, PrMergeRequested)
        files = tool.pr_files(merge.repo, merge.pr_number)
        touches_platform, touches_core = touches(merge.repo, core_repo, files)
        return merge.model_copy(
            update={
                "touches_platform": touches_platform,
                "touches_core": touches_core,
                "approval": _carried_approval(
                    db, tool, merge, touches_platform=touches_platform
                ),
            }
        )

    return check


def _carried_approval(
    db: Session, tool: GitHubTool, merge: PrMergeRequested, *, touches_platform: bool
) -> CarriedApproval | None:
    """Return the owner's approval that this merge of the PR still carries out.

    That is, one Core was applying when it rebased the branch and had to wait for
    new checks. It is used up by the first merge asked for after that. It covers
    only the commit Core pushed, at the gate the owner was asked at.
    """
    latest = db.scalars(
        select(FactRow)
        .where(
            FactRow.type.in_(
                [PrMergeAwaitingChecks.__name__, PrMergeRequested.__name__]
            ),
            FactRow.payload["repo"].as_string() == merge.repo,
            FactRow.payload["pr_number"].as_integer() == merge.pr_number,
        )
        .order_by(FactRow.id.desc())
        .limit(1)
    ).first()
    waiting = None if latest is None else payload_of(latest)
    if latest is None or not isinstance(waiting, PrMergeAwaitingChecks):
        return None
    approval = db.scalars(
        select(FactRow).where(
            FactRow.type == RequestApproved.__name__,
            FactRow.request_id == latest.request_id,
        )
    ).one_or_none()
    if approval is None:
        return None
    approved_id = _expect(payload_of(approval), RequestApproved).request_id
    asked = _expect(payload_of(db.get_one(FactRow, approved_id)), PrMergeRequested)
    if (
        asked.touches_platform != touches_platform
        or tool.pr_view(merge.repo, merge.pr_number).head_sha != waiting.head_sha
    ):
        return None
    return CarriedApproval(request_id=approved_id, head_sha=waiting.head_sha)


def _merge(tool: GitHubTool, merge: PrMergeRequested, method: str) -> None:
    """Merge the PR, after moving the open PRs built on its branch onto its base.

    Merging deletes the branch, and GitHub can close a PR whose base branch is
    deleted. If one cannot be moved nothing is merged. If nothing is merged they
    are put back, so that what GitHub says each is built on stays true. `gh` can
    fail after the merge went through (a timeout, say): GitHub is asked, and a PR
    it calls merged is merged.
    """
    repo = merge.repo
    pr = tool.pr_view(repo, merge.pr_number)
    head_sha = None if merge.approval is None else merge.approval.head_sha
    moved: list[int] = []
    try:
        for above in tool.open_prs_onto(repo, pr.head_ref):
            # First, since a move that failed may still have reached GitHub.
            moved.append(above)
            tool.pr_set_base(repo, above, pr.base_ref)
        tool.pr_merge(repo, merge.pr_number, method, head_sha=head_sha)
    except GitHubError as error:
        if _is_merged(tool, repo, merge.pr_number):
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
    """Apply a merge that passed its gate; its Fact takes the Request's context."""

    def merge(db: Session, row: FactRow, request: Request) -> None:
        merge = _expect(request, PrMergeRequested)
        try:
            outcome = _apply_merge(tool, merge, merge_method)
        except GitHubError as error:
            outcome = PrMergeFailed(
                repo=merge.repo, pr_number=merge.pr_number, error=str(error)
            )
        append(db, outcome, ctx_of(row, GITHUB_PRINCIPAL, request_id=row.id))

    return merge


def _apply_merge(
    tool: GitHubTool, merge: PrMergeRequested, method: str
) -> PrMerged | PrMergeAwaitingChecks | PrMergeFailed:
    """Merge the PR if its branch holds all of its base; return what came of it.

    A base that moved on since the merge was asked for is rebased onto first, and
    the push starts new checks, which the merge waits for.
    """
    repo, number = merge.repo, merge.pr_number
    update = tool.pr_update_branch(repo, number)
    if update.conflicts:
        onto = tool.pr_view(repo, number).base_ref
        return PrMergeFailed(
            repo=repo,
            pr_number=number,
            error=f"the branch conflicts with {onto} in {', '.join(update.conflicts)}",
            conflict=MergeConflict(
                onto=onto, old_base_sha=update.old_base_sha, files=update.conflicts
            ),
        )
    if update.head_sha is not None:
        return PrMergeAwaitingChecks(
            repo=repo, pr_number=number, head_sha=update.head_sha
        )
    _merge(tool, merge, method)
    return PrMerged(repo=repo, pr_number=number, touched_core=merge.touches_core)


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

    Core derives each merge Request's gate, and any approval that already covers
    it, before Policy decides (`_make_merge_check`).
    """
    router.register(
        PrMergeRequested,
        _make_merge_handler(tool, merge_method),
        validate=_make_merge_check(tool, core_repo),
    )
    router.register(PrCloseRequested, _make_close_handler(tool))
