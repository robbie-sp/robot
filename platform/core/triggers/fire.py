"""One firing: the Fact that records it and the Request that is its effect.

Used by the Scheduler for schedule and event Triggers, and by the handler of
`TriggerFireRequested` for on-request ones.
"""

from string import Template
from typing import TYPE_CHECKING

from pydantic import TypeAdapter
from sqlalchemy import update

from core.history import FactContext, append
from core.triggers.facts import TriggerFailed, TriggerFired
from core.triggers.models import TriggerRow
from core.triggers.spec import TriggerSpec
from core.work.steps.facts import StepStartRequested
from core.work.tasks.facts import TaskCreateRequested
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.route import Request, Router

SCHEDULER_PRINCIPAL = "core:scheduler"
SPEC = TypeAdapter[TriggerSpec](TriggerSpec)


class FiringInvalid(ValueError):  # noqa: N818
    """The action cannot be made from the Fact that fired the Trigger."""


def spec_of(trigger: TriggerRow) -> TriggerSpec:
    """Return the validated spec a row holds."""
    return SPEC.validate_python(trigger.spec)


def _action(
    db: Session,
    trigger: TriggerRow,
    spec: TriggerSpec,
    values: Mapping[str, str],
    source: FactRow | None,
) -> tuple[Request, FactContext]:
    """Build the action's Request and its context, from `$name` values."""
    ctx = FactContext(principal=SCHEDULER_PRINCIPAL, app=trigger.app)
    create = spec.action.create_task
    if create is not None:
        return (
            TaskCreateRequested(
                project_id=None,
                task_type=create.task_type,
                title=Template(create.title).substitute(values),
                description=Template(create.description).substitute(values),
            ),
            ctx,
        )
    start = spec.action.start_step
    # `Action` is exactly one of the two.
    if start is None or source is None or source.task_id is None:
        msg = "start_step needs a Fact that names a Task"
        raise FiringInvalid(msg)
    task = db.get_one(TaskRow, source.task_id)
    if task.app != trigger.app:
        msg = f"task {task.id} is of {task.app}, not {trigger.app}"
        raise FiringInvalid(msg)
    return (
        StepStartRequested(
            kind=start.kind,
            project_id=task.project_id,
            task_id=task.id,
            input=start.input,
        ),
        ctx.model_copy(update={"project_id": task.project_id, "task_id": task.id}),
    )


def fire(  # noqa: PLR0913
    db: Session,
    router: Router,
    trigger: TriggerRow,
    *,
    values: Mapping[str, str],
    source: FactRow | None,
    due_at: datetime | None,
    late: bool,
    next_fire_at: datetime | None,
) -> bool:
    """Record the firing and make its action; return whether the action succeeded.

    Both are in a savepoint: an action the route denies, rejects or that raises
    rolls the firing back, and `TriggerFailed` is recorded instead. Either way
    `next_fire_at` moves on, so a failing Trigger neither stops its subscriber nor
    retries every tick.
    """
    trigger_id, app = trigger.id, trigger.app
    source_id = None if source is None else source.id
    spec = spec_of(trigger)
    # SQLite's driver opens its transaction at the first write, and a savepoint
    # opened before it would commit when released; a no-op write opens it first.
    db.execute(
        update(TriggerRow).where(TriggerRow.id == trigger_id).values(id=trigger_id)
    )
    ctx = FactContext(principal=SCHEDULER_PRINCIPAL, app=app)
    try:
        with db.begin_nested():
            append(
                db,
                TriggerFired(
                    trigger_id=trigger_id,
                    due_at=due_at,
                    late=late,
                    next_fire_at=next_fire_at,
                    source_fact_id=source_id,
                ),
                ctx,
            )
            request, request_ctx = _action(db, trigger, spec, values, source)
            router.submit(db, request, request_ctx)
    except Exception as exc:  # noqa: BLE001 (any failure of the action is recorded)
        append(
            db,
            TriggerFailed(
                trigger_id=trigger_id,
                error=f"{type(exc).__name__}: {exc}",
                next_fire_at=next_fire_at,
                source_fact_id=source_id,
            ),
            ctx,
        )
        return False
    return True
