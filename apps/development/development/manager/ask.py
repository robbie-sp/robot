"""Asking the Manager Step at a fork, and what to do when it cannot judge.

One Step is asked per question, save that a question about comments stops
counting once its Note is answered.

Code calls `ask` where it cannot tell what the work does next. The agent only
proposes a move; `moves` checks it, then starts a draft or asks the owner.
"""

import json
import logging
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from core.history import FactRow
from core.inbox import NoteRow
from core.work import ProjectRow, StepKindInvalid, StepRow, StepStartRequested, TaskRow
from development.manager import schedule
from development.manager.notes import unavailable_note
from development.steps import StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from development.forks import Fork
    from development.manager.manager import Manager

logger = logging.getLogger(__name__)

AWAITING_MANAGER = "awaiting the Manager"
MANAGE = "manage"


def _manage_steps(db: Session, project_id: int) -> list[tuple[StepRow, StepInput]]:
    steps = db.scalars(
        select(StepRow)
        .where(StepRow.project_id == project_id, StepRow.kind == MANAGE)
        .order_by(StepRow.id)
    )
    return [(step, StepInput.from_json(step.input)) for step in steps]


def pending_for(db: Session, project_id: int, task_id: int) -> bool:
    """Whether a Manager Step about the Task has yet to finish."""
    return any(
        inp.scope_task_id == task_id and step.state in {"pending", "active"}
        for step, inp in _manage_steps(db, project_id)
    )


def _answered(db: Session, step: StepRow) -> bool:
    """Whether the Step is done and no Note recommending its move is open.

    A move applied without asking raises no such Note.
    """
    return step.state == "done" and (
        db.scalars(
            select(NoteRow.id).where(
                NoteRow.project_id == step.project_id,
                NoteRow.provenance["manage_step_id"].as_string() == str(step.id),
                NoteRow.state == "open",
            )
        ).first()
        is None
    )


def _asked(db: Session, project_id: int, inp: StepInput) -> bool:
    """Whether the question was asked already, or a Step about comments waits.

    A comments Step still pending reads every unhandled item when it starts, so
    one that waits already covers whatever arrived since it was asked.

    A comment may be left unhandled by the answer to its question, so there only
    the latest Step about the Fact counts, until its move is applied or its Note is
    answered or cleared.
    """
    steps = [
        (step, other)
        for step, other in _manage_steps(db, project_id)
        if other.scope_task_id == inp.scope_task_id
    ]
    if inp.fork != "comments":
        return any(
            other.trigger_fact_id == inp.trigger_fact_id
            and other.fork == inp.fork
            and not other.owner_text
            for _, other in steps
        )
    if any(s.state == "pending" and other.fork == "comments" for s, other in steps):
        return True
    same = [
        step for step, other in steps if other.trigger_fact_id == inp.trigger_fact_id
    ]
    return bool(same) and not _answered(db, same[-1])


def ask(  # noqa: PLR0913, PLR0917
    manager: Manager,
    db: Session,
    project_id: int,
    scope_task_id: int | None,
    fork: Fork,
    trigger_fact_id: int,
    owner_text: str | None = None,
) -> None:
    """Start the Manager Step that judges the `fork` `trigger_fact_id` raised.

    One Step starts per scope and Fact; a comment's Fact is asked about again
    once its question is answered.

    Nothing starts when the Project is not active or the Task is closed. If the
    Step cannot be started, the owner is told so, and the work waits.
    """
    if db.get_one(ProjectRow, project_id).state != "active":
        return
    if (
        scope_task_id is not None
        and db.get_one(TaskRow, scope_task_id).state in schedule.CLOSED_TASK_STATES
    ):
        return
    inp = StepInput(
        fork=fork,
        scope_task_id=scope_task_id,
        trigger_fact_id=trigger_fact_id,
        owner_text=owner_text,
    )
    if owner_text is None and _asked(db, project_id, inp):
        return
    start(manager, db, project_id, inp)


def start(manager: Manager, db: Session, project_id: int, inp: StepInput) -> None:
    """Start a Manager Step with `inp` now, without asking whether it was asked."""
    try:
        manager.submit(
            db,
            StepStartRequested(
                kind=MANAGE, project_id=project_id, task_id=None, input=inp.to_json()
            ),
            project_id=project_id,
        )
    except StepKindInvalid as error:
        logger.warning("the Manager Step could not start: %s", error)
        cannot_judge(manager, db, project_id, inp, str(error))


def cannot_judge(
    manager: Manager, db: Session, project_id: int, inp: StepInput, cause: str
) -> None:
    """Tell the owner a fork could not be judged; its Task waits for the answer.

    No fixed rule takes the Manager's place: "run it again" starts a Step that
    reads the situation then, and "abandon" ends the Task, or the Project.
    """
    if inp.trigger_fact_id is None or inp.fork is None:
        msg = "a Manager Step with no question cannot be judged"
        raise ValueError(msg)
    project = db.get_one(ProjectRow, project_id)
    task = None if inp.scope_task_id is None else db.get_one(TaskRow, inp.scope_task_id)
    if task is not None and task.state == "active":
        manager.block(db, task, AWAITING_MANAGER)
    manager.note(
        db,
        unavailable_note(
            project,
            task,
            inp.fork,
            cause,
            json.dumps(inp.to_json()),
        ),
    )


# What the owner does to say when a Project's work runs, not what it should be.
SCHEDULING_ACTS = (
    "ProjectRankRequested",
    "ProjectPauseRequested",
    "ProjectUnpauseRequested",
)
# A response that settles nothing: the owner read a Note, or put a decision off.
NOT_A_DIRECTION = ("acknowledge", "dismiss", "later")
QUESTION_KINDS = ("review", "decide", "question")


def _owner_act_id(db: Session, project_id: int) -> int:
    """Return the id of the owner's latest act on the Project, or 0.

    An act is a Fact the owner caused on the Project other than by scheduling
    it, or an answer to one of its Notes that says what to do (reading a Note is
    not one).
    """
    direct = db.scalars(
        select(func.max(FactRow.id)).where(
            FactRow.principal == "owner",
            FactRow.project_id == project_id,
            FactRow.type.not_in(SCHEDULING_ACTS),
        )
    ).one()
    note_ids = list(
        db.scalars(select(NoteRow.id).where(NoteRow.project_id == project_id))
    )
    answered = db.scalars(
        select(func.max(FactRow.id)).where(
            FactRow.type == "NoteAnswered",
            FactRow.payload["note_id"].as_integer().in_(note_ids),
            FactRow.payload["response"].as_string().not_in(NOT_A_DIRECTION),
        )
    ).one()
    return max(direct or 0, answered or 0)


# How many Project design, plan or review Steps may start since the owner last
# acted before the Manager asks before drafting another. A draft's own Step can
# raise the flag that asks for the next one.
UNASKED_DRAFTS = 3


def may_draft(db: Session, project_id: int) -> bool:
    """Whether the Manager may start a draft now without asking the owner."""
    started = db.scalars(
        select(func.count())
        .select_from(StepRow)
        .where(
            StepRow.project_id == project_id,
            StepRow.task_id.is_(None),
            StepRow.kind != MANAGE,
            StepRow.id > _owner_act_id(db, project_id),
        )
    ).one()
    return started < UNASKED_DRAFTS


def ask_if_idle(manager: Manager, db: Session, project_id: int) -> None:
    """Ask the Manager what follows a stalled Project, once per owner act.

    The pump runs after every Fact, the Manager's own included, so the only bound
    on asking is the owner: no Step is started if one of the Project began since
    the owner last acted, and none while a Note awaits the owner's answer. A
    Manager that recommends nothing is seen once, and not asked again unseen.
    """
    open_question = db.scalars(
        select(NoteRow.id).where(
            NoteRow.project_id == project_id,
            NoteRow.state == "open",
            NoteRow.raised_by == manager.name,
            NoteRow.kind.in_(QUESTION_KINDS),
        )
    ).first()
    if open_question is not None:
        return
    since = _owner_act_id(db, project_id)
    if any(step.id > since for step, _ in _manage_steps(db, project_id)):
        return
    latest = db.scalars(
        select(func.max(FactRow.id)).where(FactRow.project_id == project_id)
    ).one()
    ask(manager, db, project_id, None, "idle", latest)
