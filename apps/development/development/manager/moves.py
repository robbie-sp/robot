"""The Manager's proposed move: applying it, once the owner agrees where asked.

The agent proposes and code acts. The move arrives in a done Manager Step's
`result`; the Note offers it to the owner; the owner's answer applies it, as
`manager:development`, after reading the state again.
"""

import json
from typing import TYPE_CHECKING

from core.history import FactRow, payload_of
from core.inbox import NoteAnswered, NoteRaised, NoteRow
from core.sources import ItemRow
from core.work import ProjectRow, StepDone, StepRow, TaskAbandoned, TaskRow
from core.work.sessions.app import BaseOutcome
from development.forks import COMMENT_KINDS, Fork, offered, unhandled_item_ids
from development.manager import ask, github, projects, schedule, stack
from development.manager.notes import (
    ABANDON_TASK,
    DISMISS_ALL,
    GO_TO_MERGE,
    info_note,
    noted_note,
    recommendation_note,
    steer_note,
)
from development.models import DevTaskRow, project_id_of
from development.outcomes import Finding, ManageOutcome, Move, ValidateOutcome
from development.situation import recorded
from development.steps import QA, StepInput

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.inbox import NoteResponse
    from development.manager.manager import Manager

DO_IT = "do_it"
SOMETHING_ELSE = "something_else"
# What a Task's fork leaves the owner to decide in code, whatever the move is.
FORK_RESPONSES: dict[Fork, list[NoteResponse]] = {
    "rounds": [GO_TO_MERGE, ABANDON_TASK],
    "comments": [DISMISS_ALL, ABANDON_TASK],
    "beneath": [ABANDON_TASK],
}
# A fork whose `none` is an Info Note: nothing waits on the owner's answer.
QUIET_FORKS: tuple[Fork, ...] = ("flag", "owner_note", "idle")
# Moves that only draft something its own gate then puts to the owner.
DRAFTS = ("plan", "design", "review")


def _live(db: Session, project_id: int, task_id: int | None) -> str | None:
    """Return why a move can no longer apply, or None while it can."""
    project = db.get_one(ProjectRow, project_id)
    if project.state != "active":
        return f"The Project is {project.state}."
    if task_id is not None:
        task = db.get_one(TaskRow, task_id)
        if task.state in schedule.CLOSED_TASK_STATES:
            return f"The Task is {task.state}."
    return None


def raise_note(manager: Manager, db: Session, step: StepRow) -> None:
    """Act on a done Manager Step, asking the owner only where there is a choice.

    A draft about the Project starts at once, as its gate asks the owner about
    the result; `ask.may_draft` bounds how many. So does one retry of execute
    when the rounds are spent. Any other move that changes something is a Decide
    Note, and so is `none` where the owner has something to answer.
    The Step's `result` holds the move and stays as the record of the
    recommendation. A Task or Project that ended meanwhile raises nothing.
    """
    outcome = ManageOutcome.model_validate(step.result)
    inp = StepInput.from_json(step.input)
    if outcome.move is None or inp.trigger_fact_id is None or inp.fork is None:
        msg = f"done manage Step {step.id} has no move or no question"
        raise ValueError(msg)
    project_id = project_id_of(step)
    move, fork = outcome.move, inp.fork
    # Told even when the Task or Project has since ended: harm does not end with it.
    _tell_recorded(manager, db, project_id, fork, outcome)
    if _live(db, project_id, inp.scope_task_id) is not None:
        return
    project = db.get_one(ProjectRow, project_id)
    task = None if inp.scope_task_id is None else db.get_one(TaskRow, inp.scope_task_id)
    subject = project.title if task is None else task.title
    drafts = move.action in DRAFTS and task is None and fork in QUIET_FORKS
    if (
        drafts
        and move.action == "review"
        and not schedule.no_open_tasks(db, project.id)
    ):
        # A Project review reads a finished Project, and starts by itself then.
        manager.note(
            db,
            info_note(
                f"Review waits for the open Tasks: {project.title}",
                f"The Project review runs once every Task is done. {move.reason}",
                project_id=project.id,
            ),
        )
        return
    if drafts and ask.may_draft(db, project.id):
        _project_step(manager, db, project.id, inp, move)
        return
    # The first retry past the rounds allowed is the Manager's own call.
    if (
        fork == "rounds"
        and move.action == "execute"
        and task is not None
        and db.get_one(DevTaskRow, task.id).validate_failures
        == manager.config.validate_max_rounds + 1
    ):
        _retry(manager, db, task, move)
        return
    if move.action == "none" and fork in QUIET_FORKS:
        # A flag's `none` is silent, unless the owner replied and is owed the answer.
        if fork != "flag" or inp.owner_text:
            manager.note(
                db,
                info_note(
                    f"Manager: nothing to do: {subject}",
                    move.reason,
                    project_id=project.id,
                    task_id=None if task is None else task.id,
                ),
            )
        return
    if move.action == "none" and fork == "stop":
        _question_note(manager, db, project, task, inp, move)
        return
    extra: dict[str, str | int] = {}
    if fork == "beneath":
        extra["beneath_id"] = _abandoned_beneath(db, inp).task_id
    manager.note(
        db,
        recommendation_note(
            project, task, step.id, fork, move, FORK_RESPONSES.get(fork, []), extra
        ),
    )


def _tell_recorded(
    manager: Manager, db: Session, project_id: int, fork: Fork, outcome: ManageOutcome
) -> None:
    """Tell the owner what the Manager Step recorded, if anything.

    Only a flag's judgement feeds the roadmap (`situation.roadmap`), so what any
    other fork recorded is told and not promised to it.
    """
    items = recorded(outcome)
    written = items if fork == "flag" else []
    said = [outcome.tell] if outcome.tell else []
    said += [] if fork == "flag" else items
    if not (written or said) or outcome.move is None:
        return
    project = db.get_one(ProjectRow, project_id)
    tell = "\n\n".join(said) or None
    manager.note(db, noted_note(project, written, tell, outcome.move.reason))


def _question_note(  # noqa: PLR0913, PLR0917
    manager: Manager,
    db: Session,
    project: ProjectRow,
    task: TaskRow | None,
    inp: StepInput,
    move: Move,
) -> None:
    """Ask the owner the stopped Step's own question, with the Manager's reason."""
    asker = _asker(db, inp)
    outcome = BaseOutcome.model_validate(asker.result)
    if outcome.question is None:
        msg = f"Step {asker.id} asked no question"
        raise ValueError(msg)
    summary = (
        f"{outcome.summary}\n\n**The Manager could not answer it from the "
        f"documents:** {move.reason}"
    )
    manager.note(db, steer_note(project, task, asker, summary, outcome.question))


def _asker(db: Session, inp: StepInput) -> StepRow:
    """Return the Step whose stop the Manager Step was asked about."""
    payload = payload_of(db.get_one(FactRow, _trigger(inp)))
    if not isinstance(payload, StepDone):
        msg = "the question was not a Step's stop"
        raise TypeError(msg)
    return db.get_one(StepRow, payload.step_id)


def _trigger(inp: StepInput) -> int:
    if inp.trigger_fact_id is None:
        msg = "the Manager Step has no question"
        raise ValueError(msg)
    return inp.trigger_fact_id


def _abandoned_beneath(db: Session, inp: StepInput) -> TaskAbandoned:
    payload = payload_of(db.get_one(FactRow, _trigger(inp)))
    if not isinstance(payload, TaskAbandoned):
        msg = "the question was not an abandoned Task"
        raise TypeError(msg)
    return payload


def answered(
    manager: Manager, db: Session, note: NoteRow, answer: NoteAnswered
) -> bool:
    """Act on the owner's answer to a Manager Note; return whether it was one.

    "Abandon" is left to the caller. "Do it" applies the move; an alternative or
    "Something else" goes back to the Manager as the owner's words; "Run it
    again" starts a new Step that reads the situation now.
    """
    if "manage_input" in note.provenance:
        if answer.response != "run_again":
            return False
        inp = StepInput.from_json(json.loads(note.provenance["manage_input"]))
        if not _stale(manager, db, note, inp):
            ask.start(manager, db, int(note.provenance["project_id"]), inp)
        return True
    if "manage_step_id" not in note.provenance or answer.response == "abandon_task":
        return False
    step = db.get_one(StepRow, int(note.provenance["manage_step_id"]))
    inp = StepInput.from_json(step.input)
    if _stale(manager, db, note, inp):
        return True
    why = _overtaken(db, inp, answer.response, _move(step))
    if why is None:
        _respond(manager, db, note, answer, step, inp)
    else:
        _not_applied(manager, db, note, inp, why)
    return True


def _respond(  # noqa: PLR0913, PLR0917
    manager: Manager,
    db: Session,
    note: NoteRow,
    answer: NoteAnswered,
    step: StepRow,
    inp: StepInput,
) -> None:
    """Carry out the response the owner chose to a Manager Note."""
    match answer.response:
        case "do_it":
            _do_it(manager, db, note, step, inp)
        case "go_to_merge":
            _go_to_merge(manager, db, _task(db, inp))
        case "dismiss_all":
            task = _task(db, inp)
            ids = unhandled_item_ids(db, task.id, COMMENT_KINDS)
            _dismiss(manager, db, task, ids, "The owner dismissed every comment.")
        case "something_else":
            _ask_again(manager, db, step, inp, answer.text or "")
        case response if response.startswith("alternative_"):
            label = next(r["label"] for r in note.responses if r["id"] == response)
            _ask_again(manager, db, step, inp, label)
        case response:
            msg = f"unknown response {response!r} to Note {note.id}"
            raise ValueError(msg)


def _stale(manager: Manager, db: Session, note: NoteRow, inp: StepInput) -> bool:
    """Say so and return True if the answer came after the work moved on."""
    why = _live(db, int(note.provenance["project_id"]), inp.scope_task_id)
    if why is None:
        return False
    _not_applied(manager, db, note, inp, why)
    return True


def _overtaken(db: Session, inp: StepInput, response: str, move: Move) -> str | None:
    """Return why the answer came after its Task went on to other work, or None.

    A Task can wait on two questions at once, and answering one may start work
    the other's answer would cut across. Comments are not acted on while the Task
    is planned again. At a stop or spent rounds, nothing starts once the Task has
    had a planning Step since the question, nor is the merge asked for once it has
    had any Step, nor a re-plan started beside a Step waiting to run.
    """
    if inp.scope_task_id is None:
        return None
    task = _task(db, inp)
    if inp.fork == "comments":
        latest = github.newest_step(db, task)
        if latest is not None and latest.kind in {"design", "plan", "spike"}:
            return "The Task is being planned again."
    elif inp.fork in {"stop", "rounds"} and response in {DO_IT, GO_TO_MERGE.id}:
        kinds = () if response == GO_TO_MERGE.id else ("design", "plan")
        since = github.newest_step(db, task, *kinds)
        if since is not None and since.id > _trigger(inp):
            return "The Task has gone on since this was asked."
        if response == DO_IT and move.action == "replan" and github.running(db, task):
            return "Another Step of the Task is waiting to run."
    return None


def _not_applied(
    manager: Manager, db: Session, note: NoteRow, inp: StepInput, why: str
) -> None:
    """Tell the owner their answer to a Manager Note was not acted on, and why."""
    manager.note(
        db,
        info_note(
            f"Not applied: {note.title}",
            f"{why} Your answer to the Manager's Note was not acted on.",
            project_id=int(note.provenance["project_id"]),
            task_id=inp.scope_task_id,
        ),
    )


def _task(db: Session, inp: StepInput) -> TaskRow:
    if inp.scope_task_id is None:
        msg = "the Manager Step is about no Task"
        raise ValueError(msg)
    return db.get_one(TaskRow, inp.scope_task_id)


def _ask_again(
    manager: Manager, db: Session, step: StepRow, inp: StepInput, text: str
) -> None:
    """Send the owner's words back to the Manager; the Task stays blocked."""
    ask.start(
        manager, db, project_id_of(step), inp.model_copy(update={"owner_text": text})
    )


def _unblock(manager: Manager, db: Session, inp: StepInput) -> None:
    if inp.scope_task_id is not None:
        manager.unblock_if_blocked(db, inp.scope_task_id)


def _failed_findings(step: StepRow | None) -> list[Finding]:
    """Return the findings of `step` if it is a failed validate."""
    if step is None or step.kind != "validate" or step.state != "done":
        return []
    outcome = ValidateOutcome.model_validate(step.result)
    return outcome.findings if outcome.verdict == "fail" else []


def _move(step: StepRow) -> Move:
    """Return the move the done Manager Step `step` recommends."""
    move = ManageOutcome.model_validate(step.result).move
    if move is None:
        msg = f"Step {step.id} has no move"
        raise ValueError(msg)
    return move


def _owner_words(db: Session, inp: StepInput) -> str | None:
    """Return what the owner wrote, when the question was the owner's Note."""
    if inp.owner_text:
        return inp.owner_text
    match payload_of(db.get_one(FactRow, _trigger(inp))):
        case NoteRaised() as raised if raised.raised_by == "owner":
            return raised.body_md
        case NoteAnswered(text=str() as text):
            return text
        case _:
            return None


def _retry(manager: Manager, db: Session, task: TaskRow, move: Move) -> None:
    """Run execute again as the Manager guides, with nothing no one has judged."""
    manager.unblock_if_blocked(db, task.id)
    github.start_execute(
        manager,
        db,
        task,
        item_ids=github.trusted_item_ids(db, task),
        guidance=move.guidance,
        findings=_failed_findings(github.newest_step(db, task)),
    )


def _do_it(
    manager: Manager, db: Session, note: NoteRow, step: StepRow, inp: StepInput
) -> None:
    """Apply the move the owner approved, if its fork offers it.

    An open Note may recommend a move its fork does not offer: it is not applied,
    and the Manager is asked the same question.
    """
    if inp.fork is None:
        msg = "the Manager Step has no question"
        raise ValueError(msg)
    if _move(step).action in offered(inp.scope_task_id, inp.fork):
        _apply(manager, db, step, inp)
        return
    _not_applied(manager, db, note, inp, "Its move is no longer offered.")
    ask.start(manager, db, project_id_of(step), inp)


def _apply(manager: Manager, db: Session, step: StepRow, inp: StepInput) -> None:
    """Apply the move of the done Manager Step `step`."""
    move = _move(step)
    project_id = project_id_of(step)
    # The restack at the beneath fork releases the Task itself, and a dismissal
    # only where the Task goes on.
    if inp.fork != "beneath" and move.action != "dismiss_items":
        _unblock(manager, db, inp)
    match move.action:
        case "execute":
            task = _task(db, inp)
            github.start_execute(
                manager,
                db,
                task,
                item_ids=move.item_ids or None,
                guidance=move.guidance,
                findings=_failed_findings(github.newest_step(db, task)),
            )
        case "answer":
            _answer(manager, db, inp, move)
        case "dismiss_items":
            _dismiss(manager, db, _task(db, inp), move.item_ids, move.reason)
        case "rebase":
            stack.restack(manager, db, _task(db, inp))
        case "replan" if inp.fork != "beneath":
            _plan_again(manager, db, _task(db, inp), move)
        case "replan":
            beneath = db.get_one(TaskRow, _abandoned_beneath(db, inp).task_id)
            stack.replan(manager, db, _task(db, inp), beneath)
        case "plan" | "design" | "review":
            _project_step(manager, db, project_id, inp, move)
        case "none":
            return


def _plan_again(manager: Manager, db: Session, task: TaskRow, move: Move) -> None:
    """Plan a stuck Task again: rerun its latest planning Step, as guided.

    The Step keeps the input it last ran with, and is also given the Manager's
    guidance and the findings of a failed validate. The Task keeps its branch and
    pull request. A Task beneath that merged meanwhile is restacked off first; a
    conflict or failure there is handled instead, and nothing is planned.
    """
    if stack.beneath_closed(db, task) and stack.restack(manager, db, task) in {
        "conflict",
        "failed",
    }:
        return
    planning = github.newest_step(db, task, "design", "plan")
    if planning is None:
        msg = f"task {task.id} has no planning Step"
        raise ValueError(msg)
    update = {
        "guidance": move.guidance or move.reason,
        "findings": _failed_findings(github.newest_step(db, task, "validate")),
    }
    inp = StepInput.from_json(planning.input).model_copy(update=update)
    manager.rerun_step(db, planning, inp)


def _project_step(
    manager: Manager, db: Session, project_id: int, inp: StepInput, move: Move
) -> None:
    """Start the Project Step a plan, design or review move recommends."""
    if move.action == "review":
        manager.start_step(db, "review", project_id, None, StepInput(owner_asked=True))
        return
    words = _owner_words(db, inp)
    # An idle Project is told what came of it, even when nothing did.
    step_input = StepInput(
        owner_text=words,
        guidance=move.guidance or (None if words else move.reason),
        owner_asked=words is not None or inp.fork != "flag",
    )
    if move.action == "design":
        projects.start_project_design(manager, db, project_id, step_input)
    else:
        manager.start_step(db, "plan", project_id, None, step_input)


def _answer(manager: Manager, db: Session, inp: StepInput, move: Move) -> None:
    """Rerun the Step that stopped, with the Manager's answer and its source."""
    asker = _asker(db, inp)
    question = BaseOutcome.model_validate(asker.result).question
    if question is None:
        msg = f"Step {asker.id} asked no question"
        raise ValueError(msg)
    earlier = StepInput.from_json(asker.input)
    qa = QA(question=question, answer=f"{move.answer} (source: {move.source})")
    manager.rerun_step(db, asker, earlier.model_copy(update={"qa": [*earlier.qa, qa]}))


def _go_to_merge(manager: Manager, db: Session, task: TaskRow) -> None:
    """Ask for the merge as the Task stands, with the failing report to the owner."""
    manager.unblock_if_blocked(db, task.id)
    github.request_merge(manager, db, task, github.latest_step(db, task, "validate"))


def _dismiss(
    manager: Manager, db: Session, task: TaskRow, item_ids: list[int], reason: str
) -> None:
    """Mark the Task's items handled without a change; tell the owner which."""
    held = set(unhandled_item_ids(db, task.id, COMMENT_KINDS))
    ids = [i for i in item_ids if i in held]
    if ids:
        github.mark_handled(manager, db, task, ids)
        listed = "\n".join(
            f"- [{i}] {db.get_one(ItemRow, i).body.splitlines()[0]}" for i in ids
        )
        manager.note(
            db,
            info_note(
                f"Comments dismissed: {task.title}",
                f"{reason}\n\n{listed}",
                project_id=task.project_id,
                task_id=task.id,
            ),
        )
    github.go_on_after_dismissal(manager, db, task)
