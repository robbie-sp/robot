from typing import TYPE_CHECKING, Annotated, Literal, Self, override

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.inbox import reject_bare_task_number
from core.work import AbandonOp, CreateOp, EditOp, MoveOp, PlanChange, ProjectRevision
from core.work.sessions.app import BaseOutcome

if TYPE_CHECKING:
    from core.work import StepRow


type Lens = Literal[
    "intent", "correctness", "tests", "security", "architecture", "quality", "documents"
]
# A string that says nothing is the same as a missing one, and a Finding that
# says nothing is what the review is meant to stop producing.
type Said = Annotated[str, Field(min_length=1)]
# What a Task's design may ask a spike in one outcome.
MAX_SPIKES = 2


class Finding(BaseModel):
    """One must-fix problem a review found, with what in the code shows it.

    `id` is `<task>:<round>:<n>`, so a later round can name an earlier
    finding. `line` is absent only for a whole-file or a missing-file finding.
    """

    model_config = ConfigDict(frozen=True)

    id: Said
    lens: Lens
    path: Said
    line: int | None = None
    problem: Said
    evidence: Said
    fix: Said

    def as_line(self) -> str:
        """Render the finding as one line, for a Note or a ledger entry."""
        where = self.path if self.line is None else f"{self.path}:{self.line}"
        return f"{self.lens} · {where} — {self.problem}"


class Dropped(BaseModel):
    """A candidate the coordinator refuted, and why; a later round reads it."""

    model_config = ConfigDict(frozen=True)

    lens: Lens
    path: Said
    claim: Said
    reason: Said


class ReviewReport(BaseModel):
    """What a review ran, read and looked through, and what it did not."""

    model_config = ConfigDict(frozen=True)

    ran: list[str] = Field(default_factory=list)
    read: list[str] = Field(default_factory=list)
    lenses: list[Lens] = Field(default_factory=list)
    not_checked: list[str] = Field(default_factory=list)
    risk: Said


class FullCheck(BaseModel):
    """The repository's whole check, as a review last ran it.

    `summary` is the line that reports the result, such as pytest's
    `1099 passed`.
    """

    model_config = ConfigDict(frozen=True)

    command: Said
    exit_code: int
    summary: Said


class Flag(BaseModel):
    """A finding beyond the Step's scope, as `judgement` writes one.

    The Manager judges a flag; `steer` marks one the owner is asked instead, at
    once, in a Steer Note.
    """

    model_config = ConfigDict(frozen=True)

    what: Said
    why: Said
    suggestion: Said
    steer: bool = False


class Answer(BaseModel):
    """How a Step answered one finding or comment in its input.

    `to` is a `Finding` id, `comment:<item id>` for a pull request comment, or
    `check:<item id>` for a failing check or a merge conflict.
    """

    model_config = ConfigDict(frozen=True)

    to: Said
    disposition: Literal["fixed", "already_true", "rejected", "flagged"]
    evidence: Said


def comment_ref(item_id: str) -> str:
    """Return the `Answer.to` that names the comment item `item_id`."""
    return f"comment:{item_id}"


def check_ref(item_id: str) -> str:
    """Return the `Answer.to` that names the failing check or conflict `item_id`."""
    return f"check:{item_id}"


class Recommendation(BaseModel):
    """One change the Project review recommends, for the plan Step to make a Task.

    `id` is `<round>:<n>`. A `pitfall` is an entry proposed for a lens Skill's
    "Known pitfalls", or the check rule to add instead; its `fix` is the
    entry's words. `lens`, `path` and `line` are absent for a flag or for a
    recommendation about the Project as a whole.
    """

    model_config = ConfigDict(frozen=True)

    id: Said
    kind: Literal["change", "pitfall"]
    problem: Said
    evidence: Said
    fix: Said
    lens: Lens | None = None
    path: str | None = None
    line: int | None = None

    def as_line(self) -> str:
        """Render the recommendation as one line, for a Note or a ledger entry."""
        if self.path is None:
            where = self.kind
        elif self.line is None:
            where = f"{self.kind} · {self.path}"
        else:
            where = f"{self.kind} · {self.path}:{self.line}"
        lens = "" if self.lens is None else f"{self.lens} · "
        return f"{lens}{where} — {self.problem}"


class ReviewRound(BaseModel):
    """What a ledger and a Note need of any review round: a Task's or the Project's.

    A Task's validate round carries findings and a Project review round carries
    recommendations, so this reads whichever reported it without caring which.
    """

    model_config = ConfigDict(extra="ignore")

    status: Literal["done", "needs_input", "failed"]
    verdict: Literal["pass", "fail"] | None = None
    findings: list[Finding] = Field(default_factory=list)
    deferred: list[Finding] = Field(default_factory=list)
    dropped: list[Dropped] = Field(default_factory=list)
    observations: list[str] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    report: ReviewReport | None = None


class StepFlags(BaseModel):
    """Only the flags of any Step's outcome, whatever else that outcome holds."""

    model_config = ConfigDict(extra="ignore")

    flags: list[Flag] = Field(default_factory=list)


class StepDeferred(BaseModel):
    """Only a validate outcome's status and deferred observations.

    Nothing else of the round is read, so a result from before findings were
    structured can be read too.
    """

    model_config = ConfigDict(extra="ignore")

    status: Literal["done", "needs_input", "failed"]
    deferred: list[Finding] = Field(default_factory=list)


class StepSpikes(BaseModel):
    """Only the spikes a Step asked for, whatever else its outcome holds."""

    model_config = ConfigDict(extra="ignore")

    spikes: list[str] = Field(default_factory=list)


def _require(outcome: BaseOutcome, **fields: object) -> None:
    """Raise unless every named field of a done `outcome` is set."""
    if outcome.status != "done":
        return
    for name, value in fields.items():
        if value is None:
            msg = f"a done outcome requires {name}"
            raise ValueError(msg)


class DevOutcome(BaseOutcome):
    """What every Development Step's outcome carries: Core's, and its flags.

    `check_task_names` covers each text a Note shows in a title or a label. A
    flag or an alternative with a bare Task number would stop the Manager: Core
    refuses its Note. `context.TASK_NAMES` tells the agent which texts it covers.
    """

    flags: list[Flag] = Field(default_factory=list)

    @override
    def check_task_names(self) -> None:
        super().check_task_names()
        for index, flag in enumerate(self.flags):
            reject_bare_task_number(flag.what, f"flags[{index}].what")


class DevCreateOp(BaseModel):
    """Create a build Task: Core's `CreateOp`, whose Task type is not the agent's."""

    model_config = ConfigDict(frozen=True)

    op: Literal["create"]
    title: str
    description: str
    after: int | str | None


type DevPlanOp = Annotated[
    DevCreateOp | EditOp | MoveOp | AbandonOp, Field(discriminator="op")
]


class DevPlanChange(BaseModel):
    """The plan change a Project plan Step proposes; `to_core` makes it Core's."""

    model_config = ConfigDict(frozen=True)

    project: ProjectRevision | None = None
    ops: list[DevPlanOp] = Field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        """Whether the change revises nothing and has no ops."""
        return self.project is None and not self.ops

    def to_core(self) -> PlanChange:
        """Return Core's plan change: each create op makes a build Task."""
        return PlanChange(
            project=self.project,
            ops=[
                CreateOp(task_type="build", **op.model_dump())
                if isinstance(op, DevCreateOp)
                else op
                for op in self.ops
            ],
        )


class ProjectPlanOutcome(DevOutcome):
    """A Project plan Step's outcome: the proposed plan change."""

    plan_change: DevPlanChange | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, plan_change=self.plan_change)
        return self

    @override
    def check_task_names(self) -> None:
        super().check_task_names()
        if self.plan_change is None:
            return
        if self.plan_change.project is not None:
            reject_bare_task_number(
                self.plan_change.project.title, "plan_change.project.title"
            )
        for index, op in enumerate(self.plan_change.ops):
            if isinstance(op, DevCreateOp | EditOp) and op.title is not None:
                reject_bare_task_number(op.title, f"plan_change.ops[{index}].title")


class DocumentOutcome(DevOutcome):
    """The outcome of a Step that writes a document, a file and not the agent's field.

    Such a Step is a Task's design or plan Step, or a Project's design Step.

    `parse_outcome` requires `document.md` in the Step's document directory and
    sets `document` to its text, so the StepDone Fact, and then the database,
    holds the document.
    """

    document: str | None = None
    # A Task's design or plan Step asks for spikes only when it needs input.
    spikes: list[Said] = Field(default_factory=list, max_length=MAX_SPIKES)

    @model_validator(mode="before")
    @classmethod
    def _question_from_spikes(cls, data: object) -> object:
        """Let `spikes` stand for the question that `needs_input` requires."""
        if isinstance(data, dict) and data.get("spikes") and not data.get("question"):
            return {**data, "question": "; ".join(map(str, data["spikes"]))}
        return data

    @model_validator(mode="after")
    def _spikes_need_input(self) -> Self:
        if self.spikes and self.status != "needs_input":
            msg = "spikes are asked only by a needs_input outcome"
            raise ValueError(msg)
        return self


class SpikeOutcome(DevOutcome):
    """A spike Step's outcome: whether it answered, the conclusion and its evidence.

    A spike keeps nothing and opens no pull request, so one that names a pull
    request is invalid.
    """

    answered: bool | None = None
    conclusion: str | None = None
    evidence: list[Said] = Field(default_factory=list)
    pr_number: int | None = None
    pr_url: str | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        if self.pr_number is not None or self.pr_url is not None:
            msg = "a spike opens no pull request"
            raise ValueError(msg)
        _require(self, answered=self.answered, conclusion=self.conclusion)
        if self.status == "done" and self.answered and not self.evidence:
            msg = "an answered spike requires evidence"
            raise ValueError(msg)
        return self


class ExecuteOutcome(DevOutcome):
    """An execute Step's outcome: the open PR, and an answer per input item.

    `pr_url` is not the agent's to write: `parse_outcome` sets it from GitHub.
    """

    pr_number: int | None = None
    pr_url: str | None = None
    answers: list[Answer] = Field(default_factory=list)

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, pr_number=self.pr_number)
        return self


class ValidateOutcome(DevOutcome):
    """A validate Step's outcome: the verdict, what it found, and its report.

    `findings` must be fixed before merge; `deferred` waits for the Project
    review; `dropped` records what was refuted, so a later round does not
    raise it again. `check` is the full check the verdict rests on: a pass
    needs it to exit 0, whatever the review thinks of a failure.
    """

    verdict: Literal["pass", "fail"] | None = None
    findings: list[Finding] = Field(default_factory=list)
    deferred: list[Finding] = Field(default_factory=list)
    dropped: list[Dropped] = Field(default_factory=list)
    report: ReviewReport | None = None
    check: FullCheck | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, verdict=self.verdict, report=self.report, check=self.check)
        if (
            self.verdict == "pass"
            and self.check is not None
            and self.check.exit_code != 0
        ):
            msg = (
                f"a pass requires the full check to exit 0; {self.check.command} "
                f"exited with exit code {self.check.exit_code}"
            )
            raise ValueError(msg)
        return self


class ProjectReviewOutcome(DevOutcome):
    """The Project review Step's outcome: a verdict, observations, recommendations.

    The verdict is on the Project design.
    The review changes no file, so nothing here is a pull request. A `fail`
    needs a recommendation to act on; a `pass` needs the full check to exit 0,
    as a Task's validate does. `dropped` records what was refuted, so a later
    round does not raise it again.
    """

    verdict: Literal["pass", "fail"] | None = None
    observations: list[Said] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    dropped: list[Dropped] = Field(default_factory=list)
    report: ReviewReport | None = None
    check: FullCheck | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, verdict=self.verdict, report=self.report, check=self.check)
        if (
            self.status == "done"
            and self.verdict == "fail"
            and not self.recommendations
        ):
            msg = "a fail verdict requires a recommendation"
            raise ValueError(msg)
        if (
            self.verdict == "pass"
            and self.check is not None
            and self.check.exit_code != 0
        ):
            msg = (
                f"a pass requires the full check to exit 0; {self.check.command} "
                f"exited with exit code {self.check.exit_code}"
            )
            raise ValueError(msg)
        return self

    def all_recommendations(self) -> list[Recommendation]:
        """Return the recommendations, then each flag as one.

        A flag raised in a review is a recommendation of its round: it raises
        no Note and creates no Task.
        """
        flagged = [
            Recommendation(
                id=f"flag:{index}",
                kind="change",
                problem=flag.what,
                evidence=flag.why,
                fix=flag.suggestion,
            )
            for index, flag in enumerate(self.flags, start=1)
        ]
        return [*self.recommendations, *flagged]


type Action = Literal[
    "execute",
    "plan",
    "design",
    "review",
    "answer",
    "dismiss_items",
    "rebase",
    "replan",
    "none",
]


class Move(BaseModel):
    """What the Manager recommends the work does next: one move.

    The move names no merge, accept or abandon: code offers those as responses
    of its own, and the owner decides them. Code checks the move against the
    ones the situation offers (`situations.offered`) before it acts on it.
    """

    model_config = ConfigDict(frozen=True)

    action: Action
    reason: Said
    guidance: str | None = None
    item_ids: list[int] = Field(default_factory=list)
    answer: str | None = None
    source: str | None = None
    alternatives: list[Said] = Field(default_factory=list)

    @model_validator(mode="after")
    def _action_fields(self) -> Self:
        if self.action == "answer" and not (self.answer and self.source):
            msg = "an answer move requires answer and source"
            raise ValueError(msg)
        if self.action == "dismiss_items" and not self.item_ids:
            msg = "a dismiss_items move requires item_ids"
            raise ValueError(msg)
        return self


class ManageOutcome(DevOutcome):
    """A Manager Step's outcome: the one move it recommends, and what to record.

    `roadmap` holds the findings the Project does not need, for an execute Step to
    write down. `tell` is what the owner should know now, such as an exposed secret.
    Neither asks the owner anything.
    """

    move: Move | None = None
    roadmap: list[str] = Field(default_factory=list)
    tell: str | None = None

    @model_validator(mode="after")
    def _done_fields(self) -> Self:
        _require(self, move=self.move)
        return self

    @override
    def check_task_names(self) -> None:
        super().check_task_names()
        if self.move is not None:
            for index, text in enumerate(self.move.alternatives):
                reject_bare_task_number(text, f"move.alternatives[{index}]")


def outcome_model(step: StepRow, task_type: str | None) -> type[DevOutcome]:
    """Return the outcome model for `step`; `task_type` is None for a Project Step."""
    if step.kind == "design" or (step.kind == "plan" and task_type is not None):
        return DocumentOutcome
    if step.kind == "plan":
        return ProjectPlanOutcome
    return {
        "execute": ExecuteOutcome,
        "review": ProjectReviewOutcome,
        "spike": SpikeOutcome,
        "manage": ManageOutcome,
    }.get(step.kind, ValidateOutcome)
