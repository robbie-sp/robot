from typing import TYPE_CHECKING, Protocol

from sqlalchemy import select

from core.history import FactContext, FactRow, append, ctx_of
from core.route import Handler, Request
from core.work.plan_change import (
    AbandonOp,
    CreateOp,
    EditOp,
    MoveOp,
    ProjectPlanChangeRequested,
    plan_change_errors,
)
from core.work.projects.facts import (
    ProjectAbandoned,
    ProjectAbandonRequested,
    ProjectCompleted,
    ProjectCompleteRequested,
    ProjectCreated,
    ProjectCreateRequested,
    ProjectPlanChanged,
    ProjectRevised,
)
from core.work.projects.models import ProjectRow
from core.work.slug import slugify
from core.work.steps.facts import StepCreated, StepStartRequested
from core.work.tasks.facts import (
    TaskAbandoned,
    TaskAbandonRequested,
    TaskActivated,
    TaskBlocked,
    TaskBlockRequested,
    TaskCompleted,
    TaskCompleteRequested,
    TaskCreated,
    TaskEdited,
    TaskMoved,
    TaskPlanAccepted,
    TaskPlanAcceptRequested,
    TaskUnblocked,
    TaskUnblockRequested,
)
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

WORK_PRINCIPAL = "core:work"
CLEANUP_TITLE = "Clean up design documents"
OPEN_TASK_STATES = ("ready", "active", "blocked")


class GitHubCloser(Protocol):
    """Closes a pull request on GitHub."""

    def pr_close(self, repo: str, number: int) -> None:
        """Close pull request `number` of `repo`."""
        ...


class PlanChangeInvalid(ValueError):  # noqa: N818
    """A plan change breaks the rules of `plan_change_errors`."""


class TaskNotBlocked(Exception):  # noqa: N818
    """The Task is not blocked, so it cannot be unblocked."""


class TaskNotOpen(Exception):  # noqa: N818
    """The Task is done or abandoned, so it cannot be abandoned."""


def _expect[R: Request](request: Request, request_type: type[R]) -> R:
    if not isinstance(request, request_type):
        msg = f"expected {request_type.__name__}, got {type(request).__name__}"
        raise TypeError(msg)
    return request


def _ctx(
    row: FactRow,
    *,
    project_id: int,
    task_id: int | None = None,
    step_id: int | None = None,
) -> FactContext:
    """Context for a Fact this handler appends, naming what it is about."""
    return ctx_of(row, WORK_PRINCIPAL, request_id=row.id).model_copy(
        update={"project_id": project_id, "task_id": task_id, "step_id": step_id}
    )


def create_project(db: Session, row: FactRow, request: Request) -> None:
    """Create the Project, with id = this Fact's id, and its cleanup Task."""
    create = _expect(request, ProjectCreateRequested)
    ctx = _ctx(row, project_id=row.id)
    append(
        db,
        ProjectCreated(
            project_id=row.id,
            repo=create.repo,
            base_branch=create.base_branch,
            title=create.title,
            goal=create.goal,
            slug=create.slug,
        ),
        ctx,
    )
    append(
        db,
        TaskCreated(
            project_id=row.id,
            task_type="cleanup",
            title=CLEANUP_TITLE,
            description=(
                f"Delete docs/projects/{create.slug}/ after moving what must last "
                "into code or long-lived documents."
            ),
            position=1,
        ),
        ctx,
    )


def start_step(db: Session, row: FactRow, request: Request) -> None:
    """Create a pending Step, id = this Fact's id, and activate a Ready Task."""
    start = _expect(request, StepStartRequested)
    append(
        db,
        StepCreated(
            step_id=row.id,
            kind=start.kind,
            project_id=start.project_id,
            task_id=start.task_id,
            input=start.input,
        ),
        _ctx(row, project_id=start.project_id, task_id=start.task_id, step_id=row.id),
    )
    if start.task_id is None:
        return
    task = db.get_one(TaskRow, start.task_id)
    if task.project_id != start.project_id:
        msg = f"task {task.id} is not a task of project {start.project_id}"
        raise ValueError(msg)
    if task.state == "ready":
        slug = db.get_one(ProjectRow, start.project_id).slug
        append(
            db,
            TaskActivated(
                task_id=task.id,
                branch=(
                    f"dev/{slug}/{task.position}-"
                    f"{slugify(task.title, f'task-{task.id}')}"
                ),
            ),
            _ctx(row, project_id=start.project_id, task_id=task.id, step_id=row.id),
        )


def _position_after(db: Session, project_id: int, after: int | str | None) -> int:
    if after is None:
        cleanup = db.execute(
            select(TaskRow).where(
                TaskRow.project_id == project_id, TaskRow.task_type == "cleanup"
            )
        ).scalar_one()
        return cleanup.position
    if isinstance(after, str):
        msg = f"unresolved reference {after}"
        raise TypeError(msg)
    return db.get_one(TaskRow, after).position + 1


def change_project_plan(db: Session, row: FactRow, request: Request) -> None:
    """Apply a plan change's ops in order, then the revision, then record it."""
    change_request = _expect(request, ProjectPlanChangeRequested)
    project_id = change_request.project_id
    change = change_request.change
    errors = plan_change_errors(db, project_id, change)
    if errors:
        msg = "; ".join(errors)
        raise PlanChangeInvalid(msg)
    created: dict[int, int] = {}
    for index, op in enumerate(change.ops):
        match op:
            case CreateOp():
                after = (
                    created[int(op.after.removeprefix("new:"))]
                    if isinstance(op.after, str)
                    else op.after
                )
                created_row = append(
                    db,
                    TaskCreated(
                        project_id=project_id,
                        task_type="build",
                        title=op.title,
                        description=op.description,
                        position=_position_after(db, project_id, after),
                    ),
                    _ctx(row, project_id=project_id),
                )
                created[index] = created_row.id
            case EditOp():
                task = db.get_one(TaskRow, op.task_id)
                append(
                    db,
                    TaskEdited(
                        task_id=task.id,
                        title=task.title if op.title is None else op.title,
                        description=(
                            task.description
                            if op.description is None
                            else op.description
                        ),
                    ),
                    _ctx(row, project_id=project_id, task_id=task.id),
                )
            case MoveOp():
                append(
                    db,
                    TaskMoved(task_id=op.task_id, after_task_id=op.after),
                    _ctx(row, project_id=project_id, task_id=op.task_id),
                )
            case AbandonOp():
                append(
                    db,
                    TaskAbandoned(
                        task_id=op.task_id, reason=op.reason, by=row.principal
                    ),
                    _ctx(row, project_id=project_id, task_id=op.task_id),
                )
    if change.project is not None:
        append(
            db,
            ProjectRevised(
                project_id=project_id,
                title=change.project.title,
                goal=change.project.goal,
            ),
            _ctx(row, project_id=project_id),
        )
    append(
        db,
        ProjectPlanChanged(project_id=project_id, step_id=change_request.step_id),
        _ctx(row, project_id=project_id, step_id=change_request.step_id),
    )


def accept_task_plan(db: Session, row: FactRow, request: Request) -> None:
    """Record that a Task's plan was accepted."""
    accept = _expect(request, TaskPlanAcceptRequested)
    task = db.get_one(TaskRow, accept.task_id)
    append(
        db,
        TaskPlanAccepted(task_id=task.id, commit_sha=accept.commit_sha),
        _ctx(row, project_id=task.project_id, task_id=task.id, step_id=accept.step_id),
    )


def block_task(db: Session, row: FactRow, request: Request) -> None:
    """Block a Task."""
    block = _expect(request, TaskBlockRequested)
    task = db.get_one(TaskRow, block.task_id)
    append(
        db,
        TaskBlocked(task_id=task.id, blocked_on=block.blocked_on, reason=block.reason),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def unblock_task(db: Session, row: FactRow, request: Request) -> None:
    """Unblock a blocked Task."""
    unblock = _expect(request, TaskUnblockRequested)
    task = db.get_one(TaskRow, unblock.task_id)
    if task.state != "blocked":
        msg = f"task {task.id} is {task.state}, not blocked"
        raise TaskNotBlocked(msg)
    append(
        db,
        TaskUnblocked(task_id=task.id),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def _abandon_task(
    db: Session, row: FactRow, github: GitHubCloser, task: TaskRow, reason: str
) -> None:
    if task.state not in OPEN_TASK_STATES:
        msg = f"task {task.id} is {task.state}, not open"
        raise TaskNotOpen(msg)
    if task.pr_number is not None:
        github.pr_close(db.get_one(ProjectRow, task.project_id).repo, task.pr_number)
    append(
        db,
        TaskAbandoned(task_id=task.id, reason=reason, by=row.principal),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def make_abandon_task_handler(github: GitHubCloser) -> Handler:
    """Build the TaskAbandonRequested handler, closing an open PR through `github`."""

    def abandon_task(db: Session, row: FactRow, request: Request) -> None:
        abandon = _expect(request, TaskAbandonRequested)
        task = db.get_one(TaskRow, abandon.task_id)
        _abandon_task(db, row, github, task, abandon.reason)

    return abandon_task


def complete_task(db: Session, row: FactRow, request: Request) -> None:
    """Record a Task's completion."""
    complete = _expect(request, TaskCompleteRequested)
    task = db.get_one(TaskRow, complete.task_id)
    append(
        db,
        TaskCompleted(
            task_id=task.id,
            pr_number=complete.pr_number,
            touched_core=complete.touched_core,
        ),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def make_abandon_project_handler(github: GitHubCloser) -> Handler:
    """Build the ProjectAbandonRequested handler, closing PRs through `github`."""

    def abandon_project(db: Session, row: FactRow, request: Request) -> None:
        abandon = _expect(request, ProjectAbandonRequested)
        open_tasks = db.scalars(
            select(TaskRow)
            .where(
                TaskRow.project_id == abandon.project_id,
                TaskRow.state.in_(OPEN_TASK_STATES),
            )
            .order_by(TaskRow.position)
        ).all()
        for task in open_tasks:
            _abandon_task(db, row, github, task, abandon.reason)
        append(
            db,
            ProjectAbandoned(project_id=abandon.project_id, reason=abandon.reason),
            _ctx(row, project_id=abandon.project_id),
        )

    return abandon_project


def complete_project(db: Session, row: FactRow, request: Request) -> None:
    """Record a Project's completion."""
    complete = _expect(request, ProjectCompleteRequested)
    append(
        db,
        ProjectCompleted(project_id=complete.project_id),
        _ctx(row, project_id=complete.project_id),
    )
