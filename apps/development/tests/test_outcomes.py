import pytest
from github_support import open_pr
from manager_support import REPO
from work_support import add_tasks, create_project, start_step

from core.db import transaction
from core.work import (
    AbandonOp,
    CreateOp,
    EditOp,
    MoveOp,
    PlanChange,
    ProjectRevision,
    StepRow,
    TaskRow,
    plan_change_errors,
)
from core.work.sessions.app import OutcomeInvalid
from development.models import DevTaskRow
from development.outcomes import (
    DevCreateOp,
    DevPlanChange,
    ExecuteOutcome,
    ProjectPlanOutcome,
    TaskPlanOutcome,
    ValidateOutcome,
    outcome_model,
)
from development.steps import DevelopmentSessions, StepInput

PLAN_CHANGE_JSON = {
    "project": {"title": "Attended", "goal": "Attend steps"},
    "ops": [
        {"op": "create", "title": "A", "description": "a", "after": None},
        {"op": "edit", "task_id": 12, "title": "B", "description": None},
        {"op": "move", "task_id": 14, "after": 11},
        {"op": "abandon", "task_id": 13, "reason": "obsolete"},
    ],
}


def done(**fields):
    return {"status": "done", "summary": "ok"} | fields


def test_execute_done_requires_pr_number():
    with pytest.raises(ValueError, match="pr_number"):
        ExecuteOutcome.model_validate(done())
    assert ExecuteOutcome.model_validate(done(pr_number=7)).pr_number == 7


def test_execute_needs_input_does_not_require_pr_number():
    outcome = ExecuteOutcome.model_validate(
        {"status": "needs_input", "summary": "s", "question": "which?"}
    )
    assert outcome.question == "which?"


def test_validate_done_requires_verdict():
    with pytest.raises(ValueError, match="verdict"):
        ValidateOutcome.model_validate(done())
    outcome = ValidateOutcome.model_validate(done(verdict="fail", findings=["x"]))
    assert (outcome.verdict, outcome.findings) == ("fail", ["x"])


def test_task_plan_done_requires_commit_sha_and_section():
    with pytest.raises(ValueError, match="commit_sha"):
        TaskPlanOutcome.model_validate(done(section_md="## Task 1: A"))
    with pytest.raises(ValueError, match="section_md"):
        TaskPlanOutcome.model_validate(done(commit_sha="abc"))
    outcome = TaskPlanOutcome.model_validate(
        done(commit_sha="abc", section_md="## Task 1: A")
    )
    assert outcome.commit_sha == "abc"


def test_project_plan_done_requires_plan_change():
    with pytest.raises(ValueError, match="plan_change"):
        ProjectPlanOutcome.model_validate(done())


def test_project_plan_outcome_parses_ops():
    outcome = ProjectPlanOutcome.model_validate(done(plan_change=PLAN_CHANGE_JSON))
    change = outcome.plan_change
    assert change is not None
    assert change.project is not None
    assert change.project.goal == "Attend steps"
    assert [type(op) for op in change.ops] == [DevCreateOp, EditOp, MoveOp, AbandonOp]


def test_dev_plan_change_creates_build_tasks():
    """The agent names no Task type: a create op always makes a build Task."""
    first, *rest = PLAN_CHANGE_JSON["ops"]
    proposed = PLAN_CHANGE_JSON | {"ops": [first | {"task_type": "cleanup"}, *rest]}
    change = DevPlanChange.model_validate(proposed).to_core()
    assert change.project == ProjectRevision(title="Attended", goal="Attend steps")
    assert change.ops[0] == CreateOp(
        op="create", task_type="build", title="A", description="a", after=None
    )
    assert change.ops[1:] == DevPlanChange.model_validate(PLAN_CHANGE_JSON).ops[1:]


def test_project_plan_empty_ops_is_valid():
    outcome = ProjectPlanOutcome.model_validate(done(plan_change={"ops": []}))
    assert outcome.plan_change == DevPlanChange()
    assert outcome.plan_change.is_empty
    assert not DevPlanChange(project=ProjectRevision(title="t", goal="g")).is_empty


def test_outcome_model_by_step_kind(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        project_plan = db.get_one(StepRow, start_step(db, router, project_id))
        task_plan = db.get_one(StepRow, start_step(db, router, project_id, task_id))
        execute = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="execute")
        )
        validate = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="validate")
        )
        assert outcome_model(project_plan, None) is ProjectPlanOutcome
        assert outcome_model(task_plan, "build") is TaskPlanOutcome
        assert outcome_model(execute, "build") is ExecuteOutcome
        assert outcome_model(execute, "cleanup") is ExecuteOutcome
        assert outcome_model(validate, "build") is ValidateOutcome


def test_parse_outcome_rejects_invalid_shape(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="execute")
        )
        with pytest.raises(OutcomeInvalid, match="pr_number"):
            DevelopmentSessions().parse_outcome(db, step, done())


def test_execute_outcome_pr_must_be_open_on_branch(dev):
    task_id = dev.task_executing()
    step = dev.latest_step(task_id)
    branch = dev.get(DevTaskRow, task_id).branch
    number = dev.open_pr(task_id, {"a.txt": "a"})
    other = open_pr(
        dev.github,
        dev.services.github,
        REPO,
        dev.tmp_path / "other",
        "other",
        {"b.txt": "b"},
    )
    sessions = dev.services.apps["development"].runtime.sessions

    with dev.tx() as db:
        parsed = sessions.parse_outcome(db, step, done(pr_number=number))
        assert isinstance(parsed, ExecuteOutcome)
        assert parsed.pr_url == f"https://github.com/{REPO}/pull/{number}"
        for reported in (other, 99):
            with pytest.raises(
                OutcomeInvalid, match=f"PR #{reported} not found on branch {branch}"
            ):
                sessions.parse_outcome(db, step, done(pr_number=reported))
    dev.github.close_on_github(REPO, number)
    with dev.tx() as db, pytest.raises(OutcomeInvalid, match="is closed"):
        sessions.parse_outcome(db, step, done(pr_number=number))


def test_invalid_plan_change_is_invalid_outcome(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        task = db.get_one(TaskRow, task_id)
        task.state = "active"
        step = db.get_one(StepRow, start_step(db, router, project_id))
        data = done(
            plan_change={
                "ops": [
                    {
                        "op": "abandon",
                        "task_id": task_id,
                        "reason": "no longer wanted",
                    }
                ]
            }
        )
        change = PlanChange.model_validate(data["plan_change"])
        assert plan_change_errors(db, project_id, change)
        with pytest.raises(OutcomeInvalid, match=f"task {task_id} is active"):
            DevelopmentSessions().parse_outcome(db, step, data)


def test_valid_project_plan_outcome_is_accepted(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        step = db.get_one(StepRow, start_step(db, router, project_id))
        data = done(
            plan_change={
                "ops": [
                    {"op": "create", "title": "A", "description": "a", "after": None}
                ]
            }
        )
        parsed = DevelopmentSessions().parse_outcome(db, step, data)
        assert isinstance(parsed, ProjectPlanOutcome)


def test_step_input_json_round_trip():
    inp = StepInput.model_validate(
        {
            "feedback": "tighten",
            "comments": [
                {
                    "item_id": "c1",
                    "author": "robbie-sp",
                    "body": "fix",
                    "url": "u",
                    "path": "a.py",
                    "line": 3,
                }
            ],
            "qa": [{"question": "q", "answer": "a"}],
            "breakdown": True,
        }
    )
    assert StepInput.from_json(inp.to_json()) == inp
    assert StepInput.from_json({}) == StepInput()
