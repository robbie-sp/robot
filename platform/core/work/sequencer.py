"""Core runs the Steps and gates a Task type declares; the Manager only judges.

After a Task's Step is done, the sequencer asks the app's Manager what the
outcome leads to (`judge`). Going on is Core's: the next kind in the type's
`steps`, through the gate the type's `gates` declares for the finished kind.
When the owner accepts a gated Step, the sequencer starts the next kind with
the input the Manager gives (`input_for`). Step kinds are never named here.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from core.history import FactContext, payload_of
from core.work.projects.models import ProjectRow
from core.work.sessions.app import BaseOutcome
from core.work.steps.facts import (
    StepAccepted,
    StepAcceptRequested,
    StepDone,
    StepStartRequested,
)
from core.work.steps.models import StepRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue
    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.registry import InstalledApp, Manifest
    from core.route import Request
    from core.services import Services

SEQUENCER_PRINCIPAL = "core:sequencer"
CLOSED_TASK_STATES = ("done", "abandoned")


@dataclass(frozen=True)
class Advance:
    """Go on to the next declared kind (through its gate), with this input."""

    input: dict[str, JsonValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Rerun:
    """Start a declared kind again, with this input."""

    kind: str
    input: dict[str, JsonValue] = field(default_factory=dict)


@dataclass(frozen=True)
class Settled:
    """The Manager has already acted on the outcome; Core starts nothing."""


type Judgement = Advance | Rerun | Settled


class SequencedManager(Protocol):
    """What the sequencer asks of an app's Manager."""

    name: str

    def handle(self, db: Session, fact: FactRow) -> None:
        """React to `fact`, as every subscriber does."""
        ...

    def judge(
        self, db: Session, step: StepRow, result: dict[str, JsonValue]
    ) -> Judgement:
        """Say what a done Task Step's outcome leads to."""
        ...

    def input_for(self, db: Session, task: TaskRow, kind: str) -> dict[str, JsonValue]:
        """Return the input of Step `kind`, started after an accepted gate."""
        ...


def first_step(manifest: Manifest, task: TaskRow) -> str:
    """Return the kind of the first Step of `task`'s type."""
    return manifest.task_types[task.task_type].steps[0]


class AdvanceInvalid(ValueError):  # noqa: N818
    """A Manager advanced past the last Step of a Task type."""


class Sequencer:
    """A subscriber that starts each Task Step after the last, per the manifest."""

    name = "core:sequencer"

    def __init__(
        self, services: Services, managers: Mapping[str, SequencedManager]
    ) -> None:
        self._services = services
        self._managers = managers

    def handle(self, db: Session, fact: FactRow) -> None:
        """Sequence after a done Task Step or an accepted one; ignore all else."""
        payload = payload_of(fact)
        if isinstance(payload, StepDone):
            self._done(db, payload)
        elif isinstance(payload, StepAccepted):
            self._accepted(db, payload)

    def _installed(self, task: TaskRow) -> InstalledApp:
        return self._services.apps[task.app]

    def _live_task(self, db: Session, step: StepRow) -> TaskRow | None:
        """Return the Step's Task if its Project is active and it is open."""
        if step.task_id is None:
            return None
        task = db.get_one(TaskRow, step.task_id)
        if (
            task.project_id is not None
            and db.get_one(ProjectRow, task.project_id).state != "active"
        ):
            return None
        if task.state in CLOSED_TASK_STATES:
            return None
        return task

    def _done(self, db: Session, done: StepDone) -> None:
        step = db.get_one(StepRow, done.step_id)
        task = self._live_task(db, step)
        if task is None:
            return
        outcome = BaseOutcome.model_validate(done.result)
        if outcome.status != "done":
            return
        spec = self._installed(task).manifest.task_types[task.task_type]
        judgement = self._managers[task.app].judge(db, step, done.result)
        match judgement:
            case Settled():
                return
            case Rerun(kind=kind, input=inp):
                self._start(db, task, kind, inp)
            case Advance(input=inp):
                if step.kind in spec.gates:
                    self._submit(
                        db,
                        task,
                        StepAcceptRequested(step_id=step.id, summary=outcome.summary),
                        step_id=step.id,
                    )
                    return
                following = _next_kind(spec.steps, step.kind)
                if following is None:
                    msg = f"Manager advanced past the last Step {step.kind!r}"
                    raise AdvanceInvalid(msg)
                self._start(db, task, following, inp)

    def _accepted(self, db: Session, accepted: StepAccepted) -> None:
        step = db.get_one(StepRow, accepted.step_id)
        task = self._live_task(db, step)
        if task is None:
            return
        spec = self._installed(task).manifest.task_types[task.task_type]
        following = _next_kind(spec.steps, step.kind)
        if following is None:
            return
        inp = self._managers[task.app].input_for(db, task, following)
        self._start(db, task, following, inp)

    def _start(
        self, db: Session, task: TaskRow, kind: str, inp: dict[str, JsonValue]
    ) -> None:
        self._submit(
            db,
            task,
            StepStartRequested(
                kind=kind, project_id=task.project_id, task_id=task.id, input=inp
            ),
        )

    def _submit(
        self,
        db: Session,
        task: TaskRow,
        request: Request,
        *,
        step_id: int | None = None,
    ) -> None:
        self._services.router.submit(
            db,
            request,
            FactContext(
                principal=SEQUENCER_PRINCIPAL,
                app=task.app,
                project_id=task.project_id,
                task_id=task.id,
                step_id=step_id,
            ),
        )


def _next_kind(steps: list[str], kind: str) -> str | None:
    """Return the kind after `kind` in `steps`, or None if it is the last."""
    index = steps.index(kind)
    return steps[index + 1] if index + 1 < len(steps) else None
