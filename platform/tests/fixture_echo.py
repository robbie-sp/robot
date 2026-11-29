"""The `echo` fixture app (`fixture_apps/echo`): Core running without Development."""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from core.work import Settled
from core.work.sessions.app import BaseOutcome, OutcomeInvalid, SessionSpec

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.history import FactRow
    from core.registry import Detail, InstalledApp, Manifest, NoteField
    from core.services import Services
    from core.sources import Reader
    from core.work import Judgement
    from core.work.steps.models import StepRow
    from core.work.tasks.models import TaskRow


class EchoConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EchoManager:
    """A Manager that reacts to nothing."""

    name = "manager:echo"

    def handle(self, db: Session, fact: FactRow) -> None:
        pass

    def judge(
        self, db: Session, step: StepRow, result: dict[str, JsonValue]
    ) -> Judgement:
        return Settled()

    def input_for(self, db: Session, task: TaskRow, kind: str) -> dict[str, JsonValue]:
        return {}


class EchoSessions:
    """Sessions that work in an empty directory, prompt `echo`, accept any outcome."""

    def prepare_workdir(self, services: Services, step_id: int) -> Path:
        workdir = services.config.runtime_dir / "echo" / str(step_id)
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "AGENTS.md").write_text("rules\n")
        return workdir

    def spec(
        self, db: Session, step: StepRow, workdir: Path, outcome_path: Path
    ) -> SessionSpec:
        return SessionSpec(
            prompt="echo",
            system_prompt_files=[],
            cwd=workdir,
            env={},
            name=f"echo/{step.kind}-{step.id}",
        )

    def parse_outcome(self, db: Session, step: StepRow, data: object) -> BaseOutcome:
        try:
            return BaseOutcome.model_validate(data)
        except ValidationError as exc:
            raise OutcomeInvalid(str(exc)) from exc


class EchoApp:
    config_model: ClassVar[type[BaseModel]] = EchoConfig

    def __init__(self, config: BaseModel) -> None:
        self.config = config
        self.sessions = EchoSessions()
        self.readers: list[Reader] = []

    def manager(self, services: Services, manifest: Manifest) -> EchoManager:
        return EchoManager()

    def owner_note_fields(self, apps: Mapping[str, InstalledApp]) -> list[NoteField]:
        return []

    def check_owner_note(
        self,
        db: Session,
        subject: dict[str, JsonValue],
        apps: Mapping[str, InstalledApp],
    ) -> None:
        pass

    def describe_project(self, db: Session, project_id: int) -> list[Detail]:
        return []

    def describe_task(self, db: Session, task_id: int) -> list[Detail]:
        return []
