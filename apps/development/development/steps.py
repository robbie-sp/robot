from pathlib import Path
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError
from sqlalchemy import select

from core.tools.github import GitHubError
from core.work import (
    ProjectRow,
    StepRow,
    TaskRow,
    plan_change_errors,
)
from core.work.sessions.app import BaseOutcome, OutcomeInvalid, SessionSpec
from development.context import design_doc_path, render_context
from development.models import DevProjectRow, DevTaskRow
from development.outcomes import ExecuteOutcome, ProjectPlanOutcome, outcome_model

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.tools.github import GitHubTool

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class CommentRef(BaseModel):
    """A PR comment item handed to an execute Step."""

    model_config = ConfigDict(extra="forbid")

    item_id: str
    author: str
    body: str
    url: str
    path: str | None = None
    line: int | None = None


class QA(BaseModel):
    """A question a Session asked the owner and the owner's answer."""

    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str


class StepInput(BaseModel):
    """What sent a Step off: stored as the Step's `input`."""

    model_config = ConfigDict(extra="forbid")

    feedback: str | None = None
    comments: list[CommentRef] = []
    findings: list[str] = []
    owner_text: str | None = None
    qa: list[QA] = []
    merge_error: str | None = None
    guidance: str | None = None
    owner_asked: bool = False
    breakdown: bool = False

    def to_json(self) -> dict[str, JsonValue]:
        """Return the input as a JSON object, for `StepStartRequested.input`."""
        return self.model_dump(mode="json")

    @classmethod
    def from_json(cls, data: dict[str, JsonValue]) -> Self:
        """Return the input stored on a Step."""
        return cls.model_validate(data)


def _prompt_kind(step: StepRow, task: TaskRow | None) -> str:
    """Return the prompt file's stem for `step`."""
    if task is None:
        return "project-plan"
    if step.kind == "plan":
        return "plan"
    if step.kind == "execute" and task.task_type == "cleanup":
        return "cleanup"
    return step.kind


class DevelopmentSessions:
    """The Development app's Sessions: prompts, context and outcome models.

    `github` checks the PR an execute Step reports. Core builds the app's
    Manager, which sets it (`Development.manager`), before any Session runs.
    """

    def __init__(self, github: GitHubTool | None = None) -> None:
        self.github = github

    def spec(
        self,
        db: Session,
        step: StepRow,
        workdir: Path,
        outcome_path: Path,  # noqa: ARG002 (the agent gets it as $DEV_OUTCOME_PATH)
    ) -> SessionSpec:
        """Build the Session for `step`, working in `workdir`."""
        project = db.get_one(ProjectRow, step.project_id)
        dev_project = db.get_one(DevProjectRow, step.project_id)
        this_task = (
            None
            if step.task_id is None
            else (
                db.get_one(TaskRow, step.task_id),
                db.get_one(DevTaskRow, step.task_id),
            )
        )
        task = None if this_task is None else this_task[0]
        tasks = list(
            db.scalars(
                select(TaskRow)
                .where(TaskRow.project_id == project.id)
                .order_by(TaskRow.position)
            )
        )
        doc_path = workdir / design_doc_path(dev_project)
        design_doc = doc_path.read_text() if doc_path.is_file() else ""
        prompt = render_context(
            project,
            dev_project,
            tasks,
            this_task,
            step,
            StepInput.from_json(step.input),
            design_doc,
        )
        return SessionSpec(
            prompt=prompt,
            system_prompt_files=[
                PROMPTS_DIR / "common.md",
                PROMPTS_DIR / f"{_prompt_kind(step, task)}.md",
            ],
            cwd=workdir,
            env={},
            name=(
                f"{dev_project.slug}/{'project' if task is None else task.position}"
                f"/{step.kind}-{step.id}"
            ),
        )

    def parse_outcome(self, db: Session, step: StepRow, data: object) -> BaseOutcome:
        """Validate the outcome JSON `data`; raise `OutcomeInvalid` if it is not."""
        task_type = (
            None
            if step.task_id is None
            else db.get_one(TaskRow, step.task_id).task_type
        )
        try:
            outcome = outcome_model(step, task_type).model_validate(data)
        except ValidationError as exc:
            raise OutcomeInvalid(str(exc)) from exc
        if isinstance(outcome, ProjectPlanOutcome) and outcome.plan_change:
            errors = plan_change_errors(db, step.project_id, outcome.plan_change)
            if errors:
                raise OutcomeInvalid("; ".join(errors))
        if (
            isinstance(outcome, ExecuteOutcome)
            and outcome.status != "failed"
            and outcome.pr_number is not None
        ):
            outcome.pr_url = self._open_pr_url(db, step, outcome.pr_number)
        return outcome

    def _open_pr_url(self, db: Session, step: StepRow, number: int) -> str:
        """Return the URL of PR `number`, if it is open on the Step's Task branch.

        Raise `OutcomeInvalid` if it is not, or if GitHub fails to say.
        """
        if self.github is None:
            msg = "Development's Sessions have no GitHub Tool: no Manager was built"
            raise RuntimeError(msg)
        task = db.get_one(TaskRow, step.task_id)
        branch = db.get_one(DevTaskRow, task.id).branch
        repo = db.get_one(DevProjectRow, task.project_id).repo
        not_found = f"PR #{number} not found on branch {branch}"
        try:
            pr = self.github.pr_view(repo, number)
        except GitHubError as exc:
            msg = f"{not_found}: {exc}"
            raise OutcomeInvalid(msg) from exc
        if pr.state != "open" or pr.head_ref != branch:
            msg = f"{not_found} (#{number} is {pr.state}, on {pr.head_ref})"
            raise OutcomeInvalid(msg)
        return pr.url
