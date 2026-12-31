from typing import TYPE_CHECKING, NamedTuple

from sqlalchemy import select

from core.history import FactRow, append, ctx_of, payload_of
from core.registry import MANIFEST_FILE
from core.route import RequestApproved
from core.tools.github.facts import (
    CarriedApproval,
    MergeConflict,
    PrApprovalDropped,
    PrApprovalDropRequested,
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMergeAwaitingChecks,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.tool import GitHubError, GitHubTool
from core.work import StepCreated

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.history import FactPayload
    from core.route import Handler, Request, Router, Validator

GITHUB_PRINCIPAL = "core:tools"


class Touched(NamedTuple):
    """What a pull request's files touch in Core's repository."""

    platform: bool
    manifest: bool
    core: bool


def _is_manifest(file: str) -> bool:
    """Whether the path is `apps/<name>/manifest.yaml`, which Core loads apps from."""
    match file.split("/"):
        case ["apps", _, name]:
            return name == MANIFEST_FILE
        case _:
            return False


def touches(repo: str, core_repo: str, files: list[str]) -> Touched:
    """Return whether the files touch `platform/`, an app's manifest, and Core.

    Only `core_repo` holds Core, so any other repo touches none. GitHub repo
    names are case-insensitive, and so is the comparison.
    """
    if repo.lower() != core_repo.lower():
        return Touched(platform=False, manifest=False, core=False)
    platform = any(file.startswith("platform/") for file in files)
    return Touched(
        platform=platform,
        manifest=any(_is_manifest(file) for file in files),
        core=platform or any(file.startswith("apps/") for file in files),
    )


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
        touched = touches(merge.repo, core_repo, files)
        derived = merge.model_copy(
            update={
                "touches_platform": touched.platform,
                "touches_manifest": touched.manifest,
                "touches_core": touched.core,
            }
        )
        return derived.model_copy(
            update={"approval": _carried_approval(db, tool, derived)}
        )

    return check


def _carried_approval(
    db: Session, tool: GitHubTool, merge: PrMergeRequested
) -> CarriedApproval | None:
    """Return the owner's approval that this merge of the PR still carries out.

    That is, one Core was applying when it rebased the branch and had to wait for
    new checks. It covers only the commit Core pushed, once that commit's checks have
    passed, at the gate the owner was asked at.
    """
    approval = _unused_approval(db, merge.repo, merge.pr_number)
    if approval is None:
        return None
    asked = _expect(
        payload_of(db.get_one(FactRow, approval.request_id)), PrMergeRequested
    )
    if asked.gate() != merge.gate() or not _checked(
        tool, merge.repo, merge.pr_number, approval.head_sha
    ):
        return None
    return approval


def approved_head(db: Session, repo: str, pr_number: int) -> str | None:
    """Return the commit an unused owner approval of the PR's merge covers, if any."""
    approval = _unused_approval(db, repo, pr_number)
    return None if approval is None else approval.head_sha


def _unused_approval(db: Session, repo: str, pr_number: int) -> CarriedApproval | None:
    """Return the owner's approval the PR's latest wait still owes a merge, if any."""
    wait = _latest_wait(db, repo, pr_number)
    if wait is None:
        return None
    approval = db.scalars(
        select(FactRow).where(
            FactRow.type == RequestApproved.__name__,
            FactRow.request_id == wait.request_id,
        )
    ).one_or_none()
    if approval is None:
        return None
    return CarriedApproval(
        request_id=_expect(payload_of(approval), RequestApproved).request_id,
        head_sha=_expect(payload_of(wait), PrMergeAwaitingChecks).head_sha,
    )


def _latest_wait(db: Session, repo: str, pr_number: int) -> FactRow | None:
    """Return the PR's last `PrMergeAwaitingChecks`, if nothing has overtaken it.

    A later merge Request of the PR has used it up, and a Manager may have given
    its approval up. A Step started for its Task since is new work, or a new
    review, that the owner has not seen, even if it left the branch as it was.
    """
    latest = db.scalars(
        select(FactRow)
        .where(
            FactRow.type.in_(
                [
                    PrMergeAwaitingChecks.__name__,
                    PrMergeRequested.__name__,
                    PrApprovalDropped.__name__,
                ]
            ),
            FactRow.payload["repo"].as_string() == repo,
            FactRow.payload["pr_number"].as_integer() == pr_number,
        )
        .order_by(FactRow.id.desc())
        .limit(1)
    ).first()
    if latest is None or latest.type != PrMergeAwaitingChecks.__name__:
        return None
    step = db.scalars(
        select(FactRow.id)
        .where(
            FactRow.type == StepCreated.__name__,
            FactRow.task_id == latest.task_id,
            FactRow.id > latest.id,
        )
        .limit(1)
    ).first()
    return latest if step is None else None


def _checked(tool: GitHubTool, repo: str, number: int, head_sha: str) -> bool:
    """Whether `head_sha` is the PR's head and has checks, all of them passed."""
    if tool.pr_view(repo, number).head_sha != head_sha:
        return False
    checks = tool.commit_checks(repo, head_sha)
    return bool(checks) and all(check.state == "pass" for check in checks)


def _merge(tool: GitHubTool, merge: PrMergeRequested, method: str) -> None:
    """Merge the PR, after moving the open PRs built on its branch onto its base.

    Merging deletes the branch, and GitHub can close a PR whose base branch is
    deleted. If one cannot be moved nothing is merged. If nothing is merged they
    are put back, so that what GitHub says each is built on stays true. `gh` can
    fail after the merge went through (a timeout, say): GitHub is asked, and a PR
    it calls merged is merged. Under a carried approval that holds only for the commit
    it covers: another one, merged by someone else, is a failure that says so.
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
        merged = _merged_head(tool, repo, merge.pr_number)
        if merged is not None and head_sha in {None, merged}:
            return
        if merged is not None:
            msg = f"{error}\nGitHub merged {merged}, not the approved {head_sha}"
            raise GitHubError(msg) from error
        failures = _put_back(tool, repo, moved, pr.head_ref)
        raise GitHubError("\n".join([str(error), *failures])) from error


def _merged_head(tool: GitHubTool, repo: str, number: int) -> str | None:
    """Return the PR's head if GitHub calls it merged; None if not, or it won't say."""
    try:
        pr = tool.pr_view(repo, number)
    except GitHubError:
        return None
    return pr.head_sha if pr.state == "merged" else None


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
            repo=repo,
            pr_number=number,
            head_sha=update.head_sha,
            replaced_sha=update.replaced_sha,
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


def _drop_approval(db: Session, row: FactRow, request: Request) -> None:
    """Record that the approval is given up, which overtakes the PR's wait."""
    drop = _expect(request, PrApprovalDropRequested)
    append(
        db,
        PrApprovalDropped(repo=drop.repo, pr_number=drop.pr_number),
        ctx_of(row, GITHUB_PRINCIPAL, request_id=row.id),
    )


def register(
    router: Router, tool: GitHubTool, merge_method: str, core_repo: str
) -> None:
    """Register the handlers that merge and close pull requests, and drop approvals.

    Core derives each merge Request's gate, and any approval that already covers
    it, before Policy decides (`_make_merge_check`).
    """
    router.register(
        PrMergeRequested,
        _make_merge_handler(tool, merge_method),
        validate=_make_merge_check(tool, core_repo),
    )
    router.register(PrCloseRequested, _make_close_handler(tool))
    router.register(PrApprovalDropRequested, _drop_approval)
