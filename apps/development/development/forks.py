"""The forks a Manager Step is asked about, and the moves each one offers.

A fork is a place where fixed code cannot say what the work does next
(`manager.ask`). The code that asks names the fork and the Fact that raised it.
"""

from typing import TYPE_CHECKING, Literal, get_args

from sqlalchemy import select

from core.history import FactRow, payload_of
from core.sources import ItemRow
from core.work import StepDone, StepRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.outcomes import Action

COMMENT_KINDS = ("pr_comment", "review_comment", "review")
CHECK_KINDS = ("check_failed", "pr_conflict")
ANSWERABLE_KINDS = (*COMMENT_KINDS, *CHECK_KINDS)

type Fork = Literal[
    "stop", "flag", "rounds", "comments", "beneath", "owner_note", "idle"
]

# The moves of each fork a Task is asked about, and no other fork is. A move is
# listed only if, once applied, the Task goes on, asks or waits.
TASK_ACTIONS: dict[Fork, tuple[Action, ...]] = {
    "stop": ("execute", "replan", "answer", "none"),
    "rounds": ("execute", "replan", "none"),
    "comments": ("execute", "dismiss_items", "none"),
    "beneath": ("rebase", "replan", "none"),
}
# The moves of a Project's forks; `stop` offers `answer` besides.
PROJECT_ACTIONS: tuple[Action, ...] = ("plan", "design", "review", "none")
FORKS: tuple[Fork, ...] = get_args(Fork.__value__)


def unhandled_item_ids(db: Session, task_id: int, kinds: tuple[str, ...]) -> list[int]:
    """Return the ids of the Task's unhandled items of `kinds`, oldest first."""
    return list(
        db.scalars(
            select(ItemRow.id)
            .where(
                ItemRow.task_id == task_id,
                ItemRow.kind.in_(kinds),
                ItemRow.handled.is_(False),
            )
            .order_by(ItemRow.id)
        )
    )


def offered(scope_task_id: int | None, fork: Fork) -> tuple[Action, ...]:
    """Return the actions a Manager Step may propose at `fork`.

    A Project scope offers the moves on the plan and the design. A Task scope
    offers the moves on the Task: none of the Project's, which would leave the
    Task waiting for nothing. Only a Step that stopped asked a question, so only
    `stop` offers `answer`. No scope offers a move that merges, accepts or
    abandons: code offers those as responses of its own.
    """
    if scope_task_id is not None:
        return TASK_ACTIONS[fork]
    return (*PROJECT_ACTIONS, "answer") if fork == "stop" else PROJECT_ACTIONS


def trigger_step(db: Session, fact_id: int) -> StepRow | None:
    """Return the Step a `StepDone` Fact is about, if it is one."""
    payload = payload_of(db.get_one(FactRow, fact_id))
    return db.get(StepRow, payload.step_id) if isinstance(payload, StepDone) else None


def done_fact_id(db: Session, step: StepRow) -> int:
    """Return the id of the Fact that said `step` is done."""
    found = db.scalars(
        select(FactRow.id).where(FactRow.type == "StepDone", FactRow.step_id == step.id)
    ).first()
    if found is None:
        msg = f"Step {step.id} has no StepDone Fact"
        raise ValueError(msg)
    return found
