"""The scheduling rule: one Task at a time per Project, in position order."""

from typing import TYPE_CHECKING

from sqlalchemy import and_, func, or_, select

from core.history import FactRow
from core.inbox import NoteRow
from core.work import ProjectRow, StepRow, TaskRow
from development.models import DevTaskRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

AWAITING_ANSWER_KINDS = ("question", "decide")
CLOSED_TASK_STATES = ("done", "abandoned")
# Where a Task waits at its merge: for its checks, for its base branch to turn
# green, or at a merge gate.
AWAITING_CHECKS = "awaiting checks"
BASE_RED = "base branch red"
GATE_REASONS = ("awaiting approval: merge_pr", "awaiting approval: merge_platform_pr")
MERGE_REASONS = (AWAITING_CHECKS, BASE_RED, *GATE_REASONS)


def project_busy(db: Session, project_id: int) -> bool:
    """Whether the Project's next Task must wait.

    True while any Step of the Project is pending or active, a Project Step is
    held, a Task is active or blocked, or a Project Step awaits the owner's
    answer (an open steer or decide Note with no Task). Steps of done or
    abandoned Tasks don't count: the runner never starts them.
    """
    step = _live_step(db, project_id)
    task = db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id,
            TaskRow.state.in_(("active", "blocked")),
        )
    ).first()
    return step is not None or task is not None or _awaiting_owner(db, project_id)


def _live_step(db: Session, project_id: int) -> int | None:
    """Return a pending or active Step of the Project, or a held Project Step."""
    return db.scalars(
        select(StepRow.id)
        .outerjoin(TaskRow, TaskRow.id == StepRow.task_id)
        .where(
            StepRow.project_id == project_id,
            or_(TaskRow.id.is_(None), TaskRow.state.not_in(CLOSED_TASK_STATES)),
            or_(
                StepRow.state.in_(("pending", "active")),
                and_(StepRow.task_id.is_(None), StepRow.state == "held"),
            ),
        )
    ).first()


def _awaiting_owner(db: Session, project_id: int, *, any_task: bool = False) -> bool:
    """Whether a steer or decide Note of the Project awaits an answer.

    By default only a Project Step's Note counts (one with no Task).
    """
    query = select(NoteRow.id).where(
        NoteRow.project_id == project_id,
        NoteRow.state == "open",
        NoteRow.kind.in_(AWAITING_ANSWER_KINDS),
    )
    if not any_task:
        query = query.where(NoteRow.task_id.is_(None))
    return db.scalars(query).first() is not None


def stack_base(db: Session, project_id: int, depth: int) -> TaskRow | None:
    """Return the Task a new Task may stack on, or None.

    That is the Project's one open Task while it waits at its merge: blocked
    for one of `MERGE_REASONS`, with an open pull request, itself unstacked.
    Nothing else may run or await the owner, so no Session or answer can change
    the branch the new Task is built on. Depth two means one Task beneath and
    one above, so `depth` must be above 1.
    """
    if depth <= 1:
        return None
    if db.get_one(ProjectRow, project_id).state != "active":
        return None
    if _live_step(db, project_id) is not None or _awaiting_owner(
        db, project_id, any_task=True
    ):
        return None
    open_tasks = list(
        db.scalars(
            select(TaskRow).where(
                TaskRow.project_id == project_id,
                TaskRow.state.in_(("active", "blocked")),
            )
        )
    )
    if len(open_tasks) != 1:
        return None
    (beneath,) = open_tasks
    dev_task = db.get_one(DevTaskRow, beneath.id)
    if (
        beneath.state != "blocked"
        or beneath.blocked_reason not in MERGE_REASONS
        or dev_task.pr_state != "open"
        or dev_task.base_task_id is not None
    ):
        return None
    return beneath


def next_task(db: Session, project_id: int) -> TaskRow | None:
    """Return the Project's Ready Task with the lowest position, if any."""
    return db.scalars(
        select(TaskRow)
        .where(TaskRow.project_id == project_id, TaskRow.state == "ready")
        .order_by(TaskRow.position)
    ).first()


def ready_tasks_remain(db: Session, project_id: int) -> bool:
    """Whether the Project has any Ready Task."""
    return next_task(db, project_id) is not None


def no_open_tasks(db: Session, project_id: int) -> bool:
    """Whether every Task of the Project is done or abandoned."""
    open_task = db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id,
            TaskRow.state.not_in(CLOSED_TASK_STATES),
        )
    ).first()
    return open_task is None


def step_is_live(db: Session, step: StepRow) -> bool:
    """Whether a Step's result still matters: its Project active, its Task open.

    A Step can end after its Task or Project was abandoned; its result is then
    ignored. A Project Step also matters in a done Project.
    """
    state = db.get_one(ProjectRow, step.project_id).state
    if state != "active" and not (state == "done" and step.task_id is None):
        return False
    return (
        step.task_id is None
        or db.get_one(TaskRow, step.task_id).state not in CLOSED_TASK_STATES
    )


def open_flags(db: Session, project_id: int) -> list[NoteRow]:
    """Return the Manager's open Notes on the Project that came from a flag.

    A steer flag or a beyond flag (`notes.steer_flag_note`, `beyond_flag_note`).
    Any other open Note, such as "Merged", is not a flag and holds nothing.
    """
    notes = db.scalars(
        select(NoteRow)
        .where(
            NoteRow.project_id == project_id,
            NoteRow.raised_by == "manager:development",
            NoteRow.state == "open",
        )
        .order_by(NoteRow.id)
    )
    return [
        note
        for note in notes
        if note.provenance.get("steer") == "flag"
        or note.provenance.get("flag") == "beyond"
    ]


def latest_review(db: Session, project_id: int) -> StepRow | None:
    """Return the Project's latest Project `review` Step, if any."""
    return db.scalars(
        select(StepRow)
        .where(
            StepRow.project_id == project_id,
            StepRow.task_id.is_(None),
            StepRow.kind == "review",
        )
        .order_by(StepRow.id.desc())
    ).first()


def review_gated(db: Session, step: StepRow) -> bool:
    """Whether a Project review Step's result was ever put to the owner.

    That is whether a `StepAcceptRequested` for it exists, held, decided or
    withdrawn: the Step is `done` in each case, so its state cannot say.
    """
    return (
        db.scalars(
            select(FactRow.id)
            .where(FactRow.type == "StepAcceptRequested", FactRow.step_id == step.id)
            .limit(1)
        ).first()
        is not None
    )


def any_task_done(db: Session, project_id: int) -> bool:
    """Whether any Task of the Project is done."""
    return (
        db.scalars(
            select(TaskRow.id)
            .where(TaskRow.project_id == project_id, TaskRow.state == "done")
            .limit(1)
        ).first()
        is not None
    )


def review_round(db: Session, project_id: int) -> int:
    """Return the round the Project's next review is.

    It is 1, and one more for each earlier review whose recommendations went to
    a plan Step. Rounds count from the Project's last `ProjectReopened`: a Done
    Project that a new Task reopened starts again at round 1.
    """
    reopened = db.scalars(
        select(func.max(FactRow.id)).where(
            FactRow.type == "ProjectReopened", FactRow.project_id == project_id
        )
    ).one()
    planned = db.scalars(
        select(StepRow.input).where(
            StepRow.project_id == project_id,
            StepRow.task_id.is_(None),
            StepRow.kind == "plan",
            StepRow.id > (reopened or 0),
        )
    )
    return 1 + sum(1 for inp in planned if inp.get("review_step_id") is not None)


def last_task_step_id(db: Session, project_id: int) -> int | None:
    """Return the highest id of any Step of a Task of the Project, if any."""
    return db.scalars(
        select(func.max(StepRow.id)).where(
            StepRow.project_id == project_id, StepRow.task_id.is_not(None)
        )
    ).one()
