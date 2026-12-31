import asyncio
import json
import sys
import threading
from dataclasses import replace
from uuid import uuid4

import pytest
from race_support import Interloper
from session_support import EchoApp, facts_of, subscriber_runner
from sqlalchemy import event, select
from work_support import (
    MANAGER,
    add_tasks,
    append_fact,
    create_project,
    create_projectless_task,
    start_step,
)

from core.history import FactRow
from core.route import RequestRow
from core.work import (
    ProjectAbandonRequested,
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionRow,
    SessionStarted,
    StepActivated,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepRow,
    TaskAbandonRequested,
    TaskRow,
)
from core.work.sessions.harness import HarnessResult
from core.work.sessions.runner import SessionRunner


def begin(db, step_id):
    """Start a Session on a Step as the runner does; return the Session id."""
    step = db.get_one(StepRow, step_id)
    row = append_fact(
        db,
        SessionStarted(step_id=step_id, run_id=uuid4().hex),
        step.project_id,
        step.task_id,
        step_id,
    )
    append_fact(
        db, StepActivated(step_id=step_id), step.project_id, step.task_id, step_id
    )
    return row.id


def settled(**changes):
    result = HarnessResult(
        settled=True,
        aborted=False,
        timed_out=False,
        exit_code=0,
        tokens=100,
        cost_usd=0.25,
        error=None,
        model_error=None,
    )
    return replace(result, **changes)


def finish(env, step_id, session_id, outcome, result=None):
    """Write `outcome` (raw if str or bytes, else JSON) and run `finish` on it."""
    outcome_path = env.tmp_path / f"outcome-{session_id}.json"
    if isinstance(outcome, bytes):
        outcome_path.write_bytes(outcome)
    elif outcome is not None:
        text = outcome if isinstance(outcome, str) else json.dumps(outcome)
        outcome_path.write_text(text)
    with env.services.transaction() as db:
        env.runner.finish(
            db,
            db.get_one(StepRow, step_id),
            session_id,
            result or settled(),
            outcome_path,
        )
    return outcome_path


def add_task(db, router, project_id):
    """Add one build Task, approving the plan change held at its gate."""
    add_tasks(db, router, project_id, "One")
    held = db.scalars(select(RequestRow.id).where(RequestRow.state == "held")).one()
    router.approve(db, held)
    return db.scalars(
        select(TaskRow.id).where(
            TaskRow.project_id == project_id, TaskRow.closing.is_(False)
        )
    ).one()


def project_step(env, slug="attended"):
    with env.services.transaction() as db:
        project_id = create_project(db, env.services.router, slug=slug)
        step_id = start_step(db, env.services.router, project_id)
        session_id = begin(db, step_id)
    return step_id, session_id


def task_step(env):
    """A Task execute Step with a running Session; returns (step, session, task)."""
    router = env.services.router
    with env.services.transaction() as db:
        project_id = create_project(db, router)
        task_id = add_task(db, router, project_id)
        step_id = start_step(db, router, project_id, task_id=task_id, kind="execute")
        session_id = begin(db, step_id)
    return step_id, session_id, task_id


async def test_exit_without_settled_fails_step(tmp_path, runner_env):
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
    runner_env.scenario({"project-plan": [{"behaviour": "crash"}]})

    await runner_env.run_until(
        lambda db: db.get_one(StepRow, step_id).state == "failed"
    )

    error = "pi exited with code 1 before agent_settled"
    with runner_env.services.transaction() as db:
        session = db.scalars(
            select(SessionRow).where(SessionRow.step_id == step_id)
        ).one()
        assert session.state == "failed"
        assert session.error == error
        assert facts_of(
            db, "SessionStarted", "StepActivated", "SessionFailed", "StepFailed"
        ) == [
            SessionStarted(step_id=step_id, run_id=session.run_id),
            StepActivated(step_id=step_id),
            SessionFailed(
                session_id=session.id, error=error, tokens=None, cost_usd=None
            ),
            StepFailed(step_id=step_id, error=error),
        ]
    runtime = runner_env.services.config.runtime_dir
    assert (runtime / "workdirs" / str(step_id)).is_dir()


async def test_run_session_ends_the_step_done(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        project_id = create_project(db, router)
        task_id = add_task(db, router, project_id)
        step_id = start_step(db, router, project_id, task_id=task_id, kind="execute")
    runner_env.scenario(
        {
            "execute": [
                {
                    "edits": {"src/one.txt": "one\n"},
                    "outcome": {"status": "done", "summary": "s"},
                }
            ],
        }
    )

    await runner_env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with runner_env.services.transaction() as db:
        session = db.scalars(
            select(SessionRow).where(SessionRow.step_id == step_id)
        ).one()
        assert session.state == "ended"
        assert session.tokens == 1234
        assert session.cost_usd == 0.5
        assert db.get_one(StepRow, step_id).result == {
            "status": "done",
            "summary": "s",
            "question": None,
            "error": None,
        }
    artifacts = (
        runner_env.services.config.runtime_dir
        / "artifacts"
        / "sessions"
        / session.run_id
    )
    started = json.loads((artifacts / "events.jsonl").read_bytes().split(b"\n")[0])
    assert started["robot_env"] == {
        "ROBOT_OUTCOME_PATH": str(artifacts / "outcome.json"),
        "ROBOT_TASK_ID": str(task_id),
        "ROBOT_STEP_ID": str(step_id),
        "ROBOT_STEP_KIND": "execute",
        "ROBOT_SESSION_ID": str(session.id),
    }
    workdir = runner_env.services.config.runtime_dir / "workdirs" / str(step_id)
    assert started["cwd"] == str(workdir)
    assert (workdir / "src" / "one.txt").read_text() == "one\n"


def test_invalid_outcome_fails_step(runner_env):
    step_id, session_id = project_step(runner_env)

    finish(runner_env, step_id, session_id, {"status": "maybe", "summary": "s"})

    with runner_env.services.transaction() as db:
        (session_failed, step_failed) = facts_of(db, "SessionFailed", "StepFailed")
        assert isinstance(session_failed, SessionFailed)
        assert session_failed.error.startswith("invalid outcome:")
        assert session_failed.tokens == 100
        assert session_failed.cost_usd == 0.25
        assert step_failed == StepFailed(step_id=step_id, error=session_failed.error)
        assert facts_of(db, "SessionEnded", "StepDone") == []


def test_an_outcome_naming_a_task_by_number_alone_fails_step(runner_env):
    step_id, session_id = project_step(runner_env)
    outcome = {"status": "done", "summary": "Task 2 is left alone"}

    finish(runner_env, step_id, session_id, outcome)

    with runner_env.services.transaction() as db:
        (session_failed, step_failed) = facts_of(db, "SessionFailed", "StepFailed")
        assert isinstance(session_failed, SessionFailed)
        assert session_failed.error.startswith(
            "invalid outcome: summary names a Task by number alone"
        )
        assert step_failed == StepFailed(step_id=step_id, error=session_failed.error)


@pytest.mark.parametrize(
    ("outcome", "result_changes", "error"),
    [
        (None, {}, "no outcome written to {path}"),
        (
            None,
            {"model_error": "429 rate limit"},
            "model call failed: 429 rate limit; no outcome written to {path}",
        ),
        ("{not json", {}, "outcome is not valid JSON: "),
        (b'{"status": "\xff"}', {}, "outcome is not valid JSON: "),
        (
            {"status": "done", "summary": "s"},
            {"settled": False, "exit_code": 1, "error": "pi exited"},
            "pi exited",
        ),
        (
            {"status": "done", "summary": "s"},
            {"timed_out": True, "error": "timed out after 60s"},
            "timed out after 60s",
        ),
    ],
)
def test_failed_session_fails_step(runner_env, outcome, result_changes, error):
    step_id, session_id = project_step(runner_env)

    path = finish(runner_env, step_id, session_id, outcome, settled(**result_changes))

    with runner_env.services.transaction() as db:
        (session_failed, step_failed) = facts_of(db, "SessionFailed", "StepFailed")
        assert isinstance(session_failed, SessionFailed)
        assert session_failed.error.startswith(error.format(path=path))
        assert step_failed == StepFailed(step_id=step_id, error=session_failed.error)
        assert db.get_one(SessionRow, session_id).state == "failed"


def test_an_outcome_written_before_a_model_error_still_counts(runner_env):
    step_id, session_id = project_step(runner_env)
    outcome = {"status": "done", "summary": "s"}

    finish(
        runner_env, step_id, session_id, outcome, settled(model_error="429 rate limit")
    )

    with runner_env.services.transaction() as db:
        assert db.get_one(StepRow, step_id).state == "done"


def test_failed_outcome_ends_session_and_fails_step(runner_env):
    step_id, session_id = project_step(runner_env)
    outcome = {"status": "failed", "summary": "s", "error": "check failed"}

    finish(runner_env, step_id, session_id, outcome)

    with runner_env.services.transaction() as db:
        assert facts_of(db, "SessionEnded", "SessionFailed", "StepFailed") == [
            SessionEnded(
                session_id=session_id,
                outcome={**outcome, "question": None},
                tokens=100,
                cost_usd=0.25,
            ),
            StepFailed(step_id=step_id, error="check failed"),
        ]


def test_done_outcome_ends_session_and_step(runner_env):
    step_id, session_id = project_step(runner_env)

    finish(runner_env, step_id, session_id, {"status": "done", "summary": "s"})

    expected = {
        "status": "done",
        "summary": "s",
        "question": None,
        "error": None,
    }
    with runner_env.services.transaction() as db:
        assert facts_of(db, "SessionEnded", "StepDone", "StepFailed") == [
            SessionEnded(
                session_id=session_id, outcome=expected, tokens=100, cost_usd=0.25
            ),
            StepDone(step_id=step_id, result=expected),
        ]
        assert db.get_one(SessionRow, session_id).state == "ended"


def test_runner_respects_limits(runner_env):
    router = runner_env.services.router
    runner = runner_env.runner
    assert runner_env.services.config.max_sessions == 2
    with runner_env.services.transaction() as db:
        a = create_project(db, router, slug="a")
        b = create_project(db, router, slug="b")
        c = create_project(db, router, slug="c")
        a1 = start_step(db, router, a)
        b1 = start_step(db, router, b)
        c1 = start_step(db, router, c)
        a2 = start_step(db, router, a)
        assert a2 > c1
        assert [step.id for step in runner.startable(db)] == [a1, b1]

        begin(db, a1)
        assert [step.id for step in runner.startable(db)] == [b1]

        router.submit(db, ProjectAbandonRequested(project_id=b, reason="x"), MANAGER)
        assert [step.id for step in runner.startable(db)] == [c1]

        begin(db, c1)
        assert runner.startable(db) == []


def test_recover_marks_interrupted(runner_env):
    running_step, running_session = project_step(runner_env, slug="running")
    ended_step, ended_session = project_step(runner_env, slug="ended")
    finish(runner_env, ended_step, ended_session, {"status": "done", "summary": "s"})

    with runner_env.services.transaction() as db:
        runner_env.runner.recover(db)

    with runner_env.services.transaction() as db:
        assert facts_of(db, "SessionInterrupted", "StepInterrupted") == [
            SessionInterrupted(session_id=running_session),
            StepInterrupted(step_id=running_step),
        ]
        assert db.get_one(SessionRow, running_session).state == "interrupted"
        assert db.get_one(StepRow, running_step).state == "interrupted"
        assert db.get_one(SessionRow, ended_session).state == "ended"


def test_abandoned_task_step_not_startable(runner_env):
    router = runner_env.services.router
    with runner_env.services.transaction() as db:
        project_id = create_project(db, router)
        task_id = add_task(db, router, project_id)
        step_id = start_step(db, router, project_id, task_id=task_id, kind="execute")
        assert db.get_one(TaskRow, task_id).state == "active"
        assert [step.id for step in runner_env.runner.startable(db)] == [step_id]

        router.submit(db, TaskAbandonRequested(task_id=task_id, reason="x"), MANAGER)

        assert db.get_one(TaskRow, task_id).state == "abandoned"
        assert db.get_one(StepRow, step_id).state == "pending"
        assert runner_env.runner.startable(db) == []


async def test_project_abandoned_before_activation_gets_no_session(runner_env):
    services = runner_env.services
    runner = runner_env.runner
    with services.transaction() as db:
        project_id = create_project(db, services.router)
        step_id = start_step(db, services.router, project_id)
        (step,) = runner.startable(db)
    prepare = runner_env.app.prepare_workdir

    def abandon_then_prepare(services, step_id):
        with services.transaction() as db:
            services.router.submit(
                db, ProjectAbandonRequested(project_id=project_id, reason="x"), MANAGER
            )
        return prepare(services, step_id)

    runner_env.monkeypatch.setattr(
        runner_env.app, "prepare_workdir", abandon_then_prepare
    )

    async with asyncio.TaskGroup() as sessions:
        await runner._start(sessions, step)

    with services.transaction() as db:
        assert facts_of(db, "SessionStarted", "StepActivated") == []
        assert db.get_one(StepRow, step_id).state == "pending"


async def test_workdir_failure_fails_the_step(runner_env):
    services = runner_env.services
    with services.transaction() as db:
        broken = create_project(db, services.router, slug="broken")
        broken_step = start_step(db, services.router, broken)
        healthy = create_project(db, services.router, slug="healthy")
        healthy_step = start_step(db, services.router, healthy)
    runner_env.app.failing_steps.add(broken_step)
    runner_env.scenario({"project-plan": [{"behaviour": "crash"}]})

    await runner_env.run_until(
        lambda db: (
            db.get_one(StepRow, healthy_step).state == "failed"
            and db.get_one(StepRow, broken_step).state == "failed"
        )
    )

    with services.transaction() as db:
        failures = [
            fact
            for fact in facts_of(db, "StepFailed")
            if isinstance(fact, StepFailed) and fact.step_id == broken_step
        ]
        assert failures == [
            StepFailed(
                step_id=broken_step,
                error=f"workdir preparation failed: no workdir for step {broken_step}",
            )
        ]
        assert facts_of(db, "StepActivated")[0] == StepActivated(step_id=broken_step)
        sessions = db.scalars(select(SessionRow)).all()
        assert [session.step_id for session in sessions] == [healthy_step]


async def test_setup_runs_in_the_workdir_before_the_session(runner_env):
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
    runner_env.app.setup = [
        sys.executable,
        "-c",
        "import pathlib; pathlib.Path('installed').write_text('yes')",
    ]
    runner_env.scenario({"project-plan": [{"behaviour": "normal"}]})

    await runner_env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    workdir = runner_env.services.config.runtime_dir / "workdirs" / str(step_id)
    assert (workdir / "installed").read_text() == "yes"


async def test_a_failing_setup_fails_the_step_and_pi_never_starts(runner_env):
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
    runner_env.app.setup = [
        sys.executable,
        "-c",
        "import sys; print('npm ERR! offline'); sys.exit(1)",
    ]
    runner_env.scenario({"project-plan": [{"behaviour": "normal"}]})

    await runner_env.run_until(
        lambda db: db.get_one(StepRow, step_id).state == "failed"
    )

    with runner_env.services.transaction() as db:
        session = db.scalars(
            select(SessionRow).where(SessionRow.step_id == step_id)
        ).one()
        (failed,) = facts_of(db, "StepFailed")
    assert isinstance(failed, StepFailed)
    assert failed.error.startswith("setup failed: setup `")
    assert "exited with code 1" in failed.error
    assert "npm ERR! offline" in failed.error
    assert session.error == failed.error
    artifacts = (
        runner_env.services.config.runtime_dir
        / "artifacts"
        / "sessions"
        / session.run_id
    )
    assert (artifacts / "setup.log").is_file()
    assert not (artifacts / "events.jsonl").exists()


async def test_reused_session_id_starts(runner_env):
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
        next_fact_id = db.scalars(
            select(FactRow.id).order_by(FactRow.id.desc())
        ).first()
    sessions_dir = runner_env.services.config.runtime_dir / "artifacts" / "sessions"
    (sessions_dir / str(next_fact_id + 1)).mkdir(parents=True)
    runner_env.scenario({"project-plan": [{"behaviour": "normal"}]})

    await runner_env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")


def test_env_names_are_robot(runner_env):
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
    workdir = runner_env.app.prepare_workdir(runner_env.services, step_id)

    started = runner_env.runner._record_start(step_id, workdir)

    assert started is not None
    session_id, spec, artifacts_dir, _ = started
    assert spec.env == {
        "ECHO_APP": "1",
        "ROBOT_OUTCOME_PATH": str(artifacts_dir / "outcome.json"),
        "ROBOT_TASK_ID": "",
        "ROBOT_STEP_ID": str(step_id),
        "ROBOT_STEP_KIND": "plan",
        "ROBOT_SESSION_ID": str(session_id),
    }
    assert not [name for name in spec.env if name.startswith("DEV_")]


async def test_runner_keeps_database_work_off_the_event_loop(runner_env):
    """Waiting for SQLite's write lock must never block the event loop."""
    with runner_env.services.transaction() as db:
        project_id = create_project(db, runner_env.services.router)
        step_id = start_step(db, runner_env.services.router, project_id)
    runner_env.scenario({"project-plan": [{"behaviour": "crash"}]})
    loop_thread = threading.get_ident()
    checkouts = []
    event.listen(
        runner_env.services.engine,
        "checkout",
        lambda *_: checkouts.append(threading.get_ident()),
    )

    def step_failed():
        with runner_env.services.transaction() as db:
            return db.get_one(StepRow, step_id).state == "failed"

    task = asyncio.create_task(runner_env.runner.run())
    try:
        async with asyncio.timeout(20):
            while not await asyncio.to_thread(step_failed):  # noqa: ASYNC110
                await asyncio.sleep(0.05)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert checkouts
    assert loop_thread not in checkouts


async def test_projectless_task_runs_a_step(echo_runner_env):
    env = echo_runner_env
    with env.services.transaction() as db:
        task_id = create_projectless_task(db, env.services.router)
        step_id = start_step(db, env.services.router, None, task_id, kind="work")
    env.scenario({"work": [{"behaviour": "normal"}]})

    await env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with env.services.transaction() as db:
        (started,) = db.scalars(
            select(FactRow).where(FactRow.type == "SessionStarted")
        ).all()
        assert (started.app, started.project_id, started.task_id) == (
            "echo",
            None,
            task_id,
        )
        (ended,) = facts_of(db, "SessionEnded")
        assert isinstance(ended, SessionEnded)
        assert ended.outcome["status"] == "done"
        assert db.get_one(SessionRow, started.id).state == "ended"
        assert db.get_one(StepRow, step_id).app == "echo"
        assert db.get_one(TaskRow, task_id).state == "active"


def test_one_active_step_per_projectless_task(echo_runner_env):
    env = echo_runner_env
    router = env.services.router
    with env.services.transaction() as db:
        first = create_projectless_task(db, router, "First")
        second = create_projectless_task(db, router, "Second")
        a1 = start_step(db, router, None, first, kind="work")
        a2 = start_step(db, router, None, first, kind="work")
        b1 = start_step(db, router, None, second, kind="work")
        assert [step.id for step in env.runner.startable(db)] == [a1, b1]

        begin(db, a1)
        assert [step.id for step in env.runner.startable(db)] == [b1]

        append_fact(db, StepDone(step_id=a1, result={}), None, first, a1)
        assert [step.id for step in env.runner.startable(db)] == [a2, b1]


class StartsStepsWhenAsked:
    """Starts another Step of `project_id` on its first `StepDone`, once released."""

    name = "starts-steps"

    def __init__(self, router, project_id):
        self.router = router
        self.project_id = project_id
        self.released = threading.Event()

    def handle(self, db, fact):
        if fact.type == "StepDone" and fact.project_id == self.project_id:
            self.released.wait(10)
            if len(facts_of(db, "StepDone")) == 1:
                start_step(db, self.router, self.project_id)


async def test_a_slot_waits_for_the_next_step_of_the_project_that_freed_it(runner_env):
    """A lower-ranked Project does not take the slot before the reaction is in."""
    env = runner_env
    env.services.config.max_sessions = 1
    router = env.services.router
    with env.services.transaction() as db:
        top, low = (create_project(db, router, slug=s) for s in ("top", "low"))
        start_step(db, router, top)
        start_step(db, router, low)
    env.scenario({"project-plan": [{"behaviour": "normal"}] * 3})
    reacting = StartsStepsWhenAsked(router, top)
    subscribers = subscriber_runner(env.services, reacting)
    runner = SessionRunner(env.services, {"development": env.app}, subscribers)

    def done():
        with env.services.transaction() as db:
            return len(facts_of(db, "StepDone"))

    tasks = [asyncio.create_task(loop) for loop in (runner.run(), subscribers.run())]
    try:
        async with asyncio.timeout(20):
            while await asyncio.to_thread(done) < 1:  # noqa: ASYNC110
                await asyncio.sleep(0.05)
            await asyncio.sleep(0.3)
            reacting.released.set()
            while await asyncio.to_thread(done) < 3:  # noqa: ASYNC110
                await asyncio.sleep(0.05)
    finally:
        reacting.released.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    assert await asyncio.to_thread(session_order, env) == [top, top, low]


def session_order(env):
    """The Projects of the Sessions started, in the order they started."""
    with env.services.transaction() as db:
        facts = select(FactRow).where(FactRow.type == "SessionStarted")
        return [fact.project_id for fact in db.scalars(facts.order_by(FactRow.id))]


def test_a_step_that_ends_while_the_runner_looks_frees_no_slot_yet(runner_env):
    """The check of the subscribers and the choice of Steps read one state."""
    env = runner_env
    env.services.config.max_sessions = 1
    router = env.services.router
    with env.services.transaction() as db:
        top, low = (create_project(db, router, slug=s) for s in ("top", "low"))
        running = start_step(db, router, top)
        start_step(db, router, low)
        append_fact(db, StepActivated(step_id=running), top, step_id=running)
    looked = env.runner._subscribers.caught_up

    def then_the_step_ends(db):
        answer = looked(db)
        with env.services.transaction() as other:
            done = StepDone(step_id=running, result={})
            append_fact(other, done, top, step_id=running)
        return answer

    env.monkeypatch.setattr(env.runner._subscribers, "caught_up", then_the_step_ends)

    assert env.runner._startable_in_transaction() == []


async def test_a_higher_step_readied_while_a_workdir_is_prepared_goes_first(
    runner_env,
):
    env = runner_env
    router = env.services.router
    with env.services.transaction() as db:
        top, b, c = (create_project(db, router, slug=s) for s in ("top", "b", "c"))
        start_step(db, router, b)
        start_step(db, router, c)
    env.scenario({"project-plan": [{"behaviour": "normal"}] * 3})
    prepare_workdir, readied = env.app.prepare_workdir, []

    def ready_top_then_prepare(services, step_id):
        if not readied:
            with services.transaction() as db:
                readied.append(start_step(db, router, top))
        return prepare_workdir(services, step_id)

    env.monkeypatch.setattr(env.app, "prepare_workdir", ready_top_then_prepare)

    await env.run_until(lambda db: len(facts_of(db, "SessionStarted")) == 3)

    assert session_order(env) == [b, top, c]


class Idle:
    name = "idle"

    def handle(self, db, fact):
        pass


def test_a_step_does_not_start_while_a_subscriber_is_behind(runner_env):
    """A Fact left unhandled as the workdir was prepared may ready a higher Step."""
    env = runner_env
    with env.services.transaction() as db:
        project_id = create_project(db, env.services.router)
        step_id = start_step(db, env.services.router, project_id)
    workdir = env.app.prepare_workdir(env.services, step_id)
    behind = subscriber_runner(env.services, Idle())  # never run
    runner = SessionRunner(env.services, {"development": env.app}, behind)

    assert runner._record_start(step_id, workdir) is None


class RaisingEchoApp(EchoApp):
    """An echo app whose `raising_in` method raises a RuntimeError."""

    def __init__(self, raising_in):
        super().__init__()
        self.raising_in = raising_in

    def _maybe_raise(self, method):
        if method == self.raising_in:
            msg = f"{method} broke"
            raise RuntimeError(msg)

    def prepare_workdir(self, services, step_id):
        self._maybe_raise("prepare_workdir")
        return super().prepare_workdir(services, step_id)

    def spec(self, db, step, workdir, outcome_path):
        self._maybe_raise("spec")
        return super().spec(db, step, workdir, outcome_path)

    def parse_outcome(self, db, step, data):
        self._maybe_raise("parse_outcome")
        return super().parse_outcome(db, step, data)


@pytest.mark.parametrize("raising_in", ["prepare_workdir", "spec", "parse_outcome"])
async def test_an_app_method_raising_fails_the_step_and_the_runner_runs_on(
    echo_runner_env, raising_in, caplog
):
    env = echo_runner_env
    runner = SessionRunner(
        env.services,
        {"echo": RaisingEchoApp(raising_in)},
        subscriber_runner(env.services),
    )
    with env.services.transaction() as db:
        task_id = create_projectless_task(db, env.services.router)
        first = start_step(db, env.services.router, None, task_id, kind="work")
    env.scenario({"work": [{"behaviour": "normal"}] * 2})
    task = asyncio.create_task(runner.run())
    try:
        async with asyncio.timeout(20):
            while not await asyncio.to_thread(step_state, env, first, "failed"):
                assert not task.done()
                await asyncio.sleep(0.05)
            with env.services.transaction() as db:
                second = start_step(db, env.services.router, None, task_id, kind="work")
            while not await asyncio.to_thread(step_state, env, second, "failed"):
                assert not task.done()
                await asyncio.sleep(0.05)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    with env.services.transaction() as db:
        failed = [
            fact
            for fact in facts_of(db, "StepFailed")
            if isinstance(fact, StepFailed) and fact.step_id == first
        ]
    (step_failed,) = failed
    assert f"RuntimeError: {raising_in} broke" in step_failed.error
    assert f"{raising_in} broke" in caplog.text
    assert "Traceback" in caplog.text


def step_state(env, step_id, state):
    with env.services.transaction() as db:
        return db.get_one(StepRow, step_id).state == state


def abandon_project(env, project_id):
    with env.services.transaction() as db:
        env.services.router.submit(
            db, ProjectAbandonRequested(project_id=project_id, reason="x"), MANAGER
        )


def pending_step(env):
    with env.services.transaction() as db:
        project_id = create_project(db, env.services.router)
        step_id = start_step(db, env.services.router, project_id)
    return project_id, step_id


def test_a_start_is_not_recorded_against_a_project_abandoned_during_spec(runner_env):
    project_id, step_id = pending_step(runner_env)
    workdir = runner_env.app.prepare_workdir(runner_env.services, step_id)
    spec = runner_env.app.spec

    def abandon_then_spec(*args):
        abandon_project(runner_env, project_id)
        return spec(*args)

    runner_env.monkeypatch.setattr(runner_env.app, "spec", abandon_then_spec)

    assert runner_env.runner._record_start(step_id, workdir) is None

    with runner_env.services.transaction() as db:
        assert not facts_of(db, "SessionStarted")
        assert db.get_one(StepRow, step_id).state == "pending"
    sessions = runner_env.services.config.runtime_dir / "artifacts" / "sessions"
    assert not list(sessions.iterdir())


def test_a_raising_spec_leaves_no_artifacts_directory(runner_env):
    _, step_id = pending_step(runner_env)
    workdir = runner_env.app.prepare_workdir(runner_env.services, step_id)

    def broken(*args):
        msg = "spec broke"
        raise RuntimeError(msg)

    runner_env.monkeypatch.setattr(runner_env.app, "spec", broken)

    assert runner_env.runner._record_start(step_id, workdir) is None

    sessions = runner_env.services.config.runtime_dir / "artifacts" / "sessions"
    assert not list(sessions.iterdir())


def test_a_start_holds_no_write_lock_while_the_app_builds_its_spec(runner_env):
    _, step_id = pending_step(runner_env)
    workdir = runner_env.app.prepare_workdir(runner_env.services, step_id)
    interloper = Interloper(runner_env.services.engine)
    runner_env.monkeypatch.setattr(
        runner_env.app, "spec", interloper.wrap(runner_env.app.spec)
    )

    assert runner_env.runner._record_start(step_id, workdir) is not None
    interloper.dispose()

    assert interloper.landed is True


def test_a_start_takes_the_write_lock_to_recheck_and_record(runner_env):
    _, step_id = pending_step(runner_env)
    workdir = runner_env.app.prepare_workdir(runner_env.services, step_id)
    interloper = Interloper(runner_env.services.engine)
    runner = runner_env.runner
    runner_env.monkeypatch.setattr(
        runner, "startable", interloper.wrap(runner.startable)
    )

    assert runner._record_start(step_id, workdir) is not None
    interloper.dispose()

    assert interloper.landed is False


def test_an_unstarted_failure_is_checked_under_the_write_lock(runner_env):
    _, step_id = pending_step(runner_env)
    interloper = Interloper(runner_env.services.engine)
    runner = runner_env.runner
    runner_env.monkeypatch.setattr(
        runner, "_still_startable", interloper.wrap(runner._still_startable)
    )

    runner._fail_unstarted(step_id, "no workdir")
    interloper.dispose()

    assert interloper.landed is False
    with runner_env.services.transaction() as db:
        assert db.get_one(StepRow, step_id).state == "failed"


def test_a_session_end_is_recorded_under_the_write_lock(runner_env):
    step_id, session_id = project_step(runner_env)
    interloper = Interloper(runner_env.services.engine)
    runner = runner_env.runner
    runner_env.monkeypatch.setattr(runner, "_outcome", interloper.wrap(runner._outcome))
    outcome_path = runner_env.tmp_path / "outcome.json"
    outcome_path.write_text(json.dumps({"status": "done", "summary": "s"}))

    runner._finish_in_transaction(step_id, session_id, settled(), outcome_path)
    interloper.dispose()

    assert interloper.landed is False
    with runner_env.services.transaction() as db:
        assert db.get_one(StepRow, step_id).state == "done"
