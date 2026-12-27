"""Upgrade of Projects in flight to the Project review."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow
from core.route import RequestRow, RequestWithdrawRequested
from core.work import StepRow, TaskRow
from development.manager.schedule import CLOSED_TASK_STATES

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.manager.manager import Manager

TASK_REASON = "Replaced by the Project review"
GATE_REASON = "Replaced by the Project review"


def retire_closing_review(manager: Manager, db: Session) -> None:
    """Retire what the Project review replaced, in Projects begun before it.

    Each open closing Task is abandoned, which closes its pull request as any
    abandoned Task's is; each held Project `validate` gate Request is
    withdrawn. Done closing Tasks and old `validate` Steps stay as history. The
    Project then reviews as any other. Running it again changes nothing.
    """
    closing = db.scalars(
        select(TaskRow)
        .where(
            TaskRow.app == manager.manifest.name,
            TaskRow.closing.is_(True),
            TaskRow.state.not_in(CLOSED_TASK_STATES),
        )
        .order_by(TaskRow.id)
    )
    for task in list(closing):
        manager.abandon_task(db, task.id, TASK_REASON)
    held = db.execute(
        select(RequestRow.id, FactRow.project_id)
        .join(FactRow, FactRow.id == RequestRow.id)
        .join(StepRow, StepRow.id == FactRow.step_id)
        .where(
            RequestRow.state == "held",
            RequestRow.app == manager.manifest.name,
            RequestRow.type == "StepAcceptRequested",
            StepRow.task_id.is_(None),
            StepRow.kind == "validate",
        )
        .order_by(RequestRow.id)
    ).all()
    for request_id, project_id in held:
        manager.submit(
            db,
            RequestWithdrawRequested(request_id=request_id, reason=GATE_REASON),
            project_id=project_id,
        )
