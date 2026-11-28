import asyncio
import json
import threading
from dataclasses import replace

import pytest
from github_support import open_pr
from session_support import facts_of
from sqlalchemy import event, select
from work_support import MANAGER, add_tasks, append_fact, create_project, start_step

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
    TaskPrRecorded,
    TaskRow,
)
from core.work.sessions.harness import HarnessResult

REPO = "robbie-sp/robot"


def begin(db, step_id):
    """Start a Session on a Step as the runner does; return the Session id."""
    step = db.get_one(StepRow, step_id)
    row = append_fact(
        db, SessionStarted(step_id=step_id), step.project_id, step.task_id, step_id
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
            TaskRow.project_id == project_id, TaskRow.task_type == "build"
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
            SessionStarted(step_id=step_id),
            StepActivated(step_id=step_id),
            SessionFailed(
                session_id=session.id, error=error, tokens=None, cost_usd=None
            ),
            StepFailed(step_id=step_id, error=error),
        ]
    runtime = runner_env.services.config.runtime_dir
    assert (runtime / "worktrees" / f"project-{project_id}" / "README.md").exists()


async def test_run_session_opens_and_records_pr(runner_env, fake_github):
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
                    "commit": True,
                    "push": True,
                    "open_pr": True,
                    "comment": "<!-- robot-agent --> opened",
                    "outcome": {"status": "done", "summary": "s", "pr_number": "$PR"},
                }
            ],
        }
    )

    await runner_env.run_until(lambda db: db.get_one(StepRow, step_id).state == "done")

    with runner_env.services.transaction() as db:
        task = db.get_one(TaskRow, task_id)
        session = db.scalars(
            select(SessionRow).where(SessionRow.step_id == step_id)
        ).one()
        assert task.pr_number == 1
        assert task.pr_url == f"https://github.com/{REPO}/pull/1"
        assert session.state == "ended"
        assert session.tokens == 1234
        assert session.cost_usd == 0.5
        assert db.get_one(StepRow, step_id).result == {
            "status": "done",
            "summary": "s",
            "question": None,
            "error": None,
            "pr_number": 1,
        }
        assert TaskPrRecorded(
            task_id=task_id, pr_number=1, pr_url=task.pr_url
        ) in facts_of(db, "TaskPrRecorded")
    pr = fake_github.pr(REPO, 1)
    assert pr["head"] == task.branch
    assert [c["body"] for c in pr["comments"]] == ["<!-- robot-agent --> opened"]
    artifacts = (
        runner_env.services.config.runtime_dir
        / "artifacts"
        / "sessions"
        / str(session.id)
    )
    started = json.loads((artifacts / "events.jsonl").read_bytes().split(b"\n")[0])
    assert started["dev_env"] == {
        "DEV_OUTCOME_PATH": str(artifacts / "outcome.json"),
        "DEV_TASK_ID": str(task_id),
        "DEV_STEP_ID": str(step_id),
        "DEV_STEP_KIND": "execute",
        "DEV_SESSION_ID": str(session.id),
    }
    worktree = runner_env.services.config.runtime_dir / "worktrees" / str(task_id)
    assert started["cwd"] == str(worktree)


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


@pytest.mark.parametrize(
    ("outcome", "result_changes", "error"),
    [
        (None, {}, "no outcome written to {path}"),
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


def test_failed_outcome_ends_session_and_fails_step(runner_env):
    step_id, session_id = project_step(runner_env)
    outcome = {"status": "failed", "summary": "s", "error": "check failed"}

    finish(runner_env, step_id, session_id, outcome)

    with runner_env.services.transaction() as db:
        assert facts_of(db, "SessionEnded", "SessionFailed", "StepFailed") == [
            SessionEnded(
                session_id=session_id,
                outcome={**outcome, "question": None, "pr_number": None},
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
        "pr_number": None,
    }
    with runner_env.services.transaction() as db:
        assert facts_of(db, "SessionEnded", "StepDone", "StepFailed") == [
            SessionEnded(
                session_id=session_id, outcome=expected, tokens=100, cost_usd=0.25
            ),
            StepDone(step_id=step_id, result=expected),
        ]
        assert db.get_one(SessionRow, session_id).state == "ended"


def test_pr_number_verified_and_recorded(runner_env, fake_github):
    tool = runner_env.services.github
    step_id, session_id, task_id = task_step(runner_env)
    with runner_env.services.transaction() as db:
        branch = db.get_one(TaskRow, task_id).branch
        project_id = db.get_one(TaskRow, task_id).project_id
    number = open_pr(
        fake_github, tool, REPO, runner_env.tmp_path / "wt", branch, {"a.txt": "a"}
    )
    done = {"status": "done", "summary": "s", "pr_number": number}

    finish(runner_env, step_id, session_id, done)

    url = f"https://github.com/{REPO}/pull/{number}"
    with runner_env.services.transaction() as db:
        assert facts_of(db, "TaskPrRecorded") == [
            TaskPrRecorded(task_id=task_id, pr_number=number, pr_url=url)
        ]
        assert db.get_one(StepRow, step_id).state == "done"
        assert db.get_one(TaskRow, task_id).pr_number == number
        # A later Step pushing to the same PR records nothing new.
        again = start_step(
            db, runner_env.services.router, project_id, task_id, kind="execute"
        )
        again_session = begin(db, again)
    finish(runner_env, again, again_session, done)
    with runner_env.services.transaction() as db:
        assert len(facts_of(db, "TaskPrRecorded")) == 1
        assert db.get_one(StepRow, again).state == "done"

    other = open_pr(
        fake_github, tool, REPO, runner_env.tmp_path / "wt2", "other", {"b.txt": "b"}
    )
    for reported in (other, 99):
        with runner_env.services.transaction() as db:
            wrong = start_step(
                db, runner_env.services.router, project_id, task_id, kind="execute"
            )
            wrong_session = begin(db, wrong)
        finish(
            runner_env,
            wrong,
            wrong_session,
            {"status": "done", "summary": "s", "pr_number": reported},
        )
        with runner_env.services.transaction() as db:
            step_failed = facts_of(db, "StepFailed")[-1]
            assert isinstance(step_failed, StepFailed)
            assert step_failed.step_id == wrong
            assert step_failed.error.startswith(
                f"PR #{reported} not found on branch {branch}"
            )
            assert db.get_one(SessionRow, wrong_session).state == "ended"
            assert len(facts_of(db, "TaskPrRecorded")) == 1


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
    prepare = runner._prepare_workdir

    def abandon_then_prepare(project, task):
        with services.transaction() as db:
            services.router.submit(
                db, ProjectAbandonRequested(project_id=project_id, reason="x"), MANAGER
            )
        return prepare(project, task)

    runner_env.monkeypatch.setattr(runner, "_prepare_workdir", abandon_then_prepare)

    async with asyncio.TaskGroup() as sessions:
        await runner._start(sessions, step)

    with services.transaction() as db:
        assert facts_of(db, "SessionStarted", "StepActivated") == []
        assert db.get_one(StepRow, step_id).state == "pending"


async def test_workdir_failure_fails_step_not_runner(runner_env):
    services = runner_env.services
    with services.transaction() as db:
        broken = create_project(db, services.router, slug="broken", repo="nobody/gone")
        broken_step = start_step(db, services.router, broken)
        healthy = create_project(db, services.router, slug="healthy")
        healthy_step = start_step(db, services.router, healthy)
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
        assert len(failures) == 1
        assert failures[0].error.startswith("workdir preparation failed: ")
        assert "nobody/gone" in failures[0].error
        assert facts_of(db, "StepActivated")[0] == StepActivated(step_id=broken_step)
        sessions = db.scalars(select(SessionRow)).all()
        assert [session.step_id for session in sessions] == [healthy_step]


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
