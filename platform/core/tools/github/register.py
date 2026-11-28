from typing import TYPE_CHECKING

from core.history import FactRow, append, ctx_of, register_projector
from core.tools.github.facts import PrMerged, PrMergeFailed, PrMergeRequested
from core.tools.github.tool import GitHubError, GitHubTool
from core.work import ProjectRow, TaskCompleted, TaskRow
from core.work.projects.models import touch_activity

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.route import Handler, Request, Router, Validator

GITHUB_PRINCIPAL = "core:tools"


class MergeRequestMismatch(ValueError):  # noqa: N818
    """A merge Request names another PR than its Task's, or the wrong gate."""


def touches(repo: str, core_repo: str, files: list[str]) -> tuple[bool, bool]:
    """Return whether the files touch `platform/`, and whether they touch Core.

    Only `core_repo` holds Core, so any other repo touches neither.
    """
    if repo != core_repo:
        return (False, False)
    platform = any(file.startswith("platform/") for file in files)
    return (platform, platform or any(file.startswith("apps/") for file in files))


def _pr_merge_requested(db: Session, row: FactRow, payload: PrMergeRequested) -> None:
    task = db.get_one(TaskRow, payload.task_id)
    task.validate_failures = 0
    touch_activity(db, task.project_id, row.at)


register_projector(PrMergeRequested, _pr_merge_requested)


def _merge_request(request: Request) -> PrMergeRequested:
    if not isinstance(request, PrMergeRequested):
        msg = f"expected PrMergeRequested, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _make_merge_check(tool: GitHubTool, core_repo: str) -> Validator:
    """Check a merge Request against its Task's PR and the PR's files on GitHub.

    The gate is Core's to derive: a Request naming another PR than its Task's,
    or touching `platform/` or Core other than the files say, is rejected.
    """

    def check(db: Session, request: Request) -> Request:
        merge = _merge_request(request)
        task = db.get_one(TaskRow, merge.task_id)
        repo = db.get_one(ProjectRow, task.project_id).repo
        if (merge.repo, merge.pr_number) != (repo, task.pr_number):
            msg = (
                f"merge Request names PR {merge.repo}#{merge.pr_number}, but "
                f"Task {task.id}'s PR is {repo}#{task.pr_number}"
            )
            raise MergeRequestMismatch(msg)
        files = tool.pr_files(repo, merge.pr_number)
        touches_platform, touches_core = touches(repo, core_repo, files)
        if (merge.touches_platform, merge.touches_core) != (
            touches_platform,
            touches_core,
        ):
            msg = (
                f"merge Request for {repo}#{merge.pr_number} says touches_platform="
                f"{merge.touches_platform}, touches_core={merge.touches_core}; its "
                f"files say {touches_platform}, {touches_core}"
            )
            raise MergeRequestMismatch(msg)
        return merge

    return check


def _make_merge_handler(tool: GitHubTool, merge_method: str) -> Handler:
    def merge(db: Session, row: FactRow, request: Request) -> None:
        request = _merge_request(request)
        task = db.get_one(TaskRow, request.task_id)
        ctx = ctx_of(row, GITHUB_PRINCIPAL, request_id=row.id).model_copy(
            update={"project_id": task.project_id, "task_id": task.id}
        )
        try:
            tool.pr_merge(request.repo, request.pr_number, merge_method)
        except GitHubError as error:
            append(
                db,
                PrMergeFailed(
                    task_id=task.id, pr_number=request.pr_number, error=str(error)
                ),
                ctx,
            )
            return
        append(db, PrMerged(task_id=task.id, pr_number=request.pr_number), ctx)
        append(
            db,
            TaskCompleted(
                task_id=task.id,
                pr_number=request.pr_number,
                touched_core=request.touches_core,
            ),
            ctx,
        )

    return merge


def register(
    router: Router, tool: GitHubTool, merge_method: str, core_repo: str
) -> None:
    """Register the handler that merges a Task's pull request through `tool`.

    Each merge Request is first checked against GitHub (`_make_merge_check`).
    """
    router.register(
        PrMergeRequested,
        _make_merge_handler(tool, merge_method),
        validate=_make_merge_check(tool, core_repo),
    )
