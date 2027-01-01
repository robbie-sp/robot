"""A Project review Step's Session: its context, outcome and prompt."""

import pytest
from manager_support import (
    FULL_CHECK,
    base_repo,
    recommendation,
    report,
    review_done,
    validate_done,
)

from core.work import StepRow
from core.work.sessions.app import OutcomeInvalid
from development.context import _contract
from development.models import DevTaskRow
from development.outcomes import (
    Dropped,
    FullCheck,
    ProjectReviewOutcome,
    outcome_model,
)
from development.steps import StepInput, step_extensions


def merged_project(dev, tmp_path):
    """A Project whose one Task merged: its first review Step is pending."""
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    project_id = dev.task(task_id).project_id
    assert dev.latest_project_step(project_id).kind == "review"
    return project_id


def start_project_review(dev, project_id):
    with dev.tx() as db:
        dev.manager.start_step(db, "review", project_id, None, StepInput())
    dev.drive()
    step = dev.latest_project_step(project_id)
    assert step.kind == "review"
    return step


def test_the_context_lists_merged_files_and_no_task(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    step = dev.latest_project_step(project_id)
    work = base_repo(tmp_path / "work")

    with dev.tx() as db:
        spec = dev.services.apps["development"].runtime.sessions.spec(
            db, step, work, tmp_path / "outcome.json"
        )
    prompt = spec.prompt
    assert "## Merged changes" in prompt
    assert "src/one.py" in prompt
    assert "## This Task" not in prompt
    assert "- mode: deep" in prompt
    assert "all seven" in prompt
    assert '"verdict": "pass" | "fail"' in prompt
    assert '"recommendations": [RECOMMENDATION]' in prompt
    assert "RECOMMENDATION is:" in prompt
    assert "ROBOT_DOCUMENT_DIR" not in prompt.split("## Outcome contract")[0]
    # The lens agents, and no document directory.
    assert list(spec.env) == ["PI_SUBAGENT_EXTRA_AGENT_DIRS"]
    assert [p.name for p in spec.system_prompt_files] == [
        "AGENTS.md",
        "common.md",
        "project-review.md",
    ]
    assert all(p.is_file() for p in spec.system_prompt_files)
    assert any(p.name == "pi-subagents" for p in spec.extensions)
    assert any(p.name == "pi-subagents" for p in step_extensions("review"))


def test_the_project_review_step_changes_no_file_and_opens_no_pull_request(
    dev, tmp_path
):
    project_id = merged_project(dev, tmp_path)
    step = dev.latest_project_step(project_id)
    work = base_repo(tmp_path / "work")

    with dev.tx() as db:
        spec = dev.services.apps["development"].runtime.sessions.spec(
            db, step, work, tmp_path / "outcome.json"
        )
    text = (spec.system_prompt_files[2]).read_text()
    assert "change no file and open no pull request" in text
    assert '"pr_number"' not in spec.prompt


def test_a_task_validate_step_still_reads_no_merged_files(dev, tmp_path):
    task_id, _ = dev.task_validating()
    step = dev.latest_step(task_id)
    work, outcome = base_repo(tmp_path / "work"), tmp_path / "outcome.json"
    with dev.tx() as db:
        sessions = dev.services.apps["development"].runtime.sessions
        assert sessions.project_changes(db, step) == ([], [])
        assert "- mode: light" in sessions.spec(db, step, work, outcome).prompt


def test_the_project_review_contract_is_the_review_shape():
    contract = _contract(StepRow(task_id=None, kind="review"))
    assert '"verdict"' in contract
    assert '"recommendations"' in contract
    assert '"plan_change"' not in contract
    assert '"findings"' not in contract


def test_a_project_review_outcome_is_checked_as_a_pass_needs_the_check(dev):
    step = StepRow(task_id=None, kind="review")
    assert outcome_model(step, None) is ProjectReviewOutcome
    with dev.tx() as db:
        sessions = dev.services.apps["development"].runtime.sessions
        bad = review_done().model_copy(
            update={
                "check": FullCheck(command="platform/check", exit_code=1, summary="x")
            }
        )
        with pytest.raises(OutcomeInvalid, match="exit 0"):
            sessions.parse_outcome(db, step, bad.model_dump(mode="json"))


def test_a_done_project_review_step_leaves_validate_failures_alone(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    before = {
        t.id: dev.get(DevTaskRow, t.id).validate_failures for t in dev.tasks(project_id)
    }
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, review_done(["Gap"]))
    after = {
        t.id: dev.get(DevTaskRow, t.id).validate_failures for t in dev.tasks(project_id)
    }
    assert before == after


def project_prompt(dev, project_id, tmp_path):
    """The prompt of the Project's latest Step, ledger and all."""
    sessions = dev.services.apps["development"].runtime.sessions
    work = base_repo(tmp_path / "work")
    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_project_step(project_id).id)
        return sessions.spec(db, step, work, tmp_path / "outcome.json").prompt


def finish_round(dev, project_id, problem, rec_id, *, dropped=()):
    """Finish the Project's latest review Step as a failed round."""
    dev.finish_step(
        dev.latest_project_step(project_id).id,
        ProjectReviewOutcome(
            check=FULL_CHECK,
            status="done",
            summary=f"Round: {problem}",
            verdict="fail",
            observations=[f"{problem}, observed"],
            recommendations=[
                recommendation(problem, rec_id=rec_id, path="a.py", line=3)
            ],
            dropped=list(dropped),
            report=report(),
        ),
    )
    dev.drive()


def test_a_second_round_renders_the_first_rounds_ledger(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    claim = Dropped(
        lens="correctness",
        path="a.py",
        claim="off by one",
        reason="the loop is exclusive",
    )
    finish_round(dev, project_id, "No test", "1:1", dropped=[claim])
    start_project_review(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert "## Review ledger" in prompt
    assert "- observed: No test, observed" in prompt
    assert "- recommended: [1:1] change · a.py:3 — No test" in prompt
    assert (
        "- dropped: correctness · a.py claimed 'off by one' — "
        "refuted: the loop is exclusive"
    ) in prompt


def test_a_first_round_renders_no_ledger(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)

    assert "## Review ledger" not in project_prompt(dev, project_id, tmp_path)


def test_the_ledger_holds_only_this_projects_review_rounds(dev, tmp_path):
    other_id = merged_project(dev, tmp_path)
    finish_round(dev, other_id, "Other project's problem", "o:1")

    project_id = merged_project(dev, tmp_path)
    assert project_id != other_id
    finish_round(dev, project_id, "Own problem", "p:1")
    start_project_review(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert "Own problem" in prompt
    assert "Other project's problem" not in prompt


def test_rounds_render_in_step_order(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)
    finish_round(dev, project_id, "First problem", "r1:1")
    start_project_review(dev, project_id)
    finish_round(dev, project_id, "Second problem", "r2:1")
    start_project_review(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)
    assert prompt.index("[r1:1]") < prompt.index("[r2:1]")
