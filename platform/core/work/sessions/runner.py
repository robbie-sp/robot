import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING, cast

from sqlalchemy import or_, select

from core.db import transaction
from core.history import FactContext, append
from core.tools.github.tool import GitHubError
from core.work.handlers import WORK_PRINCIPAL
from core.work.projects.models import ProjectRow
from core.work.sessions.app import BaseOutcome, OutcomeInvalid
from core.work.sessions.facts import (
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionStarted,
)
from core.work.sessions.harness import run_pi
from core.work.sessions.models import SessionRow
from core.work.steps.facts import StepActivated, StepDone, StepFailed, StepInterrupted
from core.work.steps.models import StepRow
from core.work.tasks.facts import TaskPrRecorded
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.services import Services
    from core.work.sessions.app import SessionApp, SessionSpec
    from core.work.sessions.harness import HarnessResult


class SessionRunner:
    """Runs a Session for each startable Step and records how each one ended.

    `apps` holds each app's `SessionApp`, keyed by the app's name (`ProjectRow.app`).
    """

    def __init__(self, services: Services, apps: dict[str, SessionApp]) -> None:
        self._services = services
        self._apps = apps

    def startable(self, db: Session) -> list[StepRow]:
        """Pending Steps to start now, oldest first.

        At most one active Step per Project, at most `max_sessions` active in all,
        only in active Projects, and a Task's Steps only while the Task is active.
        """
        active_projects = list(
            db.scalars(select(StepRow.project_id).where(StepRow.state == "active"))
        )
        busy = set(active_projects)
        capacity = self._services.config.max_sessions - len(active_projects)
        pending = db.scalars(
            select(StepRow)
            .join(ProjectRow, ProjectRow.id == StepRow.project_id)
            .outerjoin(TaskRow, TaskRow.id == StepRow.task_id)
            .where(
                StepRow.state == "pending",
                ProjectRow.state == "active",
                or_(StepRow.task_id.is_(None), TaskRow.state == "active"),
            )
            .order_by(StepRow.id)
        )
        startable: list[StepRow] = []
        for step in pending:
            if len(startable) >= capacity:
                break
            if step.project_id in busy:
                continue
            busy.add(step.project_id)
            startable.append(step)
        return startable

    async def run(self) -> None:
        """On each Bus wake, start every startable Step; run until cancelled.

        Database work runs on worker threads, so waiting for SQLite's write
        lock never blocks the event loop.
        """
        bus = self._services.bus
        async with asyncio.TaskGroup() as sessions:
            generation = bus.generation
            while True:
                steps = await asyncio.to_thread(self._startable_in_transaction)
                for step in steps:
                    await self._start(sessions, step)
                generation = await bus.wait(generation)

    def _startable_in_transaction(self) -> list[StepRow]:
        with transaction(self._services.engine) as db:
            return self.startable(db)

    def _load(self, step: StepRow) -> tuple[ProjectRow, TaskRow | None]:
        with transaction(self._services.engine) as db:
            project = db.get_one(ProjectRow, step.project_id)
            task = None if step.task_id is None else db.get_one(TaskRow, step.task_id)
        return project, task

    async def _start(self, sessions: asyncio.TaskGroup, step: StepRow) -> None:
        """Prepare the workdir, record the start, then run the Session in a task.

        The Step is checked again once the workdir is ready, and not started if
        it, its Project or its Task changed state meanwhile.
        """
        project, task = await asyncio.to_thread(self._load, step)
        try:
            workdir = await asyncio.to_thread(self._prepare_workdir, project, task)
        except GitHubError as exc:
            await asyncio.to_thread(
                self._fail_unstarted, step.id, f"workdir preparation failed: {exc}"
            )
            return
        started = await asyncio.to_thread(
            self._record_start, step.id, project.app, workdir
        )
        if started is None:
            return
        session_id, spec, artifacts_dir, outcome_path = started
        sessions.create_task(
            self._session(step.id, session_id, spec, artifacts_dir, outcome_path)
        )

    def _record_start(
        self, step_id: int, app: str, workdir: Path
    ) -> tuple[int, SessionSpec, Path, Path] | None:
        """Record the Session's start if the Step is still startable.

        Return the Session id, its spec, artifacts directory and outcome path,
        or None when the Step is no longer startable.
        """
        with self._services.transaction() as db:
            step = db.get_one(StepRow, step_id)
            if not self._still_startable(db, step):
                return None
            ctx = self._context(db, step)
            session_id = append(db, SessionStarted(step_id=step.id), ctx).id
            append(db, StepActivated(step_id=step.id), ctx)
            artifacts_dir = (
                self._services.config.runtime_dir
                / "artifacts"
                / "sessions"
                / str(session_id)
            )
            artifacts_dir.mkdir(parents=True)
            outcome_path = artifacts_dir / "outcome.json"
            spec = self._apps[app].spec(db, step, workdir, outcome_path)
        spec = replace(
            spec,
            env=spec.env
            | {
                "DEV_OUTCOME_PATH": str(outcome_path),
                "DEV_TASK_ID": "" if step.task_id is None else str(step.task_id),
                "DEV_STEP_ID": str(step.id),
                "DEV_STEP_KIND": step.kind,
                "DEV_SESSION_ID": str(session_id),
            },
        )
        return session_id, spec, artifacts_dir, outcome_path

    def _fail_unstarted(self, step_id: int, error: str) -> None:
        """Fail a Step whose Session could not start, as a Session failure would.

        No Session is recorded: none ran. The Manager retries or raises a Decide
        Note from the `StepFailed` like any other failure.
        """
        with self._services.transaction() as db:
            step = db.get_one(StepRow, step_id)
            if not self._still_startable(db, step):
                return
            ctx = self._context(db, step)
            append(db, StepActivated(step_id=step.id), ctx)
            append(db, StepFailed(step_id=step.id, error=error), ctx)

    def _still_startable(self, db: Session, step: StepRow) -> bool:
        """Whether `step` is pending in an active Project, and its Task is active."""
        if step.state != "pending":
            return False
        if db.get_one(ProjectRow, step.project_id).state != "active":
            return False
        if step.task_id is None:
            return True
        return db.get_one(TaskRow, step.task_id).state == "active"

    def _prepare_workdir(self, project: ProjectRow, task: TaskRow | None) -> Path:
        """Make the Step's worktree: the Task's branch, or detached for a Project."""
        worktrees = self._services.config.runtime_dir / "worktrees"
        if task is None:
            path = worktrees / f"project-{project.id}"
            branch = None
        else:
            if task.branch is None:
                msg = f"task {task.id} has a Step but no branch"
                raise ValueError(msg)
            path = worktrees / str(task.id)
            branch = task.branch
        self._services.github.ensure_worktree(
            project.repo, path, branch, project.base_branch
        )
        return path

    async def _session(
        self,
        step_id: int,
        session_id: int,
        spec: SessionSpec,
        artifacts_dir: Path,
        outcome_path: Path,
    ) -> None:
        config = self._services.config
        result = await run_pi(
            spec,
            artifacts_dir,
            config.session_timeout_minutes * 60,
            config.pi_command,
            config.pi_args,
        )
        await asyncio.to_thread(
            self._finish_in_transaction, step_id, session_id, result, outcome_path
        )

    def _finish_in_transaction(
        self,
        step_id: int,
        session_id: int,
        result: HarnessResult,
        outcome_path: Path,
    ) -> None:
        with self._services.transaction() as db:
            self.finish(
                db, db.get_one(StepRow, step_id), session_id, result, outcome_path
            )

    def finish(
        self,
        db: Session,
        step: StepRow,
        session_id: int,
        result: HarnessResult,
        outcome_path: Path,
    ) -> None:
        """Record how the Session on `step` ended, and so how the Step did."""
        ctx = self._context(db, step)
        outcome = self._outcome(db, step, result, outcome_path)
        if isinstance(outcome, str):
            append(
                db,
                SessionFailed(
                    session_id=session_id,
                    error=outcome,
                    tokens=result.tokens,
                    cost_usd=result.cost_usd,
                ),
                ctx,
            )
            append(db, StepFailed(step_id=step.id, error=outcome), ctx)
            return
        append(
            db,
            SessionEnded(
                session_id=session_id,
                outcome=outcome.model_dump(mode="json"),
                tokens=result.tokens,
                cost_usd=result.cost_usd,
            ),
            ctx,
        )
        if outcome.status == "failed":
            # BaseOutcome requires an error on a failed outcome.
            error = cast("str", outcome.error)
            append(db, StepFailed(step_id=step.id, error=error), ctx)
            return
        if outcome.pr_number is not None and step.task_id is not None:
            pr_error = self._record_pr(db, ctx, step.task_id, outcome.pr_number)
            if pr_error is not None:
                append(db, StepFailed(step_id=step.id, error=pr_error), ctx)
                return
        append(
            db, StepDone(step_id=step.id, result=outcome.model_dump(mode="json")), ctx
        )

    def _outcome(
        self, db: Session, step: StepRow, result: HarnessResult, outcome_path: Path
    ) -> BaseOutcome | str:
        """Return the Session's valid outcome, or the error that failed it."""
        if result.error is not None:
            return result.error
        if not outcome_path.exists():
            return f"no outcome written to {outcome_path}"
        try:
            data = json.loads(outcome_path.read_text())
        except ValueError as exc:  # JSONDecodeError or UnicodeDecodeError
            return f"outcome is not valid JSON: {exc}"
        app = db.get_one(ProjectRow, step.project_id).app
        try:
            return self._apps[app].parse_outcome(db, step, data)
        except OutcomeInvalid as exc:
            return f"invalid outcome: {exc}"

    def _record_pr(
        self, db: Session, ctx: FactContext, task_id: int, number: int
    ) -> str | None:
        """Check the reported PR is open on the Task's branch; record it if new.

        Return the error that fails the Step, or None.
        """
        task = db.get_one(TaskRow, task_id)
        repo = db.get_one(ProjectRow, task.project_id).repo
        not_found = f"PR #{number} not found on branch {task.branch}"
        try:
            pr = self._services.github.pr_view(repo, number)
        except GitHubError as exc:
            return f"{not_found}: {exc}"
        if pr.state != "open" or pr.head_ref != task.branch:
            return f"{not_found} (#{number} is {pr.state}, on {pr.head_ref})"
        if task.pr_number != number:
            append(
                db,
                TaskPrRecorded(task_id=task_id, pr_number=number, pr_url=pr.url),
                ctx,
            )
        return None

    def recover(self, db: Session) -> None:
        """At startup, mark every still-running Session and its Step interrupted."""
        running = db.scalars(
            select(SessionRow)
            .where(SessionRow.state == "running")
            .order_by(SessionRow.id)
        ).all()
        for session in running:
            step = db.get_one(StepRow, session.step_id)
            ctx = self._context(db, step)
            append(db, SessionInterrupted(session_id=session.id), ctx)
            append(db, StepInterrupted(step_id=step.id), ctx)

    def _context(self, db: Session, step: StepRow) -> FactContext:
        return FactContext(
            principal=WORK_PRINCIPAL,
            app=db.get_one(ProjectRow, step.project_id).app,
            project_id=step.project_id,
            task_id=step.task_id,
            step_id=step.id,
        )
