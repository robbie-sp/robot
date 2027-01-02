"""Steps that need an answer, fail or are interrupted, and the owner's replies."""

from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactRow
from core.inbox import NoteAnswered, NoteRow
from core.work import (
    ProjectRow,
    StepFailed,
    StepInterrupted,
    StepRow,
    TaskRow,
)
from core.work.sessions.app import BaseOutcome
from development.manager import ask, moves, projects, schedule, stack, tasks
from development.manager.notes import (
    ACCEPTED,
    failure_note,
    noted_note,
    steer_flag_note,
)
from development.models import project_id_of
from development.outcomes import StepFlags, StepSpikes
from development.situations import done_fact_id
from development.steps import QA, StepInput

if TYPE_CHECKING:
    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from development.manager.manager import Manager


def _task_of(db: Session, step: StepRow) -> TaskRow | None:
    return None if step.task_id is None else db.get_one(TaskRow, step.task_id)


def needs_input(
    manager: Manager, db: Session, step: StepRow, outcome: BaseOutcome
) -> None:
    """Ask the Manager the Session's question; a Task waits, blocked on the owner.

    The Manager answers it from the documents, with its source, or hands the
    asker's own question to the owner.
    """
    if outcome.question is None:
        msg = f"needs_input Step {step.id} has no question"
        raise ValueError(msg)
    asked = StepSpikes.model_validate(step.result).spikes
    answered = {r.question for r in StepInput.from_json(step.input).spike_results}
    # A rerun asker is a new Step, so only its input bounds the spikes: a
    # question already answered there goes to the owner instead.
    if asked and not answered.intersection(asked):
        tasks.start_spike(manager, db, step, 0)
        return
    task = _task_of(db, step)
    if task is not None:
        manager.block(db, task, "awaiting an answer")
    manager.ask(
        db,
        project_id_of(step),
        None if task is None else task.id,
        "stop",
        done_fact_id(db, step),
    )


def raise_flags(
    manager: Manager, db: Session, step: StepRow, result: dict[str, JsonValue]
) -> None:
    """Give a Step's flags to the Manager; the Task carries on.

    Only a `steer` flag reaches the owner, as a Steer Note: it asks what only the
    owner can answer. The owner's guidance reaches the Task's later Steps as owner
    direction (`tasks.owner_steer`), or, with no Task, the Project's next design or
    plan Step (`projects.undelivered_steer`).

    A Manager Step's own flags ask nothing: there is no Manager of a Manager. They
    join the roadmap items (`situation_text.roadmap`).
    """
    flags = StepFlags.model_validate(result).flags
    for flag in flags:
        if flag.steer:
            manager.note(db, steer_flag_note(step, flag))
    findings = [flag for flag in flags if not flag.steer]
    if step.kind == ask.MANAGE or not findings:
        return
    project = db.get_one(ProjectRow, step.project_id)
    if project.state == "active":
        manager.ask(db, project.id, None, "flag", done_fact_id(db, step))
        return
    # No Manager Step judges a finished Project's flags, so the owner is told them.
    told = "\n\n".join(f"{f.what} {f.why} {f.suggestion}" for f in findings)
    reason = f"The Project is {project.state}, so no one judged this."
    manager.note(db, noted_note(project, [], told, reason))


def step_failed(
    manager: Manager, db: Session, _fact: FactRow, failed: StepFailed
) -> None:
    """Retry a Step that failed first; after a retry fails, ask the owner to decide."""
    step = db.get_one(StepRow, failed.step_id)
    if not schedule.step_is_live(db, step):
        return
    project = db.get_one(ProjectRow, step.project_id)
    task = _task_of(db, step)
    inp = StepInput.from_json(step.input)
    if inp.previous_failure is None:
        manager.rerun_step(db, step, inp, retrying=failed.error)
        return
    if step.kind == ask.MANAGE and task is None:
        ask.cannot_judge(
            manager,
            db,
            project_id_of(step),
            StepInput.from_json(step.input),
            f"The Manager Step failed twice. Last error: {failed.error}",
        )
        return
    if task is not None:
        manager.block(db, task, "Step failed twice")
    manager.note(db, failure_note(project, task, step, failed.error))


def step_interrupted(
    manager: Manager, db: Session, _fact: FactRow, interrupted: StepInterrupted
) -> None:
    """Rerun an interrupted Step with the same input; it is not a failure."""
    step = db.get_one(StepRow, interrupted.step_id)
    if not schedule.step_is_live(db, step):
        return
    inp = StepInput.from_json(step.input)
    manager.rerun_step(db, step, inp, retrying=inp.previous_failure)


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


def _flag_answer_text(answered: NoteAnswered) -> str:
    """Return what the owner said to a flag: that they accept it, or their reply."""
    return ACCEPTED if answered.response == "accept" else _answer_text(answered)


def _answer_question(
    manager: Manager, db: Session, note: NoteRow, answered: NoteAnswered
) -> None:
    """Rerun the Step that asked the question, with the owner's answer added."""
    step = db.get_one(StepRow, int(note.provenance["step_id"]))
    question = BaseOutcome.model_validate(step.result).question
    if question is None:
        msg = f"Step {step.id} asked no question"
        raise ValueError(msg)
    qa = QA(question=question, answer=_answer_text(answered))
    inp = StepInput.from_json(step.input)
    _rerun_from_note(manager, db, note, {"qa": [*inp.qa, qa]})


def note_answered(
    manager: Manager, db: Session, fact: FactRow, answered: NoteAnswered
) -> None:
    """React to an answer to a Manager's Note, then pump the Note's Project.

    The owner's answer Fact names no Project, so the Manager's own pump does not
    run after it; answering the last open flag must start the Project review
    Step, which only the pump can do. As there, the pump waits while later Facts
    of the Project (such as a decided Request's) have reactions still to come.
    """
    note = db.get_one(NoteRow, answered.note_id)
    _react_to_answer(manager, db, note, answered)
    if note.project_id is None:
        return
    later = db.scalars(
        select(FactRow.id)
        .where(FactRow.project_id == note.project_id, FactRow.id > fact.id)
        .limit(1)
    ).first()
    if later is None:
        manager.pump(db, note.project_id)


def _end_project(
    manager: Manager, db: Session, note: NoteRow, answered: NoteAnswered
) -> None:
    """Abandon the Project, or complete it as it is, as the owner answered."""
    project = db.get_one(ProjectRow, note.project_id)
    if answered.response == "accept_project":
        projects.complete_project(manager, db, project.id)
    else:
        manager.abandon_project(db, project.id, "Owner abandoned the Project")


def _react_to_answer(
    manager: Manager, db: Session, note: NoteRow, answered: NoteAnswered
) -> None:
    """Act on an answer to a Note that holds no Request.

    A Note of the Manager's own is answered in `moves`. Acknowledging an Info
    Note and answering the restart Decide Note need no reaction from the
    Manager. Answers to Review Notes decide their held Request, and are
    handled from the Request's own decision Facts. An answer
    to a Steer Note raised from a flag is read when a later Step starts
    (`raise_flags`), so it needs no reaction either. Accepting or replying to any
    other flag asks the Manager with the owner's words; dismissing it needs no
    reaction.
    """
    if (
        note.request_id is not None
        or moves.answered(manager, db, note, answered)
        or stack.answered(manager, db, note, answered)
    ):
        return
    if note.provenance.get("steer") == "flag":
        # Its Step finished and the work carried on, so there is nothing to
        # rerun: a later Step is given the answer when it starts.
        return
    match answered.response:
        case "answer":
            _answer_question(manager, db, note, answered)
        case "retry":
            _rerun_from_note(manager, db, note, {})
        case "guidance":
            _rerun_from_note(manager, db, note, {"guidance": _answer_text(answered)})
        case "accept" | "respond":
            projects.flag_response(manager, db, note, _flag_answer_text(answered))
        case "abandon_task":
            task = db.get_one(TaskRow, note.task_id)
            manager.abandon_task(db, task.id, "Owner abandoned the Task after failures")
        case "abandon_project" | "accept_project":
            _end_project(manager, db, note, answered)
        case "acknowledge" | "dismiss" | "later" | "restart_now" | "restart_when_idle":
            return
        case response:
            msg = f"unknown response {response!r} to Note {note.id}"
            raise ValueError(msg)
