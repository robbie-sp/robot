"""The situations a Manager Step is asked about, and the moves each one offers.

A situation is a point where fixed code cannot say what the work does next
(`manager.ask`). The code that asks names the situation and the Fact that raised it.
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

type Situation = Literal[
    "stop", "flag", "rounds", "comments", "beneath", "owner_note", "idle"
]

# Every action but `review` is a move of a Task situation, and the Project situations
# use only these.
PROJECT_ACTIONS: tuple[Action, ...] = ("plan", "design", "review", "answer", "none")
TASK_ACTIONS: tuple[Action, ...] = ("execute", "plan", "design", "answer", "none")
BENEATH_ACTIONS: tuple[Action, ...] = ("rebase", "replan", "none")
SITUATIONS: tuple[Situation, ...] = get_args(Situation.__value__)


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


def offered(scope_task_id: int | None, situation: Situation) -> tuple[Action, ...]:
    """Return the actions a Manager Step may propose at `situation`.

    A Project scope offers the moves on the plan and the design. A Task scope
    offers the moves on the Task, and a Task beneath that was abandoned only
    rebase and re-plan. No scope offers a move that merges, accepts or
    abandons: code offers those as responses of its own.
    """
    if scope_task_id is None:
        # A flag asks no question: a Step that stopped is asked at `stop`.
        return tuple(a for a in PROJECT_ACTIONS if situation != "flag" or a != "answer")
    if situation == "beneath":
        return BENEATH_ACTIONS
    if situation == "comments":
        return (*TASK_ACTIONS, "dismiss_items")
    return TASK_ACTIONS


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
