import pytest
from sqlalchemy import select
from work_support import (
    MANAGER,
    OWNER,
    add_tasks,
    apply_plan,
    closing_id,
    create_bare_project,
    create_project,
    create_task,
    ordered,
    positions,
    start_step,
)

from core.db import transaction
from core.history import FactRow
from core.policy import ScopeDenied, seed
from core.work import (
    AbandonOp,
    CreateOp,
    EditOp,
    MoveOp,
    PlanChange,
    PlanChangeInvalid,
    ProjectCompleteRequested,
    ProjectPlanChangeRequested,
    ProjectRevision,
    ProjectRow,
    StepRow,
    TaskRow,
    plan_change_errors,
)


def titles(db, project_id):
    return [title for _, title in ordered(db, project_id)]


def create(title, after=None):
    return CreateOp(
        op="create",
        task_type="build",
        title=title,
        description=f"{title}.",
        after=after,
    )


def test_plan_change_create_edit_move_abandon(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        first, second = add_tasks(db, router, project_id, "First", "Second")
        assert titles(db, project_id) == [
            "First",
            "Second",
            "Project review: refactor and pitfalls",
        ]
        change = PlanChange(
            project=ProjectRevision(title="Attended", goal="Attend steps"),
            ops=[
                create("Alpha"),  # just before the closing Task
                create("Beta", after="new:0"),
                create("Gamma", after=first),
                EditOp(op="edit", task_id=second, title="Second!", description=None),
                MoveOp(op="move", task_id=second, after=None),
                AbandonOp(op="abandon", task_id=first, reason="obsolete"),
            ],
        )
        apply_plan(db, router, project_id, change)
        assert titles(db, project_id) == [
            "Second!",
            "First",
            "Gamma",
            "Alpha",
            "Beta",
            "Project review: refactor and pitfalls",
        ]
        assert positions(db, project_id) == [1, 2, 3, 4, 5, 6]
        tasks = {t.title: t for t in db.scalars(select(TaskRow))}
        assert tasks["Second!"].description == "Second."
        assert tasks["First"].state == "abandoned"
        assert tasks["Gamma"].state == "ready"
        project = db.get_one(ProjectRow, project_id)
        assert (project.title, project.goal) == ("Attended", "Attend steps")
        request_id = db.scalars(
            select(FactRow.id)
            .where(FactRow.type == "ProjectPlanChangeRequested")
            .order_by(FactRow.id.desc())
            .limit(1)
        ).one()
        facts = [
            f.type
            for f in db.scalars(select(FactRow).order_by(FactRow.id))
            if f.id > request_id
        ]
        assert facts == [
            "RequestAllowed",
            "TaskCreated",
            "TaskCreated",
            "TaskCreated",
            "TaskEdited",
            "TaskMoved",
            "TaskAbandoned",
            "ProjectRevised",
            "ProjectPlanChanged",
            "RequestDone",
        ]


def test_new_reference_indexes_ops_when_edit_precedes_creates(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (first,) = add_tasks(db, router, project_id, "First")
        change = PlanChange(
            ops=[
                EditOp(op="edit", task_id=first, title="First!", description=None),
                create("A"),
                create("B", after="new:1"),
            ]
        )
        apply_plan(db, router, project_id, change)
        assert titles(db, project_id) == [
            "First!",
            "A",
            "B",
            "Project review: refactor and pitfalls",
        ]


def test_new_reference_names_op_index_not_create_count(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (first,) = add_tasks(db, router, project_id, "First")
        change = PlanChange(
            ops=[
                EditOp(op="edit", task_id=first, title="First!", description=None),
                create("A"),
                create("B"),
                create("C", after="new:1"),
            ]
        )
        apply_plan(db, router, project_id, change)
        assert titles(db, project_id) == [
            "First!",
            "A",
            "C",
            "B",
            "Project review: refactor and pitfalls",
        ]


def test_plan_change_is_dense_with_closing_last_after_every_op(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        a, b, c = add_tasks(db, router, project_id, "A", "B", "C")
        apply_plan(
            db,
            router,
            project_id,
            PlanChange(ops=[MoveOp(op="move", task_id=c, after=a)]),
        )
        assert titles(db, project_id) == [
            "A",
            "C",
            "B",
            "Project review: refactor and pitfalls",
        ]
        apply_plan(
            db,
            router,
            project_id,
            PlanChange(ops=[MoveOp(op="move", task_id=a, after=b)]),
        )
        assert titles(db, project_id) == [
            "C",
            "B",
            "A",
            "Project review: refactor and pitfalls",
        ]
        assert positions(db, project_id) == [1, 2, 3, 4]
        assert ordered(db, project_id)[-1][0] == closing_id(db, project_id)


def test_plan_change_rejects_started_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "Started")
        start_step(db, router, project_id, task_id=task_id, kind="plan")
        assert db.get_one(TaskRow, task_id).state == "active"
        for op in (
            EditOp(op="edit", task_id=task_id, title="New", description=None),
            MoveOp(op="move", task_id=task_id, after=None),
            AbandonOp(op="abandon", task_id=task_id, reason="x"),
        ):
            errors = plan_change_errors(db, project_id, PlanChange(ops=[op]))
            assert errors == [f"op 0: task {task_id} is active, not ready"]
        with pytest.raises(PlanChangeInvalid, match="is active, not ready"):
            apply_plan(
                db,
                router,
                project_id,
                PlanChange(ops=[AbandonOp(op="abandon", task_id=task_id, reason="x")]),
            )


def test_op_on_closing_task_rejected(engine, router):
    """The rules follow `closing`, whatever the closing Task's type."""
    with transaction(engine) as db:
        project_id = create_bare_project(db, router)
        create_task(db, router, project_id, "One")
        closing = create_task(db, router, project_id, "Last", closing=True)
        ops = [
            EditOp(op="edit", task_id=closing, title="x", description=None),
            MoveOp(op="move", task_id=closing, after=None),
            AbandonOp(op="abandon", task_id=closing, reason="x"),
        ]
        errors = plan_change_errors(db, project_id, PlanChange(ops=ops))
        assert errors == [
            f"op 0: task {closing} is the closing task",
            f"op 1: task {closing} is the closing task",
            f"op 2: task {closing} is the closing task",
        ]
        with pytest.raises(PlanChangeInvalid, match="is the closing task"):
            apply_plan(db, router, project_id, PlanChange(ops=ops))


def test_nothing_after_closing_task(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        closing = closing_id(db, project_id)
        ops = [
            MoveOp(op="move", task_id=task_id, after=closing),
            create("Late", after=closing),
        ]
        errors = plan_change_errors(db, project_id, PlanChange(ops=ops))
        assert errors == [
            "op 0: nothing may come after the closing task",
            "op 1: nothing may come after the closing task",
        ]
        with pytest.raises(PlanChangeInvalid, match="after the closing task"):
            apply_plan(db, router, project_id, PlanChange(ops=ops))


def test_plan_change_rejects_invalid_references(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        other_id = create_project(db, router, slug="other")
        (task_id,) = add_tasks(db, router, project_id, "One")
        (foreign_id,) = add_tasks(db, router, other_id, "Foreign")
        ops = [
            create("A", after="new:0"),  # itself
            create("B", after="new:3"),  # later op
            create("C", after="new:1x"),
            create("D", after=foreign_id),
            create("E", after=9999),
            EditOp(op="edit", task_id=foreign_id, title="x", description=None),
            MoveOp(op="move", task_id=task_id, after=task_id),
            MoveOp(op="move", task_id=task_id, after=foreign_id),
            AbandonOp(op="abandon", task_id=9999, reason="x"),
            EditOp(op="edit", task_id=task_id, title="ok", description=None),
            create("F", after="new:9"),
            create("G", after="new:9"),
        ]
        errors = plan_change_errors(db, project_id, PlanChange(ops=ops))
        assert [e.split(":")[0] for e in errors] == [
            "op 0",
            "op 1",
            "op 2",
            "op 3",
            "op 4",
            "op 5",
            "op 6",
            "op 7",
            "op 8",
            "op 10",
            "op 11",
        ]
        assert "cannot be moved after itself" in errors[6]


def test_new_reference_must_name_a_create_op(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        ops = [
            EditOp(op="edit", task_id=task_id, title="x", description=None),
            create("A", after="new:0"),
        ]
        assert plan_change_errors(db, project_id, PlanChange(ops=ops)) == [
            "op 1: new:0 is not an earlier create op"
        ]


def test_valid_change_has_no_errors(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        change = PlanChange(ops=[create("A"), create("B", after="new:0")])
        assert plan_change_errors(db, project_id, change) == []


def test_held_plan_change_applies_on_approval_with_step_context(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        seed(db, "development", {"change_project_plan": "always_ask"})
        step_id = start_step(db, router, project_id)
        context = MANAGER.model_copy(
            update={"project_id": project_id, "step_id": step_id}
        )
        outcome = router.submit(
            db,
            ProjectPlanChangeRequested(
                project_id=project_id,
                step_id=step_id,
                change=PlanChange(ops=[create("Later")]),
                summary="s",
                breakdown=True,
            ),
            context,
        )
        assert outcome == "held"
        assert titles(db, project_id) == ["Project review: refactor and pitfalls"]
        held = db.scalars(select(FactRow).where(FactRow.type == "RequestHeld")).one()
        assert held.step_id == step_id
        assert db.get_one(StepRow, step_id).state == "held"
        router.approve(db, held.payload["request_id"])
        assert titles(db, project_id) == [
            "Later",
            "Project review: refactor and pitfalls",
        ]
        approved = db.scalars(
            select(FactRow).where(FactRow.type == "RequestApproved")
        ).one()
        assert approved.step_id == step_id
        assert db.get_one(StepRow, step_id).state == "done"
        changed = db.scalars(
            select(FactRow).where(FactRow.type == "ProjectPlanChanged")
        ).one()
        assert changed.payload == {"project_id": project_id, "step_id": step_id}


def test_owner_cannot_make_plan_change_request(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        with pytest.raises(ScopeDenied):
            router.submit(
                db,
                ProjectPlanChangeRequested(
                    project_id=project_id,
                    step_id=1,
                    change=PlanChange(),
                    summary="s",
                    breakdown=False,
                ),
                OWNER,
            )


def reopened(db):
    return db.scalars(select(FactRow).where(FactRow.type == "ProjectReopened")).all()


def test_plan_change_with_a_create_reopens_a_done_project_once_first(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        change = PlanChange(
            project=ProjectRevision(title="T", goal="G"),
            ops=[create("One"), create("Two")],
        )
        apply_plan(db, router, project_id, change)
        (fact,) = reopened(db)
        first_created = db.scalars(
            select(FactRow.id).where(FactRow.type == "TaskCreated").order_by(FactRow.id)
        ).all()[1]
        assert fact.id < first_created
        assert db.get_one(ProjectRow, project_id).state == "active"


def test_plan_change_with_no_ops_leaves_a_done_project_done(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        router.submit(db, ProjectCompleteRequested(project_id=project_id), MANAGER)
        apply_plan(db, router, project_id, PlanChange(project=None, ops=[]))
        assert reopened(db) == []
        assert db.get_one(ProjectRow, project_id).state == "done"
