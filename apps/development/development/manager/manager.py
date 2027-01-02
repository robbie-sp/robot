import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal

from sqlalchemy import select

from core.history import FactContext, FactPayload, FactRow, payload_of
from core.inbox import (
    NoteAnswered,
    NoteClearRequested,
    NoteForwarded,
    NoteRaised,
    NoteRow,
)
from core.route import (
    RequestAllowed,
    RequestApproved,
    RequestDeclined,
    RequestHeld,
    RequestRow,
    RequestWithdrawRequested,
)
from core.sources import ItemArrived
from core.tools.github import (
    GitHubError,
    PrCloseFailed,
    PrMergeAwaitingChecks,
    PrMerged,
    PrMergeFailed,
)
from core.work import (
    ProjectAbandoned,
    ProjectAbandonRequested,
    ProjectCompleted,
    ProjectRow,
    StepAccepted,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepRow,
    StepStartRequested,
    TaskAbandoned,
    TaskAbandonRequested,
    TaskBlockRequested,
    TaskCompleted,
    TaskRow,
    TaskUnblockRequested,
    first_step,
)
from core.work.sessions.app import BaseOutcome
from development import base_checks
from development.manager import (
    ask,
    failures,
    gates,
    github,
    moves,
    projects,
    red_main,
    schedule,
    stack,
    tasks,
)
from development.models import project_id_of
from development.steps import StepInput

if TYPE_CHECKING:
    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from core.inbox import NoteRaiseRequested
    from core.registry import Manifest
    from core.route import Request
    from core.services import Services
    from core.work import Judgement
    from development.config import DevelopmentConfig
    from development.situations import Situation

logger = logging.getLogger(__name__)

OWNER = "owner"


class Manager:
    """The Development app's Manager: decides and delegates, never does the work.

    A subscriber: it reacts to each Fact of its app by submitting Requests under
    principal `manager:development`, then starts the Project's next Task if the
    scheduling rule allows (`pump`).
    """

    name = "manager:development"

    def __init__(
        self, services: Services, manifest: Manifest, config: DevelopmentConfig
    ) -> None:
        self.services = services
        self.manifest = manifest
        self.config = config
        self.artifacts = services.config.runtime_dir / "artifacts"

    def handle(self, db: Session, fact: FactRow) -> None:
        """React to `fact` if it belongs to this app, then pump its Project.

        The pump runs for any Fact of one of this app's Projects, reacted to or
        not, but waits for the last Fact of the Project's log: Facts after this
        one (such as the results of Requests just submitted) may need their own
        reactions before the next Task starts.
        """
        payload = payload_of(fact)
        if self._is_mine(db, fact, payload):
            reaction = REACTIONS.get(type(payload))
            if reaction is not None:
                reaction(self, db, fact, payload)
        if (
            fact.project_id is not None
            and self._owns_project(db, fact.project_id)
            and not _later_project_facts(db, fact)
        ):
            self.pump(db, fact.project_id)

    def _owns_project(self, db: Session, project_id: int) -> bool:
        return db.get_one(ProjectRow, project_id).app == self.manifest.name

    def _is_mine(self, db: Session, fact: FactRow, payload: FactPayload) -> bool:
        match payload:
            case NoteRaised():
                return (
                    payload.raised_by == OWNER
                    and payload.app == self.manifest.name
                    and payload.target_project_id is not None
                )
            case NoteForwarded():
                return payload.to_app == self.manifest.name
            case NoteAnswered():
                note = db.get_one(NoteRow, payload.note_id)
                return note.app == self.manifest.name and note.raised_by == self.name
            case ItemArrived() if payload.kind in base_checks.BASE_KINDS:
                # A base branch's item names no Project.
                return fact.app == self.manifest.name
            case _:
                return fact.project_id is not None and self._owns_project(
                    db, fact.project_id
                )

    def submit(
        self,
        db: Session,
        request: Request,
        *,
        project_id: int | None = None,
        task_id: int | None = None,
        step_id: int | None = None,
    ) -> Literal["allowed", "held"]:
        """Submit `request` as this Manager, naming what it is about."""
        return self.services.router.submit(
            db,
            request,
            FactContext(
                principal=self.name,
                app=self.manifest.name,
                project_id=project_id,
                task_id=task_id,
                step_id=step_id,
            ),
        )

    def start_step(
        self,
        db: Session,
        kind: str,
        project_id: int,
        task_id: int | None,
        inp: StepInput,
    ) -> None:
        """Start a Step, unless its Project is not active or its Task is closed.

        A done Project takes a plan Step, to answer a Note raised on it. A
        Project design or plan Step also gets the owner's undelivered steer.
        """
        state = db.get_one(ProjectRow, project_id).state
        if state != "active" and not (state == "done" and kind == "plan"):
            return
        if (
            task_id is not None
            and db.get_one(TaskRow, task_id).state in schedule.CLOSED_TASK_STATES
        ):
            return
        if task_id is None and kind in projects.STEERED_KINDS:
            steer = [*inp.owner_steer, *projects.undelivered_steer(db, project_id)]
            inp = inp.model_copy(update={"owner_steer": steer})
        self.submit(
            db,
            StepStartRequested(
                kind=kind, project_id=project_id, task_id=task_id, input=inp.to_json()
            ),
            project_id=project_id,
            task_id=task_id,
        )

    def rerun_step(
        self,
        db: Session,
        step: StepRow,
        inp: StepInput,
        *,
        retrying: str | None = None,
    ) -> None:
        """Start another Step of `step`'s kind, for the same Task or Project.

        `retrying` is the error of the failed Step this one retries, if it does.
        """
        inp = inp.model_copy(update={"previous_failure": retrying})
        self.start_step(db, step.kind, project_id_of(step), step.task_id, inp)

    def judge(
        self, db: Session, step: StepRow, result: dict[str, JsonValue]
    ) -> Judgement:
        """Say what a done Task Step's outcome leads to (Core runs the Steps)."""
        return tasks.judge(self, db, step, result)

    def ask(  # noqa: PLR0913, PLR0917
        self,
        db: Session,
        project_id: int,
        scope_task_id: int | None,
        situation: Situation,
        trigger_fact_id: int,
        owner_text: str | None = None,
    ) -> None:
        """Ask a Manager Step to judge a situation, once per scope and Fact.

        A comment's Fact is asked about again once its question is answered.
        """
        ask.ask(
            self, db, project_id, scope_task_id, situation, trigger_fact_id, owner_text
        )

    def input_for(
        self,
        db: Session,  # noqa: ARG002
        task: TaskRow,  # noqa: ARG002
        kind: str,  # noqa: ARG002
    ) -> dict[str, JsonValue]:
        """Return the input of the Step started after an accepted gate."""
        return StepInput().to_json()

    def note(self, db: Session, req: NoteRaiseRequested) -> None:
        """Raise a Note."""
        self.submit(db, req, project_id=req.project_id, task_id=req.task_id)

    def abandon_task(self, db: Session, task_id: int, reason: str) -> bool:
        """Abandon a Task that is still open; return whether it was abandoned.

        The Task may have closed since the Fact this reacts to (the owner can
        abandon it from the client meanwhile); then there is nothing to do.
        """
        task = db.get_one(TaskRow, task_id)
        if task.state in schedule.CLOSED_TASK_STATES:
            return False
        self.submit(
            db,
            TaskAbandonRequested(task_id=task.id, reason=reason),
            project_id=task.project_id,
            task_id=task.id,
        )
        return True

    def abandon_project(self, db: Session, project_id: int, reason: str) -> None:
        """Abandon a Project that is still active."""
        project = db.get_one(ProjectRow, project_id)
        if project.state != "active":
            return
        self.submit(
            db,
            ProjectAbandonRequested(project_id=project.id, reason=reason),
            project_id=project.id,
        )

    def block(
        self,
        db: Session,
        task: TaskRow,
        reason: str,
        *,
        on: Literal["owner", "world"] = "owner",
    ) -> None:
        """Block a Task on the owner, or on the world when it waits for GitHub."""
        self.submit(
            db,
            TaskBlockRequested(task_id=task.id, blocked_on=on, reason=reason),
            project_id=task.project_id,
            task_id=task.id,
        )

    def unblock_if_blocked(self, db: Session, task_id: int) -> None:
        """Unblock the Task if it is blocked."""
        task = db.get_one(TaskRow, task_id)
        if task.state == "blocked":
            self.submit(
                db,
                TaskUnblockRequested(task_id=task.id),
                project_id=task.project_id,
                task_id=task.id,
            )

    def withdraw_held(
        self,
        db: Session,
        reason: str,
        *,
        project_id: int | None = None,
        task_id: int | None = None,
        request_type: str | None = None,
    ) -> list[RequestRow]:
        """Withdraw this app's held Requests of a Project or Task; return them."""
        query = (
            select(RequestRow, FactRow)
            .join(FactRow, FactRow.id == RequestRow.id)
            .where(RequestRow.state == "held", RequestRow.app == self.manifest.name)
            .order_by(RequestRow.id)
        )
        if project_id is not None:
            query = query.where(FactRow.project_id == project_id)
        if task_id is not None:
            query = query.where(FactRow.task_id == task_id)
        if request_type is not None:
            query = query.where(RequestRow.type == request_type)
        held = [(request, row) for request, row in db.execute(query)]
        for request, row in held:
            self.submit(
                db,
                RequestWithdrawRequested(request_id=request.id, reason=reason),
                project_id=row.project_id,
                task_id=row.task_id,
            )
        return [request for request, _ in held]

    def clear_note(
        self, db: Session, note_id: int, reason: str, link: str | None = None
    ) -> None:
        """Clear a Note."""
        note = db.get_one(NoteRow, note_id)
        self.submit(
            db,
            NoteClearRequested(note_id=note.id, reason=reason, link=link),
            project_id=note.project_id,
            task_id=note.task_id,
        )

    def clear_open_notes(  # noqa: PLR0913
        self,
        db: Session,
        reason: str,
        *,
        project_id: int,
        task_id: int | None = None,
        raised_before: int | None = None,
        kinds: tuple[str, ...] | None = None,
    ) -> None:
        """Clear this Manager's open Notes on a Project, or on one of its Tasks.

        With `raised_before` (a Fact id), Notes raised after that Fact stay open.
        With `kinds`, only Notes of those kinds are cleared.
        """
        query = select(NoteRow.id).where(
            NoteRow.state == "open",
            NoteRow.raised_by == self.name,
            NoteRow.project_id == project_id,
        )
        if task_id is not None:
            query = query.where(NoteRow.task_id == task_id)
        if raised_before is not None:
            query = query.where(NoteRow.id < raised_before)
        if kinds is not None:
            query = query.where(NoteRow.kind.in_(kinds))
        for note_id in db.scalars(query.order_by(NoteRow.id)).all():
            self.clear_note(db, note_id, reason)

    def _stack_on(self, db: Session, task: TaskRow, beneath: TaskRow) -> bool:
        """Record that `task` is built on `beneath`; False if GitHub would not say."""
        try:
            stack.start_stacked(self, db, task, beneath)
        except GitHubError:
            logger.exception("stacking task %d on task %d failed", task.id, beneath.id)
            return False
        return True

    def pump(self, db: Session, project_id: int) -> None:
        """Start the Project's next Task if it is active, not paused and not busy.

        With no Task left to start, review the Project if it is ready; a
        Project left with nothing to do is asked about once per owner act.
        """
        project = db.get_one(ProjectRow, project_id)
        if project.state != "active" or project.paused:
            return
        busy = schedule.project_busy(db, project_id)
        beneath = (
            schedule.stack_base(db, project_id, self.config.stack_depth)
            if busy
            else None
        )
        if busy and beneath is None:
            return
        task = schedule.next_task(db, project_id)
        if task is None:
            if not busy and projects.review_if_ready(self, db, project_id):
                ask.ask_if_idle(self, db, project_id)
            return
        if beneath is not None and not self._stack_on(db, task, beneath):
            return
        kind = first_step(self.manifest, task)
        self.start_step(db, kind, project_id, task.id, StepInput())


def _later_project_facts(db: Session, fact: FactRow) -> bool:
    """Whether the log holds a Fact of `fact`'s Project after `fact`."""
    later = db.scalars(
        select(FactRow.id)
        .where(FactRow.project_id == fact.project_id, FactRow.id > fact.id)
        .limit(1)
    ).first()
    return later is not None


def _is_project_review(step: StepRow) -> bool:
    return step.task_id is None and step.kind == "review"


def _step_done(manager: Manager, db: Session, _fact: FactRow, done: StepDone) -> None:
    step = db.get_one(StepRow, done.step_id)
    if not schedule.step_is_live(db, step):
        return
    outcome = BaseOutcome.model_validate(done.result)
    if not _is_project_review(step):
        failures.raise_flags(manager, db, step, done.result)
    if step.task_id is None and step.kind == ask.MANAGE:
        _manage_done(manager, db, step, outcome)
    elif outcome.status == "needs_input":
        failures.needs_input(manager, db, step, outcome)
    elif step.task_id is None and step.kind == "design":
        projects.project_design_done(manager, db, step, done.result)
    elif _is_project_review(step):
        projects.project_review_done(manager, db, step, done.result)
    elif step.task_id is None and step.kind == "validate":
        return  # an old Project validate, begun before the Project review
    elif step.task_id is None:
        projects.project_plan_done(manager, db, step, done.result)
    # A done Task Step is sequenced by Core, which calls `Manager.judge`.


def _manage_done(
    manager: Manager, db: Session, step: StepRow, outcome: BaseOutcome
) -> None:
    """Raise the Note a done Manager Step's move leads to; a stop cannot judge."""
    if outcome.status == "done":
        moves.raise_note(manager, db, step)
        return
    ask.cannot_judge(
        manager,
        db,
        project_id_of(step),
        StepInput.from_json(step.input),
        f"The Manager Step stopped: {outcome.question or outcome.summary}",
    )


def _item_arrived(
    manager: Manager, db: Session, fact: FactRow, item: ItemArrived
) -> None:
    if item.kind in base_checks.BASE_KINDS:
        red_main.base_changed(manager, db, item)
    else:
        github.item_arrived(manager, db, fact, item)


type Reaction = Callable[[Manager, Session, FactRow, Any], None]

REACTIONS: dict[type[FactPayload], Reaction] = {
    NoteRaised: projects.project_note,
    NoteForwarded: projects.forwarded_note,
    NoteAnswered: failures.note_answered,
    StepDone: _step_done,
    StepAccepted: projects.step_accepted,
    StepFailed: failures.step_failed,
    StepInterrupted: failures.step_interrupted,
    RequestHeld: gates.request_held,
    RequestAllowed: gates.request_allowed,
    RequestApproved: gates.request_approved,
    RequestDeclined: gates.request_declined,
    TaskCompleted: tasks.task_completed,
    PrMerged: tasks.pr_merged,
    PrMergeAwaitingChecks: tasks.merge_awaiting_checks,
    PrMergeFailed: tasks.merge_failed,
    TaskAbandoned: tasks.task_abandoned,
    PrCloseFailed: github.close_failed,
    ProjectAbandoned: projects.project_abandoned,
    ProjectCompleted: projects.project_completed,
    ItemArrived: _item_arrived,
}
