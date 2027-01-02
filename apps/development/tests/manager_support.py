import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from github_support import open_pr
from sqlalchemy import select

from core.history import FactContext, FactRow, SubscriberRunner, append, payload_of
from core.inbox import (
    NoteAnswerRequested,
    NoteRaiseRequested,
    NoteResponse,
    NoteRow,
)
from core.policy import AutonomyRow
from core.route import RequestRow
from core.sources import ItemRow, SweepRequested
from core.work import (
    ProjectCompleteRequested,
    ProjectRow,
    Sequencer,
    SessionEnded,
    SessionRow,
    SessionStarted,
    StepActivated,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepRow,
    TaskAbandonRequested,
    TaskCompleteRequested,
    TaskRow,
)
from development.app import Development
from development.models import DevProjectRow, DevTaskRow
from development.outcomes import (
    DevPlanChange,
    DocumentOutcome,
    ExecuteOutcome,
    Finding,
    FullCheck,
    ManageOutcome,
    Move,
    ProjectPlanOutcome,
    ProjectReviewOutcome,
    Recommendation,
    ReviewReport,
    SpikeOutcome,
    ValidateOutcome,
)
from development.situations import ANSWERABLE_KINDS, unhandled_item_ids

if TYPE_CHECKING:
    from pathlib import Path

REPO = "robbie-sp/robot"
# The full check a validate Step's verdict rests on, as one that passed.
FULL_CHECK = FullCheck(command="platform/check", exit_code=0, summary="9 passed")
LENSES = [
    "intent",
    "correctness",
    "tests",
    "security",
    "architecture",
    "quality",
    "documents",
]
OWNER = FactContext(principal="owner")
DEFAULT_TEXT = "Add widgets\nWidgets everywhere, please."


def git(path: Path, *args: str) -> None:
    """Run git in the repository at `path`, as a test's own author."""
    author = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(
        ["git", "-C", str(path), *author, *args], check=True, capture_output=True
    )


def base_repo(path: Path, agents: str = "base rules\n") -> Path:
    """A workdir whose `origin/main` holds `agents` as its `AGENTS.md`."""
    path.mkdir(parents=True, exist_ok=True)
    (path / "AGENTS.md").write_text(agents)
    git(path, "init", "--quiet")
    git(path, "add", "AGENTS.md")
    git(path, "commit", "--quiet", "-m", "base")
    git(path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return path


def create_ops(*titles):
    return DevPlanChange.model_validate(
        {
            "ops": [
                {"op": "create", "title": t, "description": f"{t}.", "after": None}
                for t in titles
            ]
        }
    )


def plan_done(change=None, summary="Plan summary"):
    return ProjectPlanOutcome(
        status="done", summary=summary, plan_change=change or DevPlanChange()
    )


PLAN_TEXT = "## One\n\n### Plan\nDo it."


def task_plan_done():
    return DocumentOutcome(status="done", summary="Task plan summary")


def execute_done(pr_number, answers=()):
    return ExecuteOutcome(
        status="done",
        summary="Executed",
        pr_number=pr_number,
        pr_url=f"https://github.com/{REPO}/pull/{pr_number}",
        answers=list(answers),
    )


def finding(problem="Missing test", *, finding_id="t:r1:1", path="a.py", line=3):
    """A tests-lens Finding with every required field, for a test that needs one."""
    return Finding(
        id=finding_id,
        lens="tests",
        path=path,
        line=line,
        problem=problem,
        evidence=f"{path}:{line} asserts nothing",
        fix="Assert the behaviour",
    )


def report(risk="Low. Reversible by revert.", **fields):
    """A ReviewReport with every required field, for a test that needs one."""
    return ReviewReport(risk=risk, **fields)


def recommendation(
    problem="Duplicated helper",
    *,
    rec_id="1:1",
    kind: Literal["change", "pitfall"] = "change",
    path=None,
    line=None,
):
    """A Recommendation with every required field, for a test that needs one."""
    return Recommendation(
        id=rec_id,
        kind=kind,
        problem=problem,
        evidence=f"{problem}, in two Tasks",
        fix="Share one",
        path=path,
        line=line,
    )


def review_done(recommendations=(), verdict=None, **fields):
    """The Project review's outcome; a pass unless it recommends something."""
    recs = [recommendation(r) if isinstance(r, str) else r for r in recommendations]
    return ProjectReviewOutcome(
        status="done",
        summary="Reviewed the Project",
        verdict=verdict or ("fail" if recs else "pass"),
        recommendations=recs,
        report=report(lenses=LENSES),
        check=FULL_CHECK,
        **fields,
    )


def validate_done(verdict, findings=(), **fields):
    return ValidateOutcome(
        status="done",
        summary=f"Validated: {verdict}",
        verdict=verdict,
        findings=[finding(f) if isinstance(f, str) else f for f in findings],
        report=report(),
        check=FULL_CHECK,
        **fields,
    )


def manage_done(action, reason="Because.", *, roadmap=(), tell=None, **fields):
    """A Manager Step's outcome recommending `action`."""
    return ManageOutcome(
        status="done",
        summary=f"Recommend {action}",
        move=Move(action=action, reason=reason, **fields),
        roadmap=list(roadmap),
        tell=tell,
    )


def legacy_flag_note(step, flag):
    """A flag Note as it was raised before flags went to the Manager alone."""
    return NoteRaiseRequested(
        kind="info",
        title=flag.what,
        body_md=f"{flag.what}\n\n{flag.why}\n\n{flag.suggestion}",
        responses=[
            NoteResponse(id="accept", label="Accept suggestion"),
            NoteResponse(id="respond", label="Reply", takes_text=True),
            NoteResponse(id="dismiss", label="Dismiss"),
        ],
        priority="low",
        provenance={
            "project_id": str(step.project_id),
            "step_id": str(step.id),
            "flag": "beyond",
        },
        project_id=step.project_id,
        task_id=step.task_id,
    )


def needs_input(question, model=DocumentOutcome):
    return model(status="needs_input", summary="Stuck", question=question)


@dataclass(frozen=True)
class TaskRef:
    id: int
    project_id: int
    repo: str
    pr_number: int


class Dev:
    """Drives the Manager over a real Core with a fake GitHub."""

    def __init__(self, services, github, tmp_path):
        self.services = services
        self.github = github
        self.tmp_path = tmp_path
        installed = services.apps["development"]
        assert isinstance(installed.runtime, Development)
        self.manager = installed.runtime.manager(services, installed.manifest)
        board = services.apps["noticeboard"]
        board_manager = board.runtime.manager(services, board.manifest)
        self.managers = [
            self.manager,
            board_manager,
            Sequencer(
                services,
                {"development": self.manager, "noticeboard": board_manager},
            ),
        ]
        self.runner = SubscriberRunner(services.engine, services.bus, self.managers)

    # Driving

    def drive(self):
        """Run the Managers, the noticeboard's too, until none has more to do."""
        while sum(self.runner.catch_up(manager) for manager in self.managers):
            pass

    def tx(self):
        return self.services.transaction()

    def owner(self, request):
        with self.tx() as db:
            self.services.router.submit(db, request, OWNER)

    def raise_note(
        self, text=DEFAULT_TEXT, *, repo=None, project_id=None, document=None
    ):
        subject = {} if repo is None else {"repo": repo}
        if document is not None:
            subject["document"] = document
        self.owner(
            NoteRaiseRequested(
                kind=None,
                title=text.splitlines()[0],
                body_md=text,
                subject=subject,
                target_project_id=project_id,
            )
        )
        with self.tx() as db:
            return db.scalars(select(NoteRow.id).order_by(NoteRow.id.desc())).first()

    def answer(self, note_id, response, text=None):
        self.owner(NoteAnswerRequested(note_id=note_id, response=response, text=text))

    def sweep(self):
        self.owner(SweepRequested())

    def set_level(self, gate, level):
        with self.tx() as db:
            db.scalars(
                select(AutonomyRow).where(
                    AutonomyRow.app == "development", AutonomyRow.gate == gate
                )
            ).one().level = level

    # Session results, as the Session runner records them

    def _worker(self, db, step_id):
        step = db.get_one(StepRow, step_id)
        return FactContext(
            principal="core:work",
            app="development",
            project_id=step.project_id,
            task_id=step.task_id,
            step_id=step.id,
        )

    def activate_step(self, step_id):
        with self.tx() as db:
            append(db, StepActivated(step_id=step_id), self._worker(db, step_id))

    def write_document(self, step_id, text=PLAN_TEXT):
        """Give the Step a Session, if it has none, and the document it wrote."""
        with self.tx() as db:
            run_id = db.scalars(
                select(SessionRow.run_id).where(SessionRow.step_id == step_id)
            ).first()
            if run_id is None:
                run_id = f"run-{step_id}"
                ctx = self._worker(db, step_id)
                session = append(
                    db, SessionStarted(step_id=step_id, run_id=run_id), ctx
                )
                append(
                    db,
                    SessionEnded(
                        session_id=session.id, outcome={}, tokens=None, cost_usd=None
                    ),
                    ctx,
                )
        directory = self.artifacts / "sessions" / run_id / "document"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "document.md").write_text(text)

    @property
    def artifacts(self):
        return self.services.config.runtime_dir / "artifacts"

    def finish_step(self, step_id, outcome, document=PLAN_TEXT):
        """Record the Step as done with `outcome`.

        A done Task plan Step has written `PLAN_TEXT` first, as a Session would,
        and `parse_outcome` has put it in the outcome; `document` is its text.
        """
        if isinstance(outcome, DocumentOutcome) and outcome.status == "done":
            self.write_document(step_id, document)
            outcome = outcome.model_copy(update={"document": document})
        with self.tx() as db:
            append(
                db,
                StepDone(step_id=step_id, result=outcome.model_dump(mode="json")),
                self._worker(db, step_id),
            )

    def fail_step(self, step_id, error="pi exited early"):
        with self.tx() as db:
            append(
                db, StepFailed(step_id=step_id, error=error), self._worker(db, step_id)
            )

    def interrupt_step(self, step_id):
        with self.tx() as db:
            append(db, StepInterrupted(step_id=step_id), self._worker(db, step_id))

    def open_pr(self, task_id, files):
        """Open a PR on the Task's branch, as an execute Session would.

        A stacked Task's PR targets the branch of the Task beneath it.
        """
        row = self.get(DevTaskRow, task_id)
        if row.base_task_id is None:
            return open_pr(
                self.github,
                self.services.github,
                REPO,
                self.tmp_path / f"wt-{task_id}",
                row.branch,
                files,
            )
        return self.github.open_pr(
            REPO, row.branch, files, base=self.get(DevTaskRow, row.base_task_id).branch
        )

    # Reads

    def get(self, row_type, row_id):
        with self.tx() as db:
            return db.get_one(row_type, row_id)

    def note(self, note_id):
        return self.get(NoteRow, note_id)

    def request(self, request_id):
        return self.get(RequestRow, request_id)

    def task(self, task_id):
        return self.get(TaskRow, task_id)

    def dev_project(self, project_id):
        return self.get(DevProjectRow, project_id)

    def project(self, project_id):
        return self.get(ProjectRow, project_id)

    def step(self, step_id):
        return self.get(StepRow, step_id)

    def item(self, item_id):
        return self.get(ItemRow, item_id)

    def unhandled_item_ids(self, task_id):
        with self.tx() as db:
            return unhandled_item_ids(db, task_id, ANSWERABLE_KINDS)

    def steps(self, *, project_id=None, task_id=None):
        query = select(StepRow).order_by(StepRow.id)
        if project_id is not None:
            query = query.where(StepRow.project_id == project_id)
        if task_id is not None:
            query = query.where(StepRow.task_id == task_id)
        with self.tx() as db:
            return list(db.scalars(query))

    def project_steps(self, project_id):
        return [s for s in self.steps(project_id=project_id) if s.task_id is None]

    def latest_step(self, task_id):
        return self.steps(task_id=task_id)[-1]

    def manage_steps(self, project_id):
        return [s for s in self.project_steps(project_id) if s.kind == "manage"]

    def latest_manage(self, project_id):
        return self.manage_steps(project_id)[-1]

    def manage(self, project_id, action, reason="Because.", **fields):
        """Finish the latest `manage` Step recommending `action`."""
        self.finish_step(
            self.latest_manage(project_id).id, manage_done(action, reason, **fields)
        )
        self.drive()

    def manage_approved(self, project_id, action, reason="Because.", **fields):
        """The Manager recommends `action`; the owner says "Do it" if asked."""
        self.manage(project_id, action, reason, **fields)
        asked = [
            n
            for n in self.notes(state="open", kind="decide", project_id=project_id)
            if "manage_step_id" in n.provenance
        ]
        if asked:
            (note,) = asked
            self.answer(note.id, "do_it")
            self.drive()

    def latest_project_step(self, project_id):
        return self.project_steps(project_id)[-1]

    def tasks(self, project_id):
        with self.tx() as db:
            return list(
                db.scalars(
                    select(TaskRow)
                    .where(TaskRow.project_id == project_id)
                    .order_by(TaskRow.position)
                )
            )

    def build_tasks(self, project_id):
        return [t for t in self.tasks(project_id) if t.task_type == "build"]

    def complete_task(self, task_id):
        """Complete a Task as its merge does, so the Project has a done Task."""
        task = self.task(task_id)
        with self.tx() as db:
            self.manager.submit(
                db,
                TaskCompleteRequested(task_id=task_id),
                project_id=task.project_id,
                task_id=task_id,
            )
        self.drive()

    def closing_task(self, project_id):
        """The closing Task of a Project that predates the Project review."""
        (closing,) = [t for t in self.tasks(project_id) if t.closing]
        return closing

    def notes(self, *, state=None, kind=None, project_id=None, task_id=None):
        query = select(NoteRow).where(NoteRow.raised_by == "manager:development")
        if state is not None:
            query = query.where(NoteRow.state == state)
        if kind is not None:
            query = query.where(NoteRow.kind == kind)
        if project_id is not None:
            query = query.where(NoteRow.project_id == project_id)
        if task_id is not None:
            query = query.where(NoteRow.task_id == task_id)
        with self.tx() as db:
            return list(db.scalars(query.order_by(NoteRow.id)))

    def open_note(self, *, kind=None, project_id=None, task_id=None):
        notes = self.notes(
            state="open", kind=kind, project_id=project_id, task_id=task_id
        )
        assert notes, "no open Note matches"
        return notes[-1]

    def facts(self, *types):
        with self.tx() as db:
            rows = db.scalars(
                select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
            )
            return [(row, payload_of(row)) for row in rows]

    def payloads(self, *types):
        return [payload for _, payload in self.facts(*types)]

    def last_request(self, request_type):
        rows = self.facts(request_type)
        assert rows, f"no {request_type}"
        row, payload = rows[-1]
        return row, payload, self.request(row.id)

    def last_fact_id(self):
        with self.tx() as db:
            return db.scalars(select(FactRow.id).order_by(FactRow.id.desc())).first()

    # Walks

    def project_at_design_gate(self, text=DEFAULT_TEXT, document=None):
        """A new Project whose design Step is done and held at its gate.

        Return the Project id.
        """
        project_id = self.project_designing(text, document)
        self.finish_step(self.latest_project_step(project_id).id, task_plan_done())
        self.drive()
        return project_id

    def project_designing(self, text=DEFAULT_TEXT, document=None):
        """Raise an owner Note for a new Project; return the Project id.

        Its design Step is pending.
        """
        self.raise_note(text, repo=REPO, document=document)
        self.drive()
        with self.tx() as db:
            return db.scalars(
                select(ProjectRow.id).order_by(ProjectRow.id.desc())
            ).first()

    def new_project(self, text=DEFAULT_TEXT, document=None):
        """A new Project whose design was approved; its plan Step is pending.

        Return the Project id.
        """
        project_id = self.project_at_design_gate(text, document)
        self.answer(self.open_note(kind="review", project_id=project_id).id, "approve")
        self.drive()
        return project_id

    def project_with_tasks(self, *titles):
        """A Project whose breakdown creating `titles` was approved."""
        project_id = self.new_project()
        self.finish_step(
            self.latest_project_step(project_id).id, plan_done(create_ops(*titles))
        )
        self.drive()
        self.answer(self.open_note(kind="review", project_id=project_id).id, "approve")
        self.drive()
        return project_id

    def project_at_review(self):
        """A Project whose only Task is done: its review Step is pending.

        Return the Project id.
        """
        project_id = self.project_with_tasks("One")
        (one,) = self.build_tasks(project_id)
        self.complete_task(one.id)
        return project_id

    def project_at_review_gate(self, outcome=None):
        """A Project whose review is done and held at `accept_project`.

        Return the Project id.
        """
        project_id = self.project_at_review()
        self.finish_step(
            self.latest_project_step(project_id).id, outcome or review_done()
        )
        self.drive()
        return project_id

    def finish_project(self, project_id):
        """Pass the pending Project review Step and approve its gate."""
        step = self.latest_project_step(project_id)
        assert step.kind == "review", step.kind
        self.finish_step(step.id, review_done())
        self.drive()
        self.answer(self.open_note(kind="review", project_id=project_id).id, "approve")
        self.drive()

    def project_stalled(self, recommendations=("Gap",), plan_summary="Plan summary"):
        """A Project whose review's plan was declined and the owner's Note cleared.

        Nothing runs and nothing is sequenced, so its Manager is asked. Return the
        Project id.
        """
        project_id = self.project_at_review()
        self.finish_step(
            self.latest_project_step(project_id).id, review_done(recommendations)
        )
        self.drive()
        self.answer(self.open_note(kind="review", project_id=project_id).id, "approve")
        self.drive()
        self.finish_step(
            self.latest_project_step(project_id).id,
            plan_done(create_ops("Fix"), plan_summary),
        )
        self.drive()
        note = self.open_note(kind="review", project_id=project_id)
        self.answer(note.id, "decline")
        self.drive()
        decide = self.open_note(kind="decide", project_id=project_id)
        with self.tx() as db:
            self.manager.clear_note(db, decide.id, "The owner dismissed it")
        self.drive()
        return project_id

    def owner_abandons_task(self, task_id):
        self.owner(TaskAbandonRequested(task_id=task_id, reason="Not needed"))
        self.drive()

    def manager_completes(self, project_id):
        """Complete the Project as its Manager does (the owner may not)."""
        with self.tx() as db:
            self.manager.submit(
                db,
                ProjectCompleteRequested(project_id=project_id),
                project_id=project_id,
            )
        self.drive()

    def task_at_task_plan_gate(self, *titles):
        """The first Task of a new Project, held at `accept_task_plan`.

        Its design is accepted already.
        """
        project_id = self.project_with_tasks(*(titles or ("One",)))
        task = self.build_tasks(project_id)[0]
        self.finish_step(self.latest_step(task.id).id, task_plan_done())
        self.drive()
        self.answer(self.open_note(kind="review", task_id=task.id).id, "approve")
        self.drive()
        self.finish_step(self.latest_step(task.id).id, task_plan_done())
        self.drive()
        return task.id

    def task_executing(self, titles=None):
        """The first Task of a new Project, with its execute Step pending."""
        task_id = self.task_at_task_plan_gate(*(titles or ()))
        self.answer(self.open_note(kind="review", task_id=task_id).id, "approve")
        self.drive()
        return task_id

    def task_validating(self, files=None, titles=None):
        """The first Task, its PR open and its validate Step pending."""
        task_id = self.task_executing(titles)
        number = self.open_pr(task_id, files or {"docs/one.md": "one\n"})
        self.finish_step(self.latest_step(task_id).id, execute_done(number))
        self.drive()
        return task_id, number

    def task_at_merge_gate(self, files=None, titles=None):
        """The first Task, held at its merge gate after a passing validate."""
        task_id, number = self.task_validating(files, titles)
        self.finish_step(self.latest_step(task_id).id, validate_done("pass"))
        self.drive()
        task = self.task(task_id)
        return TaskRef(task.id, task.project_id, REPO, number)

    def stacked_pair(self):
        """Task One at its merge gate, and Task Two started on its branch.

        Return both Tasks' refs. Two's design Step is pending.
        """
        one = self.task_at_merge_gate(titles=("One", "Two"))
        two = self.build_tasks(one.project_id)[1]
        return one, two.id

    def task_to_merge(self, task_id, files=None, validated=None):
        """Take a started Task from its design to a passing validate; return its PR.

        Its design and plan Steps are approved at their gates, its PR is opened
        by its execute Step, and its validate Step passes, with `validated` as its
        outcome if one is given.
        """
        for _ in range(2):
            self.finish_step(self.latest_step(task_id).id, task_plan_done())
            self.drive()
            self.answer(self.open_note(kind="review", task_id=task_id).id, "approve")
            self.drive()
        number = self.open_pr(task_id, files or {"docs/two.md": "two\n"})
        self.finish_step(self.latest_step(task_id).id, execute_done(number))
        self.drive()
        self.finish_step(
            self.latest_step(task_id).id, validated or validate_done("pass")
        )
        self.drive()
        return number


def rounds_spent(dev, task_id):
    """The Task's validate Steps fail until the Manager is asked what follows."""
    number = dev.get(DevTaskRow, task_id).pr_number
    rounds = dev.manager.config.validate_max_rounds
    for left in range(rounds, -1, -1):
        dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", ["Gap"]))
        dev.drive()
        if left:
            dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
            dev.drive()


def recommended(dev, task_id):
    """The open Note of the Manager's recommendation about the Task."""
    dev.manage(dev.task(task_id).project_id, "none", "It is good enough.")
    return dev.open_note(kind="decide", task_id=task_id)


def spike_outcome(conclusion):
    return SpikeOutcome(
        status="done",
        summary="Spiked",
        answered=True,
        conclusion=conclusion,
        evidence=[f"ran it: {conclusion}"],
    )


def asking(dev, *questions):
    """Return the Task and its design Step, which has asked for `questions`."""
    task = dev.build_tasks(dev.project_with_tasks("One"))[0]
    design = dev.latest_step(task.id)
    dev.finish_step(
        design.id,
        needs_input("Which?", DocumentOutcome).model_copy(
            update={"spikes": list(questions)}
        ),
    )
    dev.drive()
    return task, design


def spikes_of(dev, task):
    return [s for s in dev.steps(task_id=task.id) if s.kind == "spike"]
