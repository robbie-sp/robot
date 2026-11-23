"""Steps that need an answer, fail or are interrupted, and the owner's replies."""

from typing import TYPE_CHECKING

from core.inbox import NoteAnswered, NoteRow
from core.work import (
    ProjectAbandonRequested,
    ProjectRow,
    StepFailed,
    StepInterrupted,
    StepRow,
    TaskAbandonRequested,
    TaskRow,
)
from core.work.sessions.app import BaseOutcome
from development.manager import schedule
from development.manager.notes import failure_note, info_note, steer_note
from development.steps import QA, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.client.facts import CoreRestartFailed
    from core.history import FactRow
    from development.manager.manager import Manager


CORE_RESTART_FAILED = "Core restart failed"


def core_restart_failed(
    manager: Manager, db: Session, _fact: FactRow, failed: CoreRestartFailed
) -> None:
    """Tell the owner that updating Core for a restart failed."""
    manager.note(
        db,
        info_note(
            CORE_RESTART_FAILED,
            "Updating Core for the restart failed; Core is still running:\n\n"
            + failed.error,
        ),
    )


def _task_of(db: Session, step: StepRow) -> TaskRow | None:
    return None if step.task_id is None else db.get_one(TaskRow, step.task_id)


def needs_input(
    manager: Manager, db: Session, step: StepRow, outcome: BaseOutcome
) -> None:
    """Ask the owner the Session's question; a Task waits, blocked on the owner."""
    if outcome.question is None:
        msg = f"needs_input Step {step.id} has no question"
        raise ValueError(msg)
    project = db.get_one(ProjectRow, step.project_id)
    task = _task_of(db, step)
    if task is not None:
        manager.block(db, task, "awaiting an answer")
    manager.note(db, steer_note(project, task, step.id, outcome.question))


def step_failed(
    manager: Manager, db: Session, _fact: FactRow, failed: StepFailed
) -> None:
    """Retry a first failure; after the second, ask the owner to decide."""
    step = db.get_one(StepRow, failed.step_id)
    if not schedule.step_is_live(db, step):
        return
    project = db.get_one(ProjectRow, step.project_id)
    task = _task_of(db, step)
    failures = (
        project.consecutive_failures if task is None else task.consecutive_failures
    )
    if failures == 1:
        manager.rerun_step(db, step, StepInput.from_json(step.input))
        return
    if task is not None:
        manager.block(db, task, "Step failed twice")
    manager.note(db, failure_note(project, task, step.id, failed.error))


def step_interrupted(
    manager: Manager, db: Session, _fact: FactRow, interrupted: StepInterrupted
) -> None:
    """Rerun an interrupted Step with the same input; it is not a failure."""
    step = db.get_one(StepRow, interrupted.step_id)
    if not schedule.step_is_live(db, step):
        return
    manager.rerun_step(db, step, StepInput.from_json(step.input))


def _rerun_from_note(
    manager: Manager, db: Session, note: NoteRow, update: dict[str, object]
) -> None:
    """Rerun the Step a steer or decide Note was about, with its input updated."""
    step = db.get_one(StepRow, int(note.provenance["step_id"]))
    if step.task_id is not None:
        manager.unblock_if_blocked(db, step.task_id)
    inp = StepInput.from_json(step.input)
    manager.rerun_step(db, step, inp.model_copy(update=update))


def _answer_text(answered: NoteAnswered) -> str:
    if answered.text is None:
        msg = f"response {answered.response} to Note {answered.note_id} has no text"
        raise ValueError(msg)
    return answered.text


def note_answered(
    manager: Manager, db: Session, _fact: FactRow, answered: NoteAnswered
) -> None:
    """Act on an answer to a Note that holds no Request.

    Acknowledging an Info Note and answering the restart Decide Note need no
    reaction from the Manager. Answers to Review Notes decide their held
    Request, and are handled from the Request's own decision Facts.
    """
    note = db.get_one(NoteRow, answered.note_id)
    if note.request_id is not None:
        return
    match answered.response:
        case "answer":
            step = db.get_one(StepRow, int(note.provenance["step_id"]))
            question = BaseOutcome.model_validate(step.result).question
            if question is None:
                msg = f"Step {step.id} asked no question"
                raise ValueError(msg)
            qa = QA(question=question, answer=_answer_text(answered))
            inp = StepInput.from_json(step.input)
            _rerun_from_note(manager, db, note, {"qa": [*inp.qa, qa]})
        case "retry":
            _rerun_from_note(manager, db, note, {})
        case "guidance":
            _rerun_from_note(manager, db, note, {"guidance": _answer_text(answered)})
        case "abandon_task":
            task = db.get_one(TaskRow, note.task_id)
            manager.submit(
                db,
                TaskAbandonRequested(
                    task_id=task.id, reason="Owner abandoned the Task after failures"
                ),
                project_id=task.project_id,
                task_id=task.id,
            )
        case "abandon_project":
            project = db.get_one(ProjectRow, note.project_id)
            manager.submit(
                db,
                ProjectAbandonRequested(
                    project_id=project.id, reason="Owner abandoned the Project"
                ),
                project_id=project.id,
            )
        case "acknowledge" | "later" | "restart_now":
            return
        case response:
            msg = f"unknown response {response!r} to Note {note.id}"
            raise ValueError(msg)
