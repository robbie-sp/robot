import pytest
from sqlalchemy import select
from work_support import (
    MANAGER,
    add_tasks,
    append_fact,
    create_project,
    start_step,
)

from core.db import transaction
from core.history import FactRow
from core.policy import seed
from core.work import (
    ProjectRow,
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
    TaskPlanAcceptRequested,
    TaskRow,
)


def test_step_start_names_branch_of_untitled_slug_after_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        (task_id,) = add_tasks(db, router, project_id, "コンソール")
        start_step(db, router, project_id, task_id=task_id, kind="plan")
        assert db.get_one(TaskRow, task_id).branch == f"dev/attended/1-task-{task_id}"


def test_step_start_activates_ready_task_with_branch(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        (task_id,) = add_tasks(db, router, project_id, "Session console")
        task = db.get_one(TaskRow, task_id)
        assert (task.state, task.position, task.branch) == ("ready", 1, None)
        step_id = start_step(
            db, router, project_id, task_id=task_id, kind="plan", feedback="more"
        )
        step = db.get_one(StepRow, step_id)
        assert (step.project_id, step.task_id, step.kind, step.state) == (
            project_id,
            task_id,
            "plan",
            "pending",
        )
        assert step.input == {"feedback": "more"}
        assert step.result is None
        assert (task.state, task.branch) == (
            "active",
            "dev/attended/1-session-console",
        )
        created = db.scalars(
            select(FactRow)
            .where(FactRow.type == "StepCreated")
            .order_by(FactRow.id.desc())
            .limit(1)
        ).one()
        assert (created.project_id, created.task_id, created.step_id) == (
            project_id,
            task_id,
            step_id,
        )
        assert db.get_one(FactRow, step_id).type == "StepStartRequested"


def test_step_start_on_active_task_keeps_branch(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        start_step(db, router, project_id, task_id=task_id, kind="execute")
        activations = db.scalars(
            select(FactRow).where(FactRow.type == "TaskActivated")
        ).all()
        assert len(activations) == 1


def test_project_step_has_no_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = start_step(db, router, project_id)
        step = db.get_one(StepRow, step_id)
        assert (step.task_id, step.kind, step.state) == (None, "plan", "pending")
        assert not db.scalars(
            select(FactRow).where(FactRow.type == "TaskActivated")
        ).all()


def test_step_start_rejects_task_of_another_project(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        other_id = create_project(db, router, slug="other")
        (task_id,) = add_tasks(db, router, other_id, "Foreign")
        with pytest.raises(ValueError, match="is not a task of project"):
            start_step(db, router, project_id, task_id=task_id)


def test_step_states_follow_facts(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = start_step(db, router, project_id)
        append_fact(db, StepActivated(step_id=step_id), project_id, step_id=step_id)
        assert db.get_one(StepRow, step_id).state == "active"
        append_fact(
            db,
            StepDone(step_id=step_id, result={"status": "ok"}),
            project_id,
            step_id=step_id,
        )
        step = db.get_one(StepRow, step_id)
        assert (step.state, step.result) == ("done", {"status": "ok"})
        failed = start_step(db, router, project_id)
        append_fact(db, StepFailed(step_id=failed, error="x"), project_id)
        assert db.get_one(StepRow, failed).state == "failed"
        interrupted = start_step(db, router, project_id)
        append_fact(db, StepInterrupted(step_id=interrupted), project_id)
        assert db.get_one(StepRow, interrupted).state == "interrupted"


def test_held_gate_marks_step_held_and_approve_done(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        seed(db, "development", {"accept_task_plan": "always_ask"})
        step_id = start_step(db, router, project_id, task_id=task_id)
        append_fact(
            db,
            StepDone(step_id=step_id, result={}),
            project_id,
            task_id=task_id,
            step_id=step_id,
        )
        assert db.get_one(StepRow, step_id).state == "done"
        context = MANAGER.model_copy(
            update={"project_id": project_id, "task_id": task_id, "step_id": step_id}
        )
        outcome = router.submit(
            db,
            TaskPlanAcceptRequested(
                task_id=task_id,
                step_id=step_id,
                commit_sha="abc123",
                section_md="# plan",
                summary="s",
            ),
            context,
        )
        assert outcome == "held"
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld")).one()
        assert (held.step_id, held.task_id) == (step_id, task_id)
        assert db.get_one(StepRow, step_id).state == "held"
        router.approve(db, held.request_id)
        assert db.get_one(StepRow, step_id).state == "done"


@pytest.mark.parametrize("decision", ["decline", "withdraw"])
def test_declined_or_withdrawn_gate_marks_step_done(engine, router, decision):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        seed(db, "development", {"accept_task_plan": "always_ask"})
        step_id = start_step(db, router, project_id, task_id=task_id)
        router.submit(
            db,
            TaskPlanAcceptRequested(
                task_id=task_id,
                step_id=step_id,
                commit_sha="abc123",
                section_md="# plan",
                summary="s",
            ),
            MANAGER.model_copy(update={"step_id": step_id}),
        )
        request_id = db.scalars(
            select(FactRow.request_id).where(FactRow.type == "RequestHeld")
        ).one()
        assert db.get_one(StepRow, step_id).state == "held"
        if decision == "decline":
            router.decline(db, request_id, "request_changes", "redo")
        else:
            router.withdraw(db, request_id, "stale")
        assert db.get_one(StepRow, step_id).state == "done"


def test_failure_counters(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        steps = [
            start_step(db, router, project_id, task_id=task_id, kind="execute")
            for _ in range(4)
        ]
        task = db.get_one(TaskRow, task_id)

        def fail(step_id):
            append_fact(
                db, StepFailed(step_id=step_id, error="boom"), project_id, task_id
            )

        fail(steps[0])
        fail(steps[1])
        assert task.consecutive_failures == 2
        append_fact(db, StepInterrupted(step_id=steps[2]), project_id, task_id=task_id)
        assert task.consecutive_failures == 2
        append_fact(
            db, StepDone(step_id=steps[3], result={}), project_id, task_id=task_id
        )
        assert task.consecutive_failures == 0
        assert db.get_one(ProjectRow, project_id).consecutive_failures == 0


def test_project_step_failure_counters_are_the_projects(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        first = start_step(db, router, project_id)
        second = start_step(db, router, project_id)
        append_fact(db, StepFailed(step_id=first, error="x"), project_id)
        append_fact(db, StepFailed(step_id=second, error="x"), project_id)
        project = db.get_one(ProjectRow, project_id)
        assert project.consecutive_failures == 2
        assert db.get_one(TaskRow, task_id).consecutive_failures == 0
        third = start_step(db, router, project_id)
        append_fact(db, StepInterrupted(step_id=third), project_id)
        assert project.consecutive_failures == 2
        fourth = start_step(db, router, project_id)
        append_fact(db, StepDone(step_id=fourth, result={}), project_id)
        assert project.consecutive_failures == 0


def test_validate_failures_counter(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)

        def validate(verdict):
            step_id = start_step(
                db, router, project_id, task_id=task_id, kind="validate"
            )
            append_fact(
                db,
                StepDone(
                    step_id=step_id, result={"status": "done", "verdict": verdict}
                ),
                project_id,
                task_id,
            )

        validate("fail")
        validate("fail")
        assert task.validate_failures == 2
        validate("pass")
        assert task.validate_failures == 0
        validate("fail")
        assert task.validate_failures == 1
        with pytest.raises(ValueError, match="unknown validate verdict"):
            validate("maybe")


@pytest.mark.parametrize(
    "result",
    [
        {"status": "needs_input", "summary": "Stuck", "question": "Which?"},
        {"status": "failed", "summary": "Stopped", "error": "tests hung"},
    ],
)
def test_validate_without_verdict_leaves_validate_failures(engine, router, result):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)
        failed = start_step(db, router, project_id, task_id=task_id, kind="validate")
        append_fact(
            db,
            StepDone(step_id=failed, result={"status": "done", "verdict": "fail"}),
            project_id,
            task_id,
        )
        step_id = start_step(db, router, project_id, task_id=task_id, kind="validate")
        append_fact(db, StepDone(step_id=step_id, result=result), project_id, task_id)
        assert db.get_one(StepRow, step_id).state == "done"
        assert task.validate_failures == 1


def test_non_validate_done_leaves_validate_failures(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)
        validate_step = start_step(
            db, router, project_id, task_id=task_id, kind="validate"
        )
        append_fact(
            db,
            StepDone(
                step_id=validate_step, result={"status": "done", "verdict": "fail"}
            ),
            project_id,
            task_id,
        )
        execute_step = start_step(
            db, router, project_id, task_id=task_id, kind="execute"
        )
        append_fact(
            db, StepDone(step_id=execute_step, result={"pr": 1}), project_id, task_id
        )
        assert task.validate_failures == 1


def test_session_lifecycle(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = start_step(db, router, project_id)
        started = append_fact(
            db, SessionStarted(step_id=step_id), project_id, step_id=step_id
        )
        session = db.get_one(SessionRow, started.id)
        assert (session.step_id, session.mode, session.state) == (
            step_id,
            "unattended",
            "running",
        )
        assert session.started_at == started.at
        assert session.ended_at is None
        ended = append_fact(
            db,
            SessionEnded(
                session_id=session.id,
                outcome={"status": "done"},
                tokens=12,
                cost_usd=0.5,
            ),
            project_id,
            step_id=step_id,
        )
        assert (session.state, session.outcome, session.tokens, session.cost_usd) == (
            "ended",
            {"status": "done"},
            12,
            0.5,
        )
        assert session.ended_at == ended.at

        failed = append_fact(
            db, SessionStarted(step_id=step_id), project_id, step_id=step_id
        )
        append_fact(
            db,
            SessionFailed(
                session_id=failed.id, error="timeout", tokens=None, cost_usd=None
            ),
            project_id,
            step_id=step_id,
        )
        failed_session = db.get_one(SessionRow, failed.id)
        assert (failed_session.state, failed_session.error) == ("failed", "timeout")

        interrupted = append_fact(
            db, SessionStarted(step_id=step_id), project_id, step_id=step_id
        )
        append_fact(
            db,
            SessionInterrupted(session_id=interrupted.id),
            project_id,
            step_id=step_id,
        )
        assert db.get_one(SessionRow, interrupted.id).state == "interrupted"
