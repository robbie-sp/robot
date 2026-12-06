from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from work_support import (
    ECHO,
    MANAGER,
    add_tasks,
    append_fact,
    create_project,
    create_projectless_task,
    start_step,
)

from core.db import transaction
from core.history import FactRow, payload_of
from core.policy import seed
from core.work import (
    ProjectCreateRequested,
    ProjectRow,
    SessionEnded,
    SessionFailed,
    SessionInterrupted,
    SessionRow,
    SessionStarted,
    StepAccepted,
    StepAcceptRequested,
    StepActivated,
    StepCreated,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepKindInvalid,
    StepNotDone,
    StepRow,
    StepStartRequested,
    TaskActivated,
    TaskCreateRequested,
    TaskRow,
)

# A done Task plan Step's result, as the Development app accepts it.
PLAN_RESULT = {"status": "done", "summary": "s", "commit_sha": "abc123"}


def echo_chore(db, router):
    """An echo Project with one `chore` Task; returns (project id, task id)."""
    router.submit(
        db,
        ProjectCreateRequested(
            title="Echoes", goal="Echo", subject={}, owner_note_id=None
        ),
        ECHO,
    )
    project_id = db.scalars(select(ProjectRow.id)).one()
    router.submit(
        db,
        TaskCreateRequested(
            project_id=project_id, task_type="chore", title="Echo", description="Echo."
        ),
        ECHO.model_copy(update={"project_id": project_id}),
    )
    return project_id, db.scalars(select(TaskRow.id)).one()


def test_step_start_activates_ready_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        (task_id,) = add_tasks(db, router, project_id, "Session console")
        task = db.get_one(TaskRow, task_id)
        assert (task.state, task.position) == ("ready", 1)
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
        assert task.state == "active"
        activated = db.scalars(
            select(FactRow).where(FactRow.type == "TaskActivated")
        ).one()
        assert payload_of(activated) == TaskActivated(task_id=task_id)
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


def test_step_start_on_active_task_activates_once(engine, router):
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


def test_step_takes_its_app_from_its_project_or_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        project_step = db.get_one(StepRow, start_step(db, router, project_id))
        task_id = create_projectless_task(db, router)
        task_step = db.get_one(
            StepRow, start_step(db, router, None, task_id=task_id, kind="work")
        )
        assert (project_step.app, project_step.project_id) == (
            "development",
            project_id,
        )
        assert (task_step.app, task_step.project_id) == ("echo", None)


def test_step_start_requires_a_project_or_a_task():
    with pytest.raises(ValidationError, match="project_id or a task_id"):
        StepStartRequested(kind="work", project_id=None, task_id=None, input={})


def test_projectless_task_step(engine, router):
    with transaction(engine) as db:
        task_id = create_projectless_task(db, router)
        step_id = start_step(db, router, None, task_id=task_id, kind="work", n=1)
        step = db.get_one(StepRow, step_id)
        task = db.get_one(TaskRow, task_id)
        assert (step.project_id, step.task_id, step.kind, step.state) == (
            None,
            task_id,
            "work",
            "pending",
        )
        assert task.state == "active"
        created = db.scalars(select(FactRow).where(FactRow.type == "StepCreated")).one()
        assert (created.project_id, created.task_id) == (None, task_id)
        assert payload_of(created) == StepCreated(
            step_id=step_id,
            app="echo",
            kind="work",
            project_id=None,
            task_id=task_id,
            input={"n": 1},
        )
        append_fact(db, StepActivated(step_id=step_id), None, task_id, step_id)
        append_fact(db, StepFailed(step_id=step_id, error="x"), None, task_id, step_id)
        assert (step.state, task.consecutive_failures) == ("failed", 1)
        retry_id = start_step(db, router, None, task_id=task_id, kind="work")
        append_fact(db, StepActivated(step_id=retry_id), None, task_id, retry_id)
        append_fact(
            db,
            StepDone(step_id=retry_id, result={"status": "done", "summary": "s"}),
            None,
            task_id,
            retry_id,
        )
        assert task.consecutive_failures == 0


def test_projectless_task_step_kind_checked_against_its_app(engine, router):
    with transaction(engine) as db:
        task_id = create_projectless_task(db, router)
        with pytest.raises(StepKindInvalid, match="'plan'"):
            start_step(db, router, None, task_id=task_id, kind="plan")


def test_projectless_task_is_not_a_task_of_a_project(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        task_id = create_projectless_task(db, router)
        with pytest.raises(ValueError, match="is not a task of project"):
            start_step(db, router, project_id, task_id=task_id, kind="work")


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
            StepDone(step_id=step_id, result=PLAN_RESULT),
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
            StepAcceptRequested(step_id=step_id, summary="s"),
            context,
        )
        assert outcome == "held"
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld")).one()
        assert (held.step_id, held.task_id) == (step_id, task_id)
        assert db.get_one(StepRow, step_id).state == "held"
        router.approve(db, held.request_id)
        assert db.get_one(StepRow, step_id).state == "done"


def test_step_accept_requires_a_done_step(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        seed(db, "development", {"accept_task_plan": "act_silently"})
        step_id = start_step(db, router, project_id, task_id=task_id)
        with pytest.raises(StepNotDone, match="pending"):
            router.submit(
                db,
                StepAcceptRequested(step_id=step_id, summary="s"),
                MANAGER.model_copy(update={"step_id": step_id}),
            )
        assert db.get_one(StepRow, step_id).state == "pending"
        assert "StepAccepted" not in db.scalars(select(FactRow.type)).all()


@pytest.mark.parametrize("decision", ["decline", "withdraw"])
def test_declined_or_withdrawn_gate_marks_step_done(engine, router, decision):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        seed(db, "development", {"accept_task_plan": "always_ask"})
        step_id = start_step(db, router, project_id, task_id=task_id)
        append_fact(
            db,
            StepDone(step_id=step_id, result=PLAN_RESULT),
            project_id,
            task_id=task_id,
            step_id=step_id,
        )
        router.submit(
            db,
            StepAcceptRequested(step_id=step_id, summary="s"),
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


def test_step_done_stores_result_uninterpreted(engine, router):
    with transaction(engine) as db:
        project_id, chore_id = echo_chore(db, router)
        router.submit(
            db,
            StepStartRequested(
                kind="work", project_id=project_id, task_id=chore_id, input={}
            ),
            ECHO,
        )
        step_id = db.scalars(
            select(StepRow.id).where(StepRow.task_id == chore_id)
        ).one()
        result = {"status": "done", "verdict": "maybe"}
        append_fact(db, StepDone(step_id=step_id, result=result), project_id, chore_id)
        assert db.get_one(StepRow, step_id).result == result


def test_session_lifecycle(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = start_step(db, router, project_id)
        started = append_fact(
            db,
            SessionStarted(step_id=step_id, run_id=uuid4().hex),
            project_id,
            step_id=step_id,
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
            db,
            SessionStarted(step_id=step_id, run_id=uuid4().hex),
            project_id,
            step_id=step_id,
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
            db,
            SessionStarted(step_id=step_id, run_id=uuid4().hex),
            project_id,
            step_id=step_id,
        )
        append_fact(
            db,
            SessionInterrupted(session_id=interrupted.id),
            project_id,
            step_id=step_id,
        )
        assert db.get_one(SessionRow, interrupted.id).state == "interrupted"


def test_step_kind_must_be_declared(engine, router):
    with transaction(engine) as db:
        project_id, chore_id = echo_chore(db, router)

        def start(kind):
            router.submit(
                db,
                StepStartRequested(
                    kind=kind, project_id=project_id, task_id=chore_id, input={}
                ),
                ECHO,
            )

        with pytest.raises(StepKindInvalid):
            start("plan")
        start("work")
        step = db.scalars(select(StepRow).where(StepRow.task_id == chore_id)).one()
        assert step.kind == "work"
        with pytest.raises(StepKindInvalid):
            router.submit(
                db,
                StepStartRequested(
                    kind="plan", project_id=project_id, task_id=None, input={}
                ),
                ECHO,
            )


def test_step_accept_gate_comes_from_manifest(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        seed(db, "development", {"accept_task_plan": "always_ask"})
        step_id = start_step(db, router, project_id, task_id=task_id)
        append_fact(
            db,
            StepDone(step_id=step_id, result=PLAN_RESULT),
            project_id,
            task_id=task_id,
            step_id=step_id,
        )
        outcome = router.submit(
            db,
            StepAcceptRequested(step_id=step_id, summary="s", gate_name="nope"),
            MANAGER.model_copy(
                update={
                    "project_id": project_id,
                    "task_id": task_id,
                    "step_id": step_id,
                }
            ),
        )
        assert outcome == "held"
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld")).one()
        assert held.payload["gate"] == "accept_task_plan"
        router.approve(db, held.request_id)
        accepted = db.scalars(
            select(FactRow).where(FactRow.type == "StepAccepted")
        ).one()
        assert payload_of(accepted) == StepAccepted(step_id=step_id)
        assert (accepted.task_id, accepted.step_id) == (task_id, step_id)


def project_design_step(db, router, project_id, *, done=True, kind="design"):
    step_id = start_step(db, router, project_id, kind=kind)
    if done:
        append_fact(
            db,
            StepDone(step_id=step_id, result={"status": "done", "summary": "s"}),
            project_id,
            step_id=step_id,
        )
    return step_id


def accept_project_step(db, router, project_id, step_id):
    return router.submit(
        db,
        StepAcceptRequested(step_id=step_id, summary="s", gate_name="nope"),
        MANAGER.model_copy(update={"project_id": project_id, "step_id": step_id}),
    )


def test_project_step_gate_comes_from_project_gates(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        seed(db, "development", {"accept_project_design": "always_ask"})
        step_id = project_design_step(db, router, project_id)
        assert accept_project_step(db, router, project_id, step_id) == "held"
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld")).one()
        assert held.payload["gate"] == "accept_project_design"
        router.approve(db, held.request_id)
        accepted = db.scalars(
            select(FactRow).where(FactRow.type == "StepAccepted")
        ).one()
        assert (accepted.task_id, accepted.step_id) == (None, step_id)


def test_project_step_accept_requires_a_done_step(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = project_design_step(db, router, project_id, done=False)
        with pytest.raises(StepNotDone, match="pending"):
            accept_project_step(db, router, project_id, step_id)


def test_project_step_without_a_gate_is_refused(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step_id = project_design_step(db, router, project_id, kind="plan")
        with pytest.raises(StepKindInvalid, match="project_gates"):
            accept_project_step(db, router, project_id, step_id)
