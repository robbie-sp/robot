"""The `seq` fixture app (`fixture_apps/seq`): a scripted Manager for the sequencer."""

from typing import TYPE_CHECKING, ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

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


class SeqConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SeqManager:
    """A Manager that reacts to nothing; `judge` answers from `script`."""

    name = "manager:seq"
    script: list[Judgement] = []  # noqa: RUF012  (set by the test)

    def handle(self, db: Session, fact: FactRow) -> None:
        pass

    def judge(
        self, db: Session, step: StepRow, result: dict[str, JsonValue]
    ) -> Judgement:
        return self.script.pop(0)

    def input_for(self, db: Session, task: TaskRow, kind: str) -> dict[str, JsonValue]:
        return {"from": "input_for", "kind": kind}


class SeqSessions:
    """Sessions that work in an empty directory, prompt `seq`, accept any outcome."""

    def prepare_workdir(self, services: Services, step_id: int) -> Path:
        workdir = services.config.runtime_dir / "seq" / str(step_id)
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "AGENTS.md").write_text("rules\n")
        return workdir

    def spec(
        self, db: Session, step: StepRow, workdir: Path, outcome_path: Path
    ) -> SessionSpec:
        return SessionSpec(
            prompt="seq",
            system_prompt_files=[],
            cwd=workdir,
            env={},
            name=f"seq/{step.kind}-{step.id}",
        )

    def parse_outcome(self, db: Session, step: StepRow, data: object) -> BaseOutcome:
        try:
            return BaseOutcome.model_validate(data)
        except ValidationError as exc:
            raise OutcomeInvalid(str(exc)) from exc


class SeqApp:
    config_model: ClassVar[type[BaseModel]] = SeqConfig

    def __init__(self, config: BaseModel) -> None:
        self.config = config
        self.sessions = SeqSessions()
        self.readers: list[Reader] = []

    def manager(self, services: Services, manifest: Manifest) -> SeqManager:
        return SeqManager()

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
