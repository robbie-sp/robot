from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, Protocol, Self

from pydantic import BaseModel, model_validator

from core.inbox.names import reject_bare_task_number

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.services import Services
    from core.work.steps.models import StepRow


@dataclass(frozen=True)
class SessionSpec:
    """What a Session runs: the prompt, system prompt files, cwd, env and name.

    `skills` and `extensions` are the Skill directories and pi extensions the
    Step names, already resolved by the app. `exclude_tools` are tool names pi
    disables after every other selection. `model` overrides `pi_model`.
    `setup` is a command the runner runs in `cwd` before the Session starts,
    to install what the workdir needs; a failing setup fails the Step.
    `trusted` False means that nothing in `cwd` instructs the Session: pi runs
    with the project untrusted and loads no context file, not `cwd`'s
    `AGENTS.md` either, so the app names what to append.
    """

    prompt: str
    system_prompt_files: list[Path]
    cwd: Path
    env: dict[str, str]
    name: str
    skills: list[Path] = field(default_factory=list)
    extensions: list[Path] = field(default_factory=list)
    exclude_tools: list[str] = field(default_factory=list)
    model: str | None = None
    setup: list[str] = field(default_factory=list)
    trusted: bool = True


class WorkdirFailed(Exception):  # noqa: N818
    """An app could not prepare a Step's working directory; the Step fails."""


class OutcomeInvalid(Exception):  # noqa: N818
    """A Session's outcome does not satisfy its app's outcome model."""


class BaseOutcome(BaseModel):
    """The outcome every Session writes; an app's outcome models extend it.

    A `needs_input` outcome carries its `question` and a `failed` one its `error`.
    """

    status: Literal["done", "needs_input", "failed"]
    summary: str
    question: str | None = None
    error: str | None = None

    @model_validator(mode="after")
    def _status_fields(self) -> Self:
        if self.status == "needs_input" and self.question is None:
            msg = "a needs_input outcome requires a question"
            raise ValueError(msg)
        if self.status == "failed" and self.error is None:
            msg = "a failed outcome requires an error"
            raise ValueError(msg)
        return self

    def check_task_names(self) -> None:
        """Raise `BareTaskNumber` if a text names a Task by number alone.

        The runner calls this as it accepts a Session's outcome. It is not a
        validator: stored results are read back through these models, and must
        still load if they were accepted before a rule.
        """
        for name in ("summary", "question", "error"):
            text = getattr(self, name)
            if text is not None:
                reject_bare_task_number(text, name)


class SessionApp(Protocol):
    """An app's part in its Sessions: the workdir, the spec and the outcome."""

    def prepare_workdir(self, services: Services, step_id: int) -> Path:
        """Make the directory a Session on the Step works in; return its path.

        Runs on a worker thread outside any transaction. Raise `WorkdirFailed`
        when it cannot be made, and the Step fails.
        """
        ...

    def spec(
        self, db: Session, step: StepRow, workdir: Path, outcome_path: Path
    ) -> SessionSpec:
        """Build the Session for `step`, working in `workdir`."""
        ...

    def parse_outcome(self, db: Session, step: StepRow, data: object) -> BaseOutcome:
        """Validate the outcome JSON `data`; raise `OutcomeInvalid` if it is not.

        Every app-level validity check belongs here, so an invalid outcome always
        fails the Step the ordinary way.
        """
        ...
