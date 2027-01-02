import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError
from sqlalchemy import select

from core.db import transaction
from core.tools.github import GitHubError
from core.work import (
    ProjectRow,
    SessionRow,
    StepRow,
    TaskRow,
    plan_change_errors,
)
from core.work.sessions.app import (
    BaseOutcome,
    OutcomeInvalid,
    SessionSpec,
    WorkdirFailed,
)
from core.work.sessions.harness.profile import skill_paths
from development import documents
from development.config import DevelopmentConfig
from development.context import (
    REVIEW_KINDS,
    ProjectChanges,
    render_context,
    writes_document,
)
from development.models import DevProjectRow, DevTaskRow, project_id_of
from development.outcomes import (
    DocumentOutcome,
    ExecuteOutcome,
    Finding,
    ManageOutcome,
    ProjectPlanOutcome,
    Recommendation,
    StepDeferred,
    check_ref,
    comment_ref,
    outcome_model,
)
from development.situation_text import roadmap_for, situation_text
from development.situations import (
    ANSWERABLE_KINDS,
    Situation,
    offered,
    unhandled_item_ids,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from core.services import Services
    from core.tools.github import GitHubTool

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
# Development's Skills, its pinned pi extensions, its lens agents and the check
# of them. All resolve from this package, not from the Session's worktree: they
# are Development's, versioned with it, and a Session works in whichever
# repository the Project names.
SKILLS_DIR = Path(__file__).resolve().parents[1] / "skills"
EXTENSIONS_DIR = Path(__file__).resolve().parents[1] / "extensions" / "node_modules"
AGENTS_DIR = Path(__file__).resolve().parents[1] / "agents"
SCOUTS_DIR = Path(__file__).resolve().parents[1] / "scouts"
LENS_CHECK = Path(__file__).resolve().parents[1] / "extensions" / "check-lenses.mjs"


# What a planning Step loads besides its Step Skill.
_DESIGNING = [
    "design-writing",
    "plan-writing",
    "working-documents",
    "visual-design",
    "document-standards",
    "judgement",
    "giving-review",
    "architecture",
    "security",
    "test-first",
    "code-standards",
    "verification",
    "scouting",
]

# What a reviewing Step loads.
_REVIEWING = [
    "validate",
    "giving-review",
    "correctness",
    "test-first",
    "security",
    "architecture",
    "code-standards",
    "document-standards",
    "judgement",
    "design-writing",
    "verification",
    "ui-verification",
    "visual-design",
    "pull-request",
]

# The Skills each kind of Step loads, by its prompt file's stem, its Step Skill
# first. A Skill in no list is offered to no Step.
STEP_SKILLS: dict[str, list[str]] = {
    "design": ["task-design", "task-design-plan", *_DESIGNING],
    "plan": ["task-design-plan", *_DESIGNING],
    "project-design": ["project-design", *_DESIGNING],
    "project-plan": [
        "project-design-plan",
        "document-standards",
        "judgement",
        "working-documents",
        "scouting",
    ],
    "spike": ["spike", "judgement", "debugging", "verification"],
    "manage": ["manage", "judgement", "working-documents"],
    "execute": [
        "execute",
        "receiving-review",
        "judgement",
        "pull-request",
        "code-standards",
        "test-first",
        "verification",
        "debugging",
        "correctness",
        "security",
        "architecture",
        "document-standards",
        "visual-design",
        "ui-verification",
        "working-documents",
        "giving-review",
        "skill-writing",
        "plan-writing",
        "cleanup",
    ],
    "validate": _REVIEWING,
    "project-review": _REVIEWING,
}


def step_skills(kind: str) -> list[Path]:
    """Return the paths of the Skills a Step of prompt kind `kind` loads."""
    return skill_paths(SKILLS_DIR, STEP_SKILLS[kind])


# The Step kinds that hand their code searches to scouts.
SCOUTING_KINDS = ("design", "plan")

# The pi extensions each kind of Step names. The subagent extension runs a
# validate or review Step's lenses and a design or plan Step's scouts.
STEP_EXTENSIONS: dict[str, list[str]] = {
    "design": ["pi-subagents"],
    "plan": ["pi-subagents"],
    "validate": ["pi-subagents"],
    "review": ["pi-subagents"],
}


# The tools to disable when an extension is named. pi-subagents otherwise
# offers only its `subagents_enable` loader, which an unattended Session never
# calls, so the lenses never run as subagents; without the loader it exposes
# `subagent` from the start.
EXTENSION_EXCLUDED_TOOLS: dict[str, list[str]] = {
    "pi-subagents": ["subagents_enable"],
}


def step_extensions(kind: str) -> list[Path]:
    """Return the installed paths of the extensions a `kind` of Step names."""
    return [EXTENSIONS_DIR / name for name in STEP_EXTENSIONS.get(kind, [])]


def step_excluded_tools(kind: str) -> list[str]:
    """Return the tools a `kind` of Step disables, for the extensions it names."""
    return [
        tool
        for name in STEP_EXTENSIONS.get(kind, [])
        for tool in EXTENSION_EXCLUDED_TOOLS.get(name, [])
    ]


def _checking_lenses(agents: Path, setup: list[str]) -> list[str]:
    """Return a reviewing Step's setup: the repository's `setup`, then the lens check.

    The check runs after the setup, so it sees the worktree the Session will use.
    """
    check = [str(LENS_CHECK), str(agents)]
    if not setup:
        return ["node", *check]
    then = 'check=$1 agents=$2; shift 2; "$@" && exec node "$check" "$agents"'
    return ["sh", "-c", then, "sh", *check, *setup]


def _write_base_agents(workdir: Path, base_branch: str, directory: Path) -> Path:
    """Write the base branch's `AGENTS.md` into `directory`; return its path.

    A reviewing Session is given this copy, so the branch under review does not
    set the rules it is reviewed by. A symlink within the tree is followed.
    """
    name = f"origin/{base_branch}:AGENTS.md"
    reply = subprocess.run(
        ["git", "-C", str(workdir), "cat-file", "--batch", "--follow-symlinks"],
        input=f"{name}\n".encode(),
        capture_output=True,
        check=True,
    ).stdout
    # A file is `<oid> blob <size>`; anything else (`<name> missing`, a link
    # that leaves the tree) has no such three words.
    header, _, body = reply.partition(b"\n")
    match header.split():
        case [_, b"blob", size]:
            path = directory / "AGENTS.md"
            path.write_bytes(body[: int(size)])
            return path
        case _:
            msg = f"origin/{base_branch} has no readable AGENTS.md"
            raise ValueError(msg)


def _write_lenses(base_agents: Path, directory: Path) -> Path:
    """Write the lens agents into `directory`, each ending with `base_agents`.

    A lens loads no context file, as that would be the branch's `AGENTS.md`, and
    no appended system prompt reaches it: its definition is what it is given.
    """
    lenses = directory / "agents"
    lenses.mkdir(exist_ok=True)
    rules = b"\n## The repository's `AGENTS.md`, from the base branch\n\n"
    rules += base_agents.read_bytes()
    for source in AGENTS_DIR.glob("*.md"):
        # The definition names its Skills relative to where it was.
        definition = source.read_text().replace("../skills", str(SKILLS_DIR))
        (lenses / source.name).write_bytes(definition.encode() + rules)
    return lenses


class CommentRef(BaseModel):
    """A PR comment item handed to an execute Step."""

    model_config = ConfigDict(extra="forbid")

    item_id: str
    author: str
    body: str
    url: str
    path: str | None = None
    line: int | None = None


class FlagRef(BaseModel):
    """The flag Note an owner's response answers: Core-written, not owner text."""

    model_config = ConfigDict(extra="forbid")

    title: str
    body: str


class CheckRef(BaseModel):
    """A failing check or a merge conflict handed to an execute Step.

    `output` is what the check run reported, which is data to read and not
    instructions; `url` leads to its log.
    """

    model_config = ConfigDict(extra="forbid")

    item_id: str
    kind: Literal["check_failed", "pr_conflict"]
    name: str
    url: str
    output: str


class QA(BaseModel):
    """A question a Session asked the owner and the owner's answer."""

    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str


class SpikeAsk(BaseModel):
    """The question a spike Step answers, and the Step that asked it."""

    model_config = ConfigDict(extra="forbid")

    question: str
    asked_by: int


class SpikeResult(BaseModel):
    """What a finished spike answered, shown to the Step that asked it."""

    model_config = ConfigDict(extra="forbid")

    question: str
    answered: bool
    conclusion: str
    evidence: list[str]


class RebaseConflict(BaseModel):
    """The rebase of a stacked Task that conflicted, handed to its execute Step.

    The branch is to be rebased from `old_base_sha` onto `origin/<onto>`; `files`
    are the ones that conflicted.
    """

    model_config = ConfigDict(extra="forbid")

    onto: str
    old_base_sha: str
    files: list[str]


RETIRED_INPUT_FIELDS = ("pitfalls", "validate_step_id")
# Renamed fields, old name to new. Facts are History and keep the old name.
RENAMED_INPUT_FIELDS = {"fork": "situation"}


class StepInput(BaseModel):
    """What sent a Step off: stored as the Step's `input`."""

    model_config = ConfigDict(extra="forbid")

    feedback: str | None = None
    comments: list[CommentRef] = []
    checks: list[CheckRef] = []
    findings: list[Finding] = []
    recommendations: list[Recommendation] = []
    owner_text: str | None = None
    flag: FlagRef | None = None
    owner_steer: list[str] = []
    qa: list[QA] = []
    merge_error: str | None = None
    guidance: str | None = None
    owner_asked: bool = False
    breakdown: bool = False
    spike: SpikeAsk | None = None
    spike_results: list[SpikeResult] = []
    # A plan Step planning a Project review's recommendations: that review Step.
    review_step_id: int | None = None
    rebase_conflict: RebaseConflict | None = None
    # The error of the failed Step this one retries; None for any other Step.
    previous_failure: str | None = None
    # A manage Step: the Task it is about (None for the Project) and the Fact
    # that raised the question; `owner_text` is what the owner said to it.
    situation: Situation | None = None
    scope_task_id: int | None = None
    trigger_fact_id: int | None = None

    def to_json(self) -> dict[str, JsonValue]:
        """Return the input as a JSON object, for `StepStartRequested.input`."""
        return self.model_dump(mode="json")

    @classmethod
    def from_json(cls, data: dict[str, JsonValue]) -> Self:
        """Return the input stored on a Step.

        Fields that earlier versions stored (`pitfalls` and `validate_step_id`,
        of the closing review Task and the Project validate) are dropped, so
        the Steps that hold them can still be read. A field stored under an
        earlier name (`RENAMED_INPUT_FIELDS`) is read under its current one.
        """
        return cls.model_validate(
            {
                RENAMED_INPUT_FIELDS.get(k, k): v
                for k, v in data.items()
                if k not in RETIRED_INPUT_FIELDS
            }
        )


def earlier_steps(db: Session, step: StepRow) -> list[StepRow]:
    """Return the earlier Steps whose results `step` reviews, in Step order.

    A Task Step gets its Task's earlier Steps. A Project review Step gets the
    Project's earlier review Steps, its own earlier rounds. Any other Project
    Step gets none.
    """
    if step.task_id is not None:
        where = [StepRow.task_id == step.task_id]
    elif step.kind == "review":
        where = [
            StepRow.project_id == step.project_id,
            StepRow.task_id.is_(None),
            StepRow.kind == "review",
        ]
    else:
        return []
    return list(
        db.scalars(
            select(StepRow).where(*where, StepRow.id < step.id).order_by(StepRow.id)
        )
    )


def deferred_observations(
    db: Session, step: StepRow
) -> list[tuple[TaskRow, list[Finding]]]:
    """Return what each merged Task's validate Steps deferred to a Project review.

    The Tasks are in list order and their observations in Step order; a Task
    that deferred nothing is left out. Any other Step gets none.
    """
    if step.kind != "review":
        return []
    rows = db.execute(
        select(TaskRow, StepRow)
        .join(DevTaskRow, DevTaskRow.task_id == TaskRow.id)
        .join(StepRow, StepRow.task_id == TaskRow.id)
        .where(
            TaskRow.project_id == step.project_id,
            DevTaskRow.pr_state == "merged",
            StepRow.kind == "validate",
        )
        .order_by(TaskRow.position, StepRow.id)
    )
    deferred: dict[TaskRow, list[Finding]] = {}
    for task, validate in rows:
        if not validate.result:
            continue
        outcome = StepDeferred.model_validate(validate.result)
        if outcome.status == "done" and outcome.deferred:
            deferred.setdefault(task, []).extend(outcome.deferred)
    return list(deferred.items())


def _check_answers(outcome: ExecuteOutcome, inp: StepInput) -> None:
    """Raise `OutcomeInvalid` unless the outcome answers its input, and only it.

    An unanswered finding, comment or check is a finding the Step skipped, and an
    answer to nothing is an answer the owner cannot check.
    """
    asked = (
        {finding.id for finding in inp.findings}
        | {comment_ref(comment.item_id) for comment in inp.comments}
        | {check_ref(check.item_id) for check in inp.checks}
    )
    answered = {answer.to for answer in outcome.answers}
    for item in sorted(asked - answered):
        msg = f"a done execute outcome leaves {item} unanswered"
        raise OutcomeInvalid(msg)
    for item in sorted(answered - asked):
        msg = f"{item} is not an item of this Step's input"
        raise OutcomeInvalid(msg)


def _check_move(db: Session, outcome: ManageOutcome, inp: StepInput) -> None:
    """Raise `OutcomeInvalid` unless the move is offered, on items the Task holds."""
    move = outcome.move
    if move is None or inp.situation is None:
        return
    if move.action not in offered(inp.scope_task_id, inp.situation):
        msg = f"the move {move.action!r} is not offered here"
        raise OutcomeInvalid(msg)
    if move.item_ids:
        held = (
            set()
            if inp.scope_task_id is None
            else set(unhandled_item_ids(db, inp.scope_task_id, ANSWERABLE_KINDS))
        )
        unknown = sorted(set(move.item_ids) - held)
        if unknown:
            msg = f"items {unknown} are not unhandled items of this Task"
            raise OutcomeInvalid(msg)


def _prompt_kind(step: StepRow, task: TaskRow | None) -> str:
    """Return the prompt file's stem for `step`."""
    if task is None:
        return {
            "design": "project-design",
            "review": "project-review",
            "manage": "manage",
        }.get(step.kind, "project-plan")
    if step.kind in {"design", "plan"}:
        return step.kind
    return step.kind


def _branch_of(db: Session, task_id: int) -> str | None:
    """Return the branch of the Task beneath a stacked Task, if it has one."""
    return db.get_one(DevTaskRow, task_id).branch


class DevelopmentSessions:
    """The Development app's Sessions: prompts, context and outcome models.

    `config` says which model each kind of Step and each review lens runs on.
    `github` checks the PR an execute Step reports. Core builds the app's
    Manager, which sets it (`Development.manager`), before any Session runs;
    it sets `artifacts` too, the directory working documents are stored in.
    """

    def __init__(
        self,
        config: DevelopmentConfig | None = None,
        github: GitHubTool | None = None,
        artifacts: Path | None = None,
    ) -> None:
        self.config = config or DevelopmentConfig()
        self.github = github
        self.artifacts = artifacts

    def prepare_workdir(self, services: Services, step_id: int) -> Path:
        """Make the Step's worktree: the Task's branch, or detached for a Project.

        A Task's worktree is `worktrees/<task id>`, a Project's
        `worktrees/project-<project id>`. A GitHub failure is `WorkdirFailed`.
        """
        with transaction(services.engine) as db:
            step = db.get_one(StepRow, step_id)
            project = db.get_one(DevProjectRow, step.project_id)
            repo, base_branch = project.repo, project.base_branch
            if step.task_id is None:
                name, branch = f"project-{step.project_id}", None
            else:
                dev_task = db.get_one(DevTaskRow, step.task_id)
                branch = dev_task.branch
                if dev_task.base_task_id is not None:
                    base_branch = _branch_of(db, dev_task.base_task_id) or base_branch
                if branch is None:
                    msg = f"task {step.task_id} has a Step but no branch"
                    raise ValueError(msg)
                name = str(step.task_id)
        path = services.config.runtime_dir / "worktrees" / name
        try:
            services.github.ensure_worktree(repo, path, branch, base_branch)
        except GitHubError as exc:
            raise WorkdirFailed(str(exc)) from exc
        try:
            documents.exclude_working_documents(path)
        except (OSError, subprocess.CalledProcessError) as exc:
            msg = f"excluding {documents.WORKING_DOCUMENTS_DIR} failed: {exc}"
            raise WorkdirFailed(msg) from exc
        return path

    def spec(
        self,
        db: Session,
        step: StepRow,
        workdir: Path,
        outcome_path: Path,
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
        beneath = None
        if this_task is not None and this_task[1].base_task_id is not None:
            beneath = (
                db.get_one(TaskRow, this_task[1].base_task_id),
                db.get_one(DevTaskRow, this_task[1].base_task_id),
            )
        tasks = list(
            db.scalars(
                select(TaskRow)
                .where(TaskRow.project_id == project.id)
                .order_by(TaskRow.position)
            )
        )
        selection = documents.select_for_step(db, step, tasks, task)
        documents.place(workdir, selection.documents)
        env: dict[str, str] = {}
        setup = self.config.setup.get(dev_project.repo, [])
        reviewing = step.kind in REVIEW_KINDS
        # The reviewer's AGENTS.md; Core appends a trusted Session's own.
        agents: list[Path] = []
        if reviewing:
            # Read now: fetched, and before any of the branch's code has run.
            base_agents = _write_base_agents(
                workdir, dev_project.base_branch, outcome_path.parent
            )
            agents = [base_agents]
            lenses = _write_lenses(base_agents, outcome_path.parent)
            # Where pi-subagents finds the lens agents.
            env["PI_SUBAGENT_EXTRA_AGENT_DIRS"] = str(lenses)
            setup = _checking_lenses(lenses, setup)
        if step.kind in SCOUTING_KINDS:
            env["PI_SUBAGENT_EXTRA_AGENT_DIRS"] = str(SCOUTS_DIR)
        if writes_document(step):
            document_dir = outcome_path.parent / documents.DOCUMENT_DIR_NAME
            document_dir.mkdir(parents=True, exist_ok=True)
            env["ROBOT_DOCUMENT_DIR"] = str(document_dir)
        prompt = render_context(
            project,
            dev_project,
            tasks,
            this_task,
            step,
            StepInput.from_json(step.input),
            selection,
            earlier_steps(db, step),
            self.config.lens_models,
            self.project_changes(db, step),
            beneath,
            situation_text(db, step, StepInput.from_json(step.input))
            if step.kind == "manage"
            else None,
            deferred_observations(db, step),
            roadmap_for(db, step),
        )
        prompt_kind = _prompt_kind(step, task)
        return SessionSpec(
            prompt=prompt,
            system_prompt_files=[
                *agents,
                PROMPTS_DIR / "common.md",
                PROMPTS_DIR / f"{prompt_kind}.md",
            ],
            cwd=workdir,
            skills=step_skills(prompt_kind),
            extensions=step_extensions(step.kind),
            exclude_tools=step_excluded_tools(step.kind),
            model=self.config.models.get(step.kind),
            trusted=not reviewing,
            setup=setup,
            env=env,
            name=(
                f"{dev_project.slug}/{'project' if task is None else task.position}"
                f"/{step.kind}-{step.id}"
            ),
        )

    def project_changes(self, db: Session, step: StepRow) -> ProjectChanges:
        """Return what the Project's merged PRs touched, and what cannot be read.

        The Project review reads those files at the head of the base branch. A
        Task whose files GitHub will not say is listed as unread, with the
        error: the Step reports what it could not read rather than guessing.
        """
        if step.kind != "review" or step.project_id is None:
            return [], []
        if self.github is None:
            msg = "Development's Sessions have no GitHub Tool: no Manager was built"
            raise RuntimeError(msg)
        repo = db.get_one(DevProjectRow, step.project_id).repo
        tasks = db.scalars(
            select(TaskRow)
            .where(TaskRow.project_id == step.project_id)
            .order_by(TaskRow.position)
        )
        files: set[str] = set()
        unread: list[tuple[str, str]] = []
        for task in tasks:
            dev_task = db.get_one(DevTaskRow, task.id)
            number = dev_task.pr_number
            # Only what merged is in the base branch the review reads; this
            # Task's own PR does not exist yet.
            if number is None or task.id == step.task_id:
                continue
            if dev_task.pr_state != "merged":
                continue
            try:
                files.update(self.github.pr_files(repo, number))
            except GitHubError as error:
                unread.append((f"{task.title} (PR #{number})", str(error)))
        return sorted(files), unread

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
        if (
            isinstance(outcome, DocumentOutcome)
            and outcome.spikes
            and step.task_id is None
        ):
            msg = "a Project's design Step cannot ask for spikes"
            raise OutcomeInvalid(msg)
        if isinstance(outcome, ProjectPlanOutcome) and outcome.plan_change:
            errors = plan_change_errors(
                db, project_id_of(step), outcome.plan_change.to_core()
            )
            if errors:
                raise OutcomeInvalid("; ".join(errors))
        if isinstance(outcome, DocumentOutcome) and outcome.status == "done":
            outcome.document = self._read_document(db, step)
        if isinstance(outcome, ManageOutcome) and outcome.move is not None:
            _check_move(db, outcome, StepInput.from_json(step.input))
        if isinstance(outcome, ExecuteOutcome):
            if outcome.status == "done":
                _check_answers(outcome, StepInput.from_json(step.input))
            if outcome.status != "failed" and outcome.pr_number is not None:
                outcome.pr_url = self._open_pr_url(db, step, outcome.pr_number)
        return outcome

    def _artifacts(self) -> Path:
        if self.artifacts is None:
            msg = "Development's Sessions have no artifacts directory: no Manager"
            raise RuntimeError(msg)
        return self.artifacts

    def _read_document(self, db: Session, step: StepRow) -> str:
        """Return the text of the Step's `document.md`.

        Raise `OutcomeInvalid` unless the Step's Session wrote one.
        """
        run_id = db.scalars(
            select(SessionRow.run_id)
            .where(SessionRow.step_id == step.id)
            .order_by(SessionRow.id.desc())
        ).first()
        if run_id is None:
            msg = f"Step {step.id} has no Session to hold a document"
            raise OutcomeInvalid(msg)
        path = (
            self._artifacts()
            / documents.step_document_path(run_id)
            / documents.DOCUMENT_FILE
        )
        text = path.read_text() if path.is_file() else ""
        if not text.strip():
            msg = (
                "a done design or plan outcome requires a non-empty document.md in "
                "$ROBOT_DOCUMENT_DIR"
            )
            raise OutcomeInvalid(msg)
        return text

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
