import re
from typing import get_args

import pytest
from github_support import open_pr
from manager_support import REPO, finding, report
from pydantic import ValidationError
from work_support import add_tasks, create_project, start_step

from core.db import transaction
from core.inbox import BareTaskNumber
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
    Action,
    Answer,
    DevCreateOp,
    DevOutcome,
    DevPlanChange,
    DocumentOutcome,
    Dropped,
    ExecuteOutcome,
    Finding,
    Flag,
    ManageOutcome,
    Move,
    ProjectPlanOutcome,
    ProjectReviewOutcome,
    ReviewReport,
    SpikeOutcome,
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


def full_check(exit_code=0):
    return {"command": "platform/check", "exit_code": exit_code, "summary": "9 passed"}


def test_validate_done_requires_verdict_report_and_check():
    with pytest.raises(ValueError, match="verdict"):
        ValidateOutcome.model_validate(
            done(report=report().model_dump(), check=full_check())
        )
    with pytest.raises(ValueError, match="report"):
        ValidateOutcome.model_validate(done(verdict="pass", check=full_check()))
    with pytest.raises(ValueError, match="check"):
        ValidateOutcome.model_validate(
            done(verdict="pass", report=report().model_dump())
        )
    outcome = ValidateOutcome.model_validate(
        done(
            verdict="fail",
            findings=[finding("No test").model_dump()],
            report=report().model_dump(),
            check=full_check(),
        )
    )
    assert outcome.verdict == "fail"
    assert [f.problem for f in outcome.findings] == ["No test"]


def test_a_pass_requires_the_full_check_to_exit_0():
    """A failing check, flaky or not, is a failing verdict (`giving-review`)."""
    with pytest.raises(ValueError, match="exit code 1"):
        ValidateOutcome.model_validate(
            done(verdict="pass", report=report().model_dump(), check=full_check(1))
        )
    outcome = ValidateOutcome.model_validate(
        done(
            verdict="fail",
            findings=[finding("The check fails").model_dump()],
            report=report().model_dump(),
            check=full_check(1),
        )
    )
    assert outcome.check is not None
    assert outcome.check.exit_code == 1


def recommendation(**fields):
    return {
        "id": "1:1",
        "kind": "change",
        "problem": "A duplicated helper",
        "evidence": "a.py and b.py",
        "fix": "Share one",
    } | fields


def review_done(**fields):
    return done(report=report().model_dump(), check=full_check(), **fields)


def test_a_fail_review_requires_a_recommendation():
    with pytest.raises(ValueError, match="requires a recommendation"):
        ProjectReviewOutcome.model_validate(review_done(verdict="fail"))
    outcome = ProjectReviewOutcome.model_validate(
        review_done(verdict="fail", recommendations=[recommendation()])
    )
    assert [r.id for r in outcome.recommendations] == ["1:1"]


def test_a_pass_review_requires_the_full_check_to_exit_0():
    with pytest.raises(ValueError, match="exit code 1"):
        ProjectReviewOutcome.model_validate(
            done(verdict="pass", report=report().model_dump(), check=full_check(1))
        )
    outcome = ProjectReviewOutcome.model_validate(review_done(verdict="pass"))
    assert outcome.recommendations == []


def test_a_done_review_requires_its_verdict():
    with pytest.raises(ValueError, match="requires verdict"):
        ProjectReviewOutcome.model_validate(review_done())


def test_a_pitfall_recommendation_has_no_path_and_a_flag_is_one_too():
    outcome = ProjectReviewOutcome.model_validate(
        review_done(
            verdict="pass",
            recommendations=[recommendation(kind="pitfall")],
            flags=[FLAG],
        )
    )
    first, flagged = outcome.all_recommendations()
    assert (first.kind, first.path, first.line) == ("pitfall", None, None)
    assert (flagged.kind, flagged.problem, flagged.fix) == ("change", "w", "s")
    assert flagged.path is None


def test_task_plan_outcome_carries_no_document_fields():
    outcome = DocumentOutcome.model_validate(done())
    assert outcome.status == "done"
    assert not hasattr(outcome, "commit_sha")
    assert not hasattr(outcome, "section_md")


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
    proposed = PLAN_CHANGE_JSON | {
        "ops": [first | {"task_type": "project_review"}, *rest]
    }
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
        project_design = db.get_one(
            StepRow, start_step(db, router, project_id, kind="design")
        )
        project_review = db.get_one(
            StepRow, start_step(db, router, project_id, kind="review")
        )
        assert outcome_model(project_review, None) is ProjectReviewOutcome
        assert outcome_model(project_design, None) is DocumentOutcome
        assert outcome_model(project_plan, None) is ProjectPlanOutcome
        assert outcome_model(task_plan, "build") is DocumentOutcome
        assert outcome_model(execute, "build") is ExecuteOutcome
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


FINDING_JSON = {
    "id": "487:r1:1",
    "lens": "tests",
    "path": "tests/test_context.py",
    "line": 88,
    "problem": "Asserts the key exists, not its content.",
    "evidence": "tests/test_context.py:88 asserts `'Input' in text` only.",
    "fix": "Assert the rendered finding.",
}


def test_a_finding_needs_a_location_a_problem_evidence_and_a_fix():
    assert Finding.model_validate(FINDING_JSON).line == 88
    for required in ("id", "lens", "path", "problem", "evidence", "fix"):
        with pytest.raises(ValidationError, match=required):
            Finding.model_validate(
                {k: v for k, v in FINDING_JSON.items() if k != required}
            )


def test_a_finding_whose_evidence_says_nothing_is_invalid():
    """An empty string is no evidence, and evidence is what precision rests on."""
    for empty in ("evidence", "problem", "fix", "path", "id"):
        with pytest.raises(ValidationError, match=empty):
            Finding.model_validate(FINDING_JSON | {empty: ""})


def test_a_finding_of_an_unknown_lens_is_invalid():
    with pytest.raises(ValidationError, match="lens"):
        Finding.model_validate(FINDING_JSON | {"lens": "vibes"})


def test_a_whole_file_finding_may_have_no_line():
    without = {k: v for k, v in FINDING_JSON.items() if k != "line"}
    assert Finding.model_validate(without).line is None


def test_a_finding_renders_as_one_line_with_or_without_a_line():
    assert Finding.model_validate(FINDING_JSON).as_line() == (
        "tests · tests/test_context.py:88 — Asserts the key exists, not its content."
    )
    whole_file = Finding.model_validate(FINDING_JSON | {"line": None})
    assert whole_file.as_line() == (
        "tests · tests/test_context.py — Asserts the key exists, not its content."
    )


def test_a_dropped_candidate_needs_its_reason():
    claim = {"lens": "correctness", "path": "a.py", "claim": "off by one"}
    with pytest.raises(ValidationError, match="reason"):
        Dropped.model_validate(claim)
    assert Dropped.model_validate(claim | {"reason": "the loop is exclusive"}).reason


def test_a_report_needs_its_risk_and_defaults_the_rest_to_empty():
    with pytest.raises(ValidationError, match="risk"):
        ReviewReport.model_validate({})
    built = ReviewReport.model_validate({"risk": "Low."})
    assert (built.ran, built.read, built.lenses, built.not_checked) == ([], [], [], [])


def test_a_flag_is_not_a_steer_unless_it_says_so():
    flag = {"what": "w", "why": "y", "suggestion": "s"}
    assert Flag.model_validate(flag).steer is False
    assert Flag.model_validate(flag | {"steer": True}).steer is True
    with pytest.raises(ValidationError, match="why"):
        Flag.model_validate({"what": "w", "suggestion": "s"})


def test_an_answer_needs_a_target_a_disposition_and_evidence():
    answer = {"to": "487:r1:1", "disposition": "fixed", "evidence": "4e1c2a0"}
    assert Answer.model_validate(answer).to == "487:r1:1"
    with pytest.raises(ValidationError, match="disposition"):
        Answer.model_validate(answer | {"disposition": "ignored"})
    with pytest.raises(ValidationError, match="evidence"):
        Answer.model_validate(answer | {"evidence": ""})


def test_validate_keeps_findings_deferred_dropped_and_flags_apart():
    outcome = ValidateOutcome.model_validate(
        done(
            verdict="fail",
            check=full_check(),
            findings=[FINDING_JSON],
            deferred=[FINDING_JSON | {"id": "487:r1:2", "lens": "quality"}],
            dropped=[
                {
                    "lens": "correctness",
                    "path": "a.py",
                    "claim": "off by one",
                    "reason": "the loop is exclusive",
                }
            ],
            flags=[{"what": "w", "why": "y", "suggestion": "s", "steer": True}],
            report=report(ran=["check: exit 0"]).model_dump(),
        )
    )
    assert [f.lens for f in outcome.findings] == ["tests"]
    assert [f.lens for f in outcome.deferred] == ["quality"]
    assert [d.reason for d in outcome.dropped] == ["the loop is exclusive"]
    assert [f.steer for f in outcome.flags] == [True]
    assert outcome.report is not None
    assert outcome.report.ran == ["check: exit 0"]


FLAG = {"what": "w", "why": "y", "suggestion": "s"}


@pytest.mark.parametrize(
    ("model", "fields"),
    [
        (ProjectPlanOutcome, {"plan_change": {"ops": []}}),
        (DocumentOutcome, {}),
        (ExecuteOutcome, {"pr_number": 1}),
        (
            ValidateOutcome,
            {"verdict": "pass", "report": {"risk": "r"}, "check": full_check()},
        ),
        (
            ProjectReviewOutcome,
            {"verdict": "pass", "report": {"risk": "r"}, "check": full_check()},
        ),
    ],
)
def test_every_outcome_carries_flags(model, fields):
    assert issubclass(model, DevOutcome)
    outcome = model.model_validate(done(flags=[FLAG], **fields))
    assert [f.what for f in outcome.flags] == ["w"]
    with pytest.raises(ValidationError):
        model.model_validate(done(flags=[{"what": "w"}], **fields))


# spikes


def test_a_spike_outcome_needs_its_answer_and_evidence():
    ok = SpikeOutcome(
        status="done", summary="s", answered=True, conclusion="c", evidence=["e"]
    )
    assert ok.answered
    for bad in (
        {"answered": True, "evidence": ["e"]},
        {"answered": True, "conclusion": "c", "evidence": []},
        {"answered": False},
    ):
        with pytest.raises(ValidationError):
            SpikeOutcome.model_validate({"status": "done", "summary": "s", **bad})
    unanswered = SpikeOutcome(
        status="done", summary="s", answered=False, conclusion="needs a credential"
    )
    assert unanswered.evidence == []


@pytest.mark.parametrize("field", [{"pr_number": 3}, {"pr_url": "https://x/pull/3"}])
def test_a_spike_outcome_naming_a_pull_request_is_invalid(field):
    with pytest.raises(ValidationError, match="no pull request"):
        SpikeOutcome.model_validate(
            done(answered=True, conclusion="c", evidence=["e"], **field)
        )


def test_spikes_stand_for_the_question_and_only_when_asking():
    asking = DocumentOutcome(status="needs_input", summary="s", spikes=["a?", "b?"])
    assert asking.question == "a?; b?"
    with pytest.raises(ValidationError):
        DocumentOutcome(status="done", summary="s", spikes=["a?"])
    with pytest.raises(ValidationError):
        DocumentOutcome(status="needs_input", summary="s", spikes=["a?", "b?", "c?"])


def test_outcome_model_for_a_spike_step(engine, router):
    with transaction(engine) as db:
        project_id = create_project(db, router, slug="attended")
        (task_id,) = add_tasks(db, router, project_id, "One")
        step = db.get_one(
            StepRow, start_step(db, router, project_id, task_id, kind="spike")
        )
        assert outcome_model(step, "build") is SpikeOutcome


# The Manager's move


def _move(action, **fields):
    return {"action": action, "reason": "Because."} | fields


def _manage(**fields):
    return {"status": "done", "summary": "Judged"} | fields


def test_a_done_manage_outcome_requires_a_move():
    with pytest.raises(ValidationError, match="move"):
        ManageOutcome.model_validate(_manage())

    outcome = ManageOutcome.model_validate(_manage(move=_move("none")))
    assert outcome.move is not None
    assert outcome.move.action == "none"


@pytest.mark.parametrize(
    "bad",
    [
        _move("answer", answer="Use X."),
        _move("answer", source="design.md"),
        _move("dismiss_items"),
        _move("merge"),
        _move("accept"),
        _move("abandon"),
    ],
)
def test_a_move_the_fields_do_not_support_is_invalid(bad):
    with pytest.raises(ValidationError):
        Move.model_validate(bad)


def test_the_moves_name_no_merge_accept_or_abandon():
    actions = set(get_args(Action.__value__))

    assert not {"merge", "accept", "abandon"} & actions
    assert not [a for a in actions if "merge" in a or "abandon" in a]


def test_outcome_model_for_a_manage_step_is_manage_outcome(dev):
    project_id = dev.new_project()
    dev.raise_note("Rework it", project_id=project_id)
    dev.drive()

    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_manage(project_id).id)
        assert outcome_model(step, None) is ManageOutcome


def test_an_outcome_naming_a_task_by_number_alone_fails_its_check():
    bare = DevOutcome.model_validate({"status": "done", "summary": "Finished Task 4"})
    with pytest.raises(BareTaskNumber, match="summary"):
        bare.check_task_names()
    named = {"status": "done", "summary": "Finished Plan it (#4)"}
    DevOutcome.model_validate(named).check_task_names()


def flagging(what):
    return DevOutcome, done(flags=[{"what": what, "why": "w", "suggestion": "s"}])


def planning(change):
    return ProjectPlanOutcome, done(plan_change=change)


def offering(alternative):
    move = {"action": "none", "reason": "r", "alternatives": ["Wait", alternative]}
    return ManageOutcome, done(move=move)


def managing_with_flag(what):
    flag = {"what": what, "why": "w", "suggestion": "s"}
    move = {"action": "none", "reason": "r"}
    return ManageOutcome, done(move=move, flags=[flag])


def create_op(title):
    return {"op": "create", "title": title, "description": "d", "after": None}


def edit_op(title):
    return {"op": "edit", "task_id": 4, "title": title, "description": None}


@pytest.mark.parametrize(
    ("model_and_data", "field"),
    [
        (flagging("Task 2 is blocked"), "flags[0].what"),
        (
            planning({"project": {"title": "After Task 2", "goal": "g"}}),
            "plan_change.project.title",
        ),
        (
            planning({"ops": [edit_op(None), create_op("Finish Task 2")]}),
            "plan_change.ops[1].title",
        ),
        (planning({"ops": [edit_op("Finish Task 2")]}), "plan_change.ops[0].title"),
        (offering("Fix Task 2 first"), "move.alternatives[1]"),
        (managing_with_flag("Task 2 is blocked"), "flags[0].what"),
    ],
    ids=[
        "flag",
        "project title",
        "created title",
        "edited title",
        "alternative",
        "manage flag",
    ],
)
def test_a_stored_text_naming_a_task_by_number_loads_but_is_not_accepted(
    model_and_data, field
):
    model, data = model_and_data

    outcome = model.model_validate(data)

    with pytest.raises(BareTaskNumber, match=re.escape(field)):
        outcome.check_task_names()


@pytest.mark.parametrize(
    "model_and_data",
    [
        flagging("Plan it (#4) is blocked"),
        planning({"project": {"title": "After Plan it (#4)", "goal": "g"}}),
        planning({"ops": [edit_op("Finish Plan it (#4)"), edit_op(None)]}),
        planning({"ops": [{"op": "abandon", "task_id": 4, "reason": "obsolete"}]}),
        (ManageOutcome, {"status": "needs_input", "summary": "s", "question": "q"}),
        offering("Fix Plan it (#4) first"),
    ],
    ids=["flag", "project title", "edited title", "no title", "no move", "alternative"],
)
def test_an_outcome_that_names_its_tasks_is_accepted(model_and_data):
    model, data = model_and_data

    model.model_validate(data).check_task_names()
