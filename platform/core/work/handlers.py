from typing import TYPE_CHECKING, cast

from sqlalchemy import func, select

from core.history import FactContext, FactRow, append, ctx_of
from core.route import Request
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
    ProjectPaused,
    ProjectPauseRequested,
    ProjectPlanChanged,
    ProjectRanked,
    ProjectRankRequested,
    ProjectReopened,
    ProjectRevised,
    ProjectReviseRequested,
    ProjectUnpaused,
    ProjectUnpauseRequested,
)
from core.work.projects.models import ProjectRow
from core.work.projects.ranking import last_rank
from core.work.steps.facts import (
    StepAccepted,
    StepAcceptRequested,
    StepCreated,
    StepStartRequested,
)
from core.work.steps.models import StepRow
from core.work.tasks.facts import (
    TaskAbandoned,
    TaskAbandonRequested,
    TaskActivated,
    TaskBlocked,
    TaskBlockRequested,
    TaskCompleted,
    TaskCompleteRequested,
    TaskCreated,
    TaskCreateRequested,
    TaskEdited,
    TaskMoved,
    TaskUnblocked,
    TaskUnblockRequested,
)
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp
    from core.route import Handler, Validator

WORK_PRINCIPAL = "core:work"
OPEN_TASK_STATES = ("ready", "active", "blocked")


class PlanChangeInvalid(ValueError):  # noqa: N818
    """A plan change breaks the rules of `plan_change_errors`."""


class StepKindInvalid(ValueError):  # noqa: N818
    """The app's manifest declares no such Step kind, or no gate to accept it at."""


class StepNotDone(ValueError):  # noqa: N818
    """Only a done Step's result can be accepted."""


class TaskTypeInvalid(ValueError):  # noqa: N818
    """The app's manifest declares no such Task type."""


class ClosingTaskExists(ValueError):  # noqa: N818
    """The Project already has its one closing Task."""


class TaskWithoutProject(ValueError):  # noqa: N818
    """The app's manifest requires every Task to belong to a Project."""


class ClosingTaskWithoutProject(ValueError):  # noqa: N818
    """A Task with no Project cannot be a closing Task."""


class ProjectReviseInvalid(ValueError):  # noqa: N818
    """The revision is empty, or its Project is missing or not active."""


class ProjectNotActive(ValueError):  # noqa: N818
    """The owner ranks, pauses or unpauses a Project that is missing or not active."""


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
    project_id: int | None,
    task_id: int | None = None,
    step_id: int | None = None,
) -> FactContext:
    """Context for a Fact this handler appends, naming what it is about."""
    return ctx_of(row, WORK_PRINCIPAL, request_id=row.id).model_copy(
        update={"project_id": project_id, "task_id": task_id, "step_id": step_id}
    )


def create_project(db: Session, row: FactRow, request: Request) -> None:
    """Create the Project, with id = this Fact's id."""
    create = _expect(request, ProjectCreateRequested)
    append(
        db,
        ProjectCreated(
            project_id=row.id,
            title=create.title,
            goal=create.goal,
            subject=create.subject,
        ),
        _ctx(row, project_id=row.id),
    )


def _check_task_type(
    apps: Mapping[str, InstalledApp], app: str, task_type: str
) -> None:
    declared = list(apps[app].manifest.task_types)
    if task_type not in declared:
        msg = f"Task type {task_type!r} is not one of {app}'s task_types: {declared}"
        raise TaskTypeInvalid(msg)


def _context_app(row: FactRow) -> str:
    """Return the app the Request's context names; a Task with no Project needs it."""
    if row.app is None:
        msg = f"{row.type} {row.id} names no app, and has no Project to take one from"
        raise ValueError(msg)
    return row.app


def _closing_task(db: Session, project_id: int) -> TaskRow | None:
    return db.scalars(
        select(TaskRow).where(TaskRow.project_id == project_id, TaskRow.closing)
    ).one_or_none()


def _last_position(db: Session, project_id: int) -> int:
    """Return the position after every Task of the Project."""
    last = db.scalar(
        select(func.max(TaskRow.position)).where(TaskRow.project_id == project_id)
    )
    return 1 if last is None else last + 1


def _position_before_closing(db: Session, project_id: int) -> int:
    """Return the position just before the closing Task, or last if none."""
    closing = _closing_task(db, project_id)
    if closing is None:
        return _last_position(db, project_id)
    # A Task in a Project has a position.
    return cast("int", closing.position)


def make_task_create_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Reject a Task of a type its Project's app does not declare.

    Also reject a second closing Task in the same Project, and a closing Task with
    no Project. A Task with no Project has no Project to take the app from, so
    `make_create_task` checks its type against the app of the Request's context.
    """

    def check(db: Session, request: Request) -> Request:
        create = _expect(request, TaskCreateRequested)
        if create.project_id is None:
            if create.closing:
                msg = "a Task with no Project cannot be a closing Task"
                raise ClosingTaskWithoutProject(msg)
            return create
        project = db.get_one(ProjectRow, create.project_id)
        _check_task_type(apps, project.app, create.task_type)
        if create.closing and (closing := _closing_task(db, project.id)) is not None:
            msg = f"project {project.id} already has a closing Task: {closing.id}"
            raise ClosingTaskExists(msg)
        return create

    return check


def _reopen_if_done(db: Session, row: FactRow, project_id: int) -> None:
    """Make a done Project active again; the only place that transition happens."""
    if db.get_one(ProjectRow, project_id).state == "done":
        append(
            db, ProjectReopened(project_id=project_id), _ctx(row, project_id=project_id)
        )


def make_create_task(apps: Mapping[str, InstalledApp]) -> Handler:
    """Create a Task: a closing Task last, any other just before the closing one.

    A Task with no Project has no position, and its type is checked here against
    the app that made the Request. An app whose manifest sets `tasks_need_project`
    has such a Task refused.
    """

    def create_task(db: Session, row: FactRow, request: Request) -> None:
        create = _expect(request, TaskCreateRequested)
        if create.project_id is None:
            app = _context_app(row)
            if apps[app].manifest.tasks_need_project:
                msg = f"{app} requires every Task to belong to a Project"
                raise TaskWithoutProject(msg)
            _check_task_type(apps, app, create.task_type)
            position = None
        elif create.closing:
            position = _last_position(db, create.project_id)
        else:
            _reopen_if_done(db, row, create.project_id)
            position = _position_before_closing(db, create.project_id)
        append(
            db,
            TaskCreated(
                project_id=create.project_id,
                task_type=create.task_type,
                title=create.title,
                description=create.description,
                position=position,
                closing=create.closing,
            ),
            _ctx(row, project_id=create.project_id),
        )

    return create_task


def _step_scope(db: Session, start: StepStartRequested) -> tuple[str, TaskRow | None]:
    """Return the app a Step is of, and its Task if it has one.

    A Task's Step is of the Task's app and Project (none, for a Task with no
    Project); a Project Step is of the Project's app.
    """
    if start.task_id is None:
        # `StepStartRequested` requires a project_id when there is no task_id.
        return db.get_one(ProjectRow, cast("int", start.project_id)).app, None
    task = db.get_one(TaskRow, start.task_id)
    if task.project_id != start.project_id:
        msg = f"task {task.id} is not a task of project {start.project_id}"
        raise ValueError(msg)
    return task.app, task


def make_step_start_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Reject a Step of a kind its app's manifest does not declare.

    A Project Step's kind must be one of `project_steps`; a Task Step's one of
    its Task type's `steps`.
    """

    def check(db: Session, request: Request) -> Request:
        start = _expect(request, StepStartRequested)
        app, task = _step_scope(db, start)
        if task is None:
            declared = apps[app].manifest.project_steps
            where = f"{app}'s project_steps"
        else:
            declared = apps[app].manifest.task_types[task.task_type].steps
            where = f"the steps of {app}'s task type {task.task_type}"
        if start.kind not in declared:
            msg = f"Step kind {start.kind!r} is not one of {where}: {declared}"
            raise StepKindInvalid(msg)
        return start

    return check


def start_step(db: Session, row: FactRow, request: Request) -> None:
    """Create a pending Step, id = this Fact's id, and activate a Ready Task."""
    start = _expect(request, StepStartRequested)
    app, task = _step_scope(db, start)
    append(
        db,
        StepCreated(
            step_id=row.id,
            app=app,
            kind=start.kind,
            project_id=start.project_id,
            task_id=start.task_id,
            input=start.input,
        ),
        _ctx(row, project_id=start.project_id, task_id=start.task_id, step_id=row.id),
    )
    if task is not None and task.state == "ready":
        append(
            db,
            TaskActivated(task_id=task.id),
            _ctx(row, project_id=start.project_id, task_id=task.id, step_id=row.id),
        )


def make_step_accept_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Set a Step acceptance's gate from the manifest.

    A Task Step's gate is its Task type's `gates`; a Project Step's is the app's
    `project_gates`. The gate is Core's to derive, so whatever the requester sent
    is overwritten. A Step that is not done, or a kind the manifest names no gate
    for, is rejected.
    """

    def check(db: Session, request: Request) -> Request:
        accept = _expect(request, StepAcceptRequested)
        step = db.get_one(StepRow, accept.step_id)
        if step.state != "done":
            msg = (
                f"step {step.id} is {step.state}, not done: it has no result to accept"
            )
            raise StepNotDone(msg)
        if step.task_id is None:
            project_gates = apps[step.app].manifest.project_gates
            if step.kind not in project_gates:
                msg = (
                    f"{step.app}'s project_gates name no gate accepting "
                    f"a {step.kind!r} Project Step"
                )
                raise StepKindInvalid(msg)
            return accept.model_copy(update={"gate_name": project_gates[step.kind]})
        task = db.get_one(TaskRow, step.task_id)
        gates = apps[task.app].manifest.task_types[task.task_type].gates
        if step.kind not in gates:
            msg = (
                f"{task.app}'s task type {task.task_type} names no gate "
                f"accepting a {step.kind!r} Step"
            )
            raise StepKindInvalid(msg)
        return accept.model_copy(update={"gate_name": gates[step.kind]})

    return check


def accept_step(db: Session, row: FactRow, request: Request) -> None:
    """Record that a Step's result was accepted."""
    accept = _expect(request, StepAcceptRequested)
    step = db.get_one(StepRow, accept.step_id)
    append(
        db,
        StepAccepted(step_id=step.id),
        _ctx(row, project_id=step.project_id, task_id=step.task_id, step_id=step.id),
    )


def _position_after(db: Session, project_id: int, after: int | str | None) -> int:
    if after is None:
        return _position_before_closing(db, project_id)
    if isinstance(after, str):
        msg = f"unresolved reference {after}"
        raise TypeError(msg)
    # `after` is a Task of the Project, so it has a position.
    return cast("int", db.get_one(TaskRow, after).position) + 1


def make_plan_change_check(apps: Mapping[str, InstalledApp]) -> Validator:
    """Reject a plan change creating a Task of a type its app does not declare."""

    def check(db: Session, request: Request) -> Request:
        change = _expect(request, ProjectPlanChangeRequested)
        app = db.get_one(ProjectRow, change.project_id).app
        for op in change.change.ops:
            if isinstance(op, CreateOp):
                _check_task_type(apps, app, op.task_type)
        return change

    return check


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
                _reopen_if_done(db, row, project_id)
                after = (
                    created[int(op.after.removeprefix("new:"))]
                    if isinstance(op.after, str)
                    else op.after
                )
                created_row = append(
                    db,
                    TaskCreated(
                        project_id=project_id,
                        task_type=op.task_type,
                        title=op.title,
                        description=op.description,
                        position=_position_after(db, project_id, after),
                        closing=False,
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


def _abandon_task(db: Session, row: FactRow, task: TaskRow, reason: str) -> None:
    if task.state not in OPEN_TASK_STATES:
        msg = f"task {task.id} is {task.state}, not open"
        raise TaskNotOpen(msg)
    append(
        db,
        TaskAbandoned(task_id=task.id, reason=reason, by=row.principal),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def abandon_task(db: Session, row: FactRow, request: Request) -> None:
    """Abandon an open Task."""
    abandon = _expect(request, TaskAbandonRequested)
    _abandon_task(db, row, db.get_one(TaskRow, abandon.task_id), abandon.reason)


def complete_task(db: Session, row: FactRow, request: Request) -> None:
    """Record the completion of an open Task."""
    complete = _expect(request, TaskCompleteRequested)
    task = db.get_one(TaskRow, complete.task_id)
    if task.state not in OPEN_TASK_STATES:
        msg = f"task {task.id} is {task.state}, not open"
        raise TaskNotOpen(msg)
    append(
        db,
        TaskCompleted(task_id=task.id),
        _ctx(row, project_id=task.project_id, task_id=task.id),
    )


def abandon_project(db: Session, row: FactRow, request: Request) -> None:
    """Abandon a Project and each of its open Tasks."""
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
        _abandon_task(db, row, task, abandon.reason)
    append(
        db,
        ProjectAbandoned(project_id=abandon.project_id, reason=abandon.reason),
        _ctx(row, project_id=abandon.project_id),
    )


def revise_project(db: Session, row: FactRow, request: Request) -> None:
    """Change an active or done Project's title and goal; emit nothing if unchanged."""
    revise = _expect(request, ProjectReviseRequested)
    title, goal = revise.title.strip(), revise.goal.strip()
    if not title or not goal:
        msg = "a Project needs a title and a goal"
        raise ProjectReviseInvalid(msg)
    project = db.get(ProjectRow, revise.project_id)
    if project is None:
        msg = f"project {revise.project_id} does not exist"
        raise ProjectReviseInvalid(msg)
    if project.state not in ("active", "done"):
        msg = f"project {project.id} is {project.state}, not active or done"
        raise ProjectReviseInvalid(msg)
    if (title, goal) == (project.title, project.goal):
        return
    append(
        db,
        ProjectRevised(project_id=project.id, title=title, goal=goal),
        _ctx(row, project_id=project.id),
    )


def _active_project(db: Session, project_id: int) -> ProjectRow:
    """Return the active Project with this id, or raise `ProjectNotActive`."""
    project = db.get(ProjectRow, project_id)
    if project is None:
        msg = f"project {project_id} does not exist"
        raise ProjectNotActive(msg)
    if project.state != "active":
        msg = f"project {project_id} is {project.state}, not active"
        raise ProjectNotActive(msg)
    return project


def rank_project(db: Session, row: FactRow, request: Request) -> None:
    """Move an active Project in the ranking; emit nothing if it stays in place."""
    ranked = _expect(request, ProjectRankRequested)
    project = _active_project(db, ranked.project_id)
    rank = min(ranked.rank, last_rank(db))
    if rank == project.rank:
        return
    append(
        db,
        ProjectRanked(project_id=project.id, rank=rank),
        _ctx(row, project_id=project.id),
    )


def pause_project(db: Session, row: FactRow, request: Request) -> None:
    """Pause an active Project; emit nothing if it is paused already."""
    project = _active_project(db, _expect(request, ProjectPauseRequested).project_id)
    if not project.paused:
        append(
            db, ProjectPaused(project_id=project.id), _ctx(row, project_id=project.id)
        )


def unpause_project(db: Session, row: FactRow, request: Request) -> None:
    """End an active Project's pause; emit nothing if it is not paused."""
    project = _active_project(db, _expect(request, ProjectUnpauseRequested).project_id)
    if project.paused:
        append(
            db, ProjectUnpaused(project_id=project.id), _ctx(row, project_id=project.id)
        )


def complete_project(db: Session, row: FactRow, request: Request) -> None:
    """Record a Project's completion."""
    complete = _expect(request, ProjectCompleteRequested)
    append(
        db,
        ProjectCompleted(project_id=complete.project_id),
        _ctx(row, project_id=complete.project_id),
    )
