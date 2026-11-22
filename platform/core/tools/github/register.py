from typing import TYPE_CHECKING

from core.history import FactRow, append, ctx_of, register_projector
from core.tools.github.facts import PrMerged, PrMergeFailed, PrMergeRequested
from core.tools.github.tool import GitHubError, GitHubTool
from core.work import TaskCompleted, TaskRow
from core.work.projects.models import touch_activity

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.route import Handler, Request, Router

GITHUB_PRINCIPAL = "core:tools"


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


def _make_merge_handler(tool: GitHubTool, merge_method: str) -> Handler:
    def merge(db: Session, row: FactRow, request: Request) -> None:
        if not isinstance(request, PrMergeRequested):
            msg = f"expected PrMergeRequested, got {type(request).__name__}"
            raise TypeError(msg)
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


def register(router: Router, tool: GitHubTool, merge_method: str) -> None:
    """Register the handler that merges a Task's pull request through `tool`."""
    router.register(PrMergeRequested, _make_merge_handler(tool, merge_method))
