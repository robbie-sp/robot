import asyncio
import json
import logging
import os
from dataclasses import replace
from typing import TYPE_CHECKING, cast
from uuid import uuid4

from sqlalchemy import or_, select

from core.db import transaction
from core.history import FactContext, append
from core.work.handlers import WORK_PRINCIPAL
from core.work.projects.models import ProjectRow
from core.work.sessions.app import BaseOutcome, OutcomeInvalid, WorkdirFailed
from core.work.sessions.facts import (
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionStarted,
)
from core.work.sessions.harness import HarnessResult, run_pi
from core.work.sessions.models import SessionRow
from core.work.steps.facts import StepActivated, StepDone, StepFailed, StepInterrupted
from core.work.steps.models import StepRow
from core.work.tasks.models import TaskRow

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session

    from core.broker import Broker
    from core.gateway import Gateway
    from core.services import Services
    from core.work.sessions.app import SessionApp, SessionSpec


logger = logging.getLogger(__name__)


def _serial_key(step: StepRow) -> tuple[str, int]:
    """Return what allows one active Step at a time: its Project, else its Task."""
    if step.project_id is not None:
        return ("project", step.project_id)
    # `StepStartRequested` requires a project_id or a task_id.
    return ("task", cast("int", step.task_id))


def _failed_result(error: str) -> HarnessResult:
    """Return the result of a Session that never ran pi, failed with `error`."""
    return HarnessResult(
        settled=False,
        aborted=False,
        timed_out=False,
        exit_code=None,
        tokens=None,
        cost_usd=None,
        error=error,
    )


class SessionRunner:
    """Runs a Session for each startable Step and records how each one ended.

    With a `gateway`, each Session's pi calls the model through it; a Session whose
    gateway set-up fails fails its Step rather than run on the owner's login.
    `apps` holds each app's `SessionApp`, keyed by the app's name (`StepRow.app`).
    An app's `prepare_workdir`, `spec` or `parse_outcome` that raises fails the
    Step: `WorkdirFailed` and `OutcomeInvalid` are the documented ways to, and
    any other exception is logged with its traceback, never stopping Core.
    """

    def __init__(
        self,
        services: Services,
        apps: dict[str, SessionApp],
        broker: Broker | None = None,
        gateway: Gateway | None = None,
    ) -> None:
        self._services = services
        self._apps = apps
        self._broker = broker
        self._gateway = gateway

    def startable(self, db: Session) -> list[StepRow]:
        """Pending Steps to start now, oldest first; none while a restart drains.

        At most one active Step per Project (or per Task, for a Task with no
        Project), at most `max_sessions` active in all, only in active Projects,
        and a Task's Steps only while the Task is active.
        """
        if self._services.restart.draining:
            return []
        active = list(db.scalars(select(StepRow).where(StepRow.state == "active")))
        busy = {_serial_key(step) for step in active}
        capacity = self._services.config.max_sessions - len(active)
        pending = db.scalars(
            select(StepRow)
            .outerjoin(ProjectRow, ProjectRow.id == StepRow.project_id)
            .outerjoin(TaskRow, TaskRow.id == StepRow.task_id)
            .where(
                StepRow.state == "pending",
                or_(StepRow.project_id.is_(None), ProjectRow.state == "active"),
                or_(StepRow.task_id.is_(None), TaskRow.state == "active"),
            )
            .order_by(StepRow.id)
        )
        startable: list[StepRow] = []
        for step in pending:
            if len(startable) >= capacity:
                break
            if _serial_key(step) in busy:
                continue
            busy.add(_serial_key(step))
            startable.append(step)
        return startable

    async def run(self) -> None:
        """On each Bus wake, start every startable Step; run until cancelled.

        While a restart drains and no Session runs, tell it Core is idle.
        Database work runs on worker threads, so waiting for SQLite's write
        lock never blocks the event loop.
        """
        bus = self._services.bus
        restart = self._services.restart
        async with asyncio.TaskGroup() as sessions:
            generation = bus.generation
            while True:
                steps = await asyncio.to_thread(self._startable_in_transaction)
                for step in steps:
                    await self._start(sessions, step)
                if restart.draining and not await asyncio.to_thread(self._any_running):
                    restart.idle()
                generation = await bus.wait(generation)

    def _startable_in_transaction(self) -> list[StepRow]:
        with transaction(self._services.engine) as db:
            return self.startable(db)

    def _any_running(self) -> bool:
        with transaction(self._services.engine) as db:
            return (
                db.scalars(
                    select(SessionRow.id).where(SessionRow.state == "running")
                ).first()
                is not None
            )

    async def _start(self, sessions: asyncio.TaskGroup, step: StepRow) -> None:
        """Have the app prepare the workdir, record the start, then run the Session.

        The Step is checked again once the workdir is ready, and not started if
        it, its Project or its Task changed state meanwhile.
        """
        try:
            workdir = await asyncio.to_thread(
                self._apps[step.app].prepare_workdir, self._services, step.id
            )
        except WorkdirFailed as exc:
            await asyncio.to_thread(
                self._fail_unstarted, step.id, f"workdir preparation failed: {exc}"
            )
            return
        except Exception as exc:
            logger.exception(
                "%s's prepare_workdir raised on Step %s", step.app, step.id
            )
            await asyncio.to_thread(
                self._fail_unstarted,
                step.id,
                f"workdir preparation raised {type(exc).__name__}: {exc}",
            )
            return
        started = await asyncio.to_thread(self._record_start, step.id, workdir)
        if started is None:
            return
        session_id, spec, artifacts_dir, outcome_path = started
        spec = await self._with_broker(session_id, spec)
        if self._gateway is not None:
            try:
                spec = await asyncio.to_thread(
                    self._with_gateway, session_id, spec, artifacts_dir
                )
            except Exception as exc:
                logger.exception(
                    "setting up the gateway for Session %s failed", session_id
                )
                self._gateway.revoke(session_id)
                if self._broker is not None:
                    await self._broker.close(session_id)
                await asyncio.to_thread(
                    self._finish_in_transaction,
                    step.id,
                    session_id,
                    _failed_result(
                        f"gateway set-up failed: {type(exc).__name__}: {exc}"
                    ),
                    outcome_path,
                )
                return
        sessions.create_task(
            self._session(step.id, session_id, spec, artifacts_dir, outcome_path)
        )

    async def _with_broker(self, session_id: int, spec: SessionSpec) -> SessionSpec:
        """Open the Session's broker socket and name it in the env, if enabled.

        A socket that cannot be opened is logged and the Session starts without it.
        """
        if self._broker is None:
            return spec
        try:
            path = await self._broker.open(session_id)
        except Exception:
            logger.exception(
                "opening the broker socket of Session %s failed", session_id
            )
            return spec
        return replace(spec, env=spec.env | {"ROBOT_BROKER_SOCKET": str(path)})

    def _with_gateway(
        self, session_id: int, spec: SessionSpec, artifacts_dir: Path
    ) -> SessionSpec:
        """Give pi the gateway's address and the Session's token, and no other login.

        pi gets its own agent directory, which has no `auth.json`, so the owner's
        login is out of reach, and a `models.json` that points `anthropic` at the
        gateway with the token as its key. Raises when the directory cannot be made.
        """
        assert self._gateway is not None  # noqa: S101 (only called with a gateway)
        token = self._gateway.issue(session_id)
        agent_dir = artifacts_dir / "pi-agent"
        agent_dir.mkdir(mode=0o700)
        models = {
            "providers": {
                "anthropic": {
                    "baseUrl": f"http://127.0.0.1:{self._services.config.gateway_port}",
                    "apiKey": "$ROBOT_MODEL_TOKEN",
                }
            }
        }
        fd = os.open(
            agent_dir / "models.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
        )
        with os.fdopen(fd, "w") as f:
            json.dump(models, f)
        return replace(
            spec,
            env=spec.env
            | {
                "PI_CODING_AGENT_DIR": str(agent_dir),
                "ROBOT_MODEL_TOKEN": token,
                "ANTHROPIC_API_KEY": token,
                "ANTHROPIC_OAUTH_TOKEN": token,
            },
        )

    def _record_start(
        self, step_id: int, workdir: Path
    ) -> tuple[int, SessionSpec, Path, Path] | None:
        """Record the Session's start if the Step is still startable.

        Return the Session id, its spec, artifacts directory and outcome path,
        or None when the Step is no longer startable, or the app's `spec`
        raised, which fails the Step.
        """
        with self._services.transaction() as db:
            step = db.get_one(StepRow, step_id)
            if not self._still_startable(db, step):
                return None
            ctx = self._context(step)
            run_id = uuid4().hex
            artifacts_dir = (
                self._services.config.runtime_dir / "artifacts" / "sessions" / run_id
            )
            artifacts_dir.mkdir(parents=True)
            outcome_path = artifacts_dir / "outcome.json"
            try:
                spec = self._apps[step.app].spec(db, step, workdir, outcome_path)
            except Exception as exc:
                logger.exception("%s's spec raised on Step %s", step.app, step.id)
                self._append_unstarted_failure(
                    db, step, f"session spec raised {type(exc).__name__}: {exc}"
                )
                return None
            session_id = append(
                db, SessionStarted(step_id=step.id, run_id=run_id), ctx
            ).id
            append(db, StepActivated(step_id=step.id), ctx)
        spec = replace(
            spec,
            env=spec.env
            | {
                "ROBOT_OUTCOME_PATH": str(outcome_path),
                "ROBOT_TASK_ID": "" if step.task_id is None else str(step.task_id),
                "ROBOT_STEP_ID": str(step.id),
                "ROBOT_STEP_KIND": step.kind,
                "ROBOT_SESSION_ID": str(session_id),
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
            self._append_unstarted_failure(db, step, error)

    def _append_unstarted_failure(self, db: Session, step: StepRow, error: str) -> None:
        ctx = self._context(step)
        append(db, StepActivated(step_id=step.id), ctx)
        append(db, StepFailed(step_id=step.id, error=error), ctx)

    def _still_startable(self, db: Session, step: StepRow) -> bool:
        """Whether `step` is pending in an active Project, and its Task is active."""
        if step.state != "pending":
            return False
        if (
            step.project_id is not None
            and db.get_one(ProjectRow, step.project_id).state != "active"
        ):
            return False
        if step.task_id is None:
            return True
        return db.get_one(TaskRow, step.task_id).state == "active"

    async def _session(
        self,
        step_id: int,
        session_id: int,
        spec: SessionSpec,
        artifacts_dir: Path,
        outcome_path: Path,
    ) -> None:
        config = self._services.config
        try:
            result = await run_pi(
                spec,
                artifacts_dir,
                config.session_timeout_minutes * 60,
                config,
            )
        finally:
            if self._gateway is not None:
                self._gateway.revoke(session_id)
            if self._broker is not None:
                await self._broker.close(session_id)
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
        ctx = self._context(step)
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
        try:
            return self._apps[step.app].parse_outcome(db, step, data)
        except OutcomeInvalid as exc:
            return f"invalid outcome: {exc}"
        except Exception as exc:
            logger.exception("%s's parse_outcome raised on Step %s", step.app, step.id)
            return f"parse_outcome raised {type(exc).__name__}: {exc}"

    def recover(self, db: Session) -> None:
        """At startup, mark every still-running Session and its Step interrupted."""
        running = db.scalars(
            select(SessionRow)
            .where(SessionRow.state == "running")
            .order_by(SessionRow.id)
        ).all()
        for session in running:
            step = db.get_one(StepRow, session.step_id)
            ctx = self._context(step)
            append(db, SessionInterrupted(session_id=session.id), ctx)
            append(db, StepInterrupted(step_id=step.id), ctx)

    def _context(self, step: StepRow) -> FactContext:
        return FactContext(
            principal=WORK_PRINCIPAL,
            app=step.app,
            project_id=step.project_id,
            task_id=step.task_id,
            step_id=step.id,
        )
