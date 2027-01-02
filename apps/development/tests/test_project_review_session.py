"""A Project review Step's Session: its context, outcome and prompt."""

import pytest
from manager_support import (
    FULL_CHECK,
    base_repo,
    execute_done,
    finding,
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
    Answer,
    Dropped,
    Flag,
    FullCheck,
    ProjectReviewOutcome,
    outcome_model,
)
from development.steps import StepInput, step_extensions


def merged_project(dev, tmp_path, **fields):
    """A Project whose one Task merged: its first review Step is pending.

    `fields` go to the outcome of that Task's validate Step.
    """
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass", **fields))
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


def prompt_of(dev, step_id, directory):
    """The prompt of a Step's Session, worked in a new `directory`."""
    sessions = dev.services.apps["development"].runtime.sessions
    work = base_repo(directory / "work")
    with dev.tx() as db:
        step = db.get_one(StepRow, step_id)
        return sessions.spec(db, step, work, directory / "outcome.json").prompt


def project_prompt(dev, project_id, tmp_path):
    """The prompt of the Project's latest Step, ledger and all."""
    return prompt_of(dev, dev.latest_project_step(project_id).id, tmp_path)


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


def deferred_to_review(problem, finding_id):
    """The `deferred` field of a validate outcome holding one observation."""
    return [finding(problem, finding_id=finding_id)]


def deferring_project(dev):
    """A Project of two merged Tasks whose validate rounds deferred observations.

    One failed a round, answered it and passed a second; Two passed at once.
    Return the ids of the Project, One and Two.
    """
    one, number = dev.task_validating(titles=("One", "Two"))
    project_id = dev.task(one).project_id
    two = dev.build_tasks(project_id)[1].id
    claim = Dropped(lens="correctness", path="a.py", claim="A claim", reason="A reason")
    dev.finish_step(
        dev.latest_step(one).id,
        validate_done(
            "fail",
            [finding("Must fix this")],
            deferred=deferred_to_review("First kept", "1:r1:2"),
            dropped=[claim],
        ),
    )
    dev.drive()
    answer = Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")
    dev.finish_step(dev.latest_step(one).id, execute_done(number, [answer]))
    dev.drive()
    dev.finish_step(
        dev.latest_step(one).id,
        validate_done("pass", deferred=deferred_to_review("Second kept", "1:r2:1")),
    )
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=one).id, "approve")
    dev.drive()
    dev.task_to_merge(
        two,
        validated=validate_done(
            "pass", deferred=deferred_to_review("Third kept", "2:r1:1")
        ),
    )
    dev.answer(dev.open_note(kind="review", task_id=two).id, "approve")
    dev.drive()
    assert dev.latest_project_step(project_id).kind == "review"
    return project_id, one, two


def section(prompt, title):
    """The body of the prompt's section headed `title`."""
    return prompt.split(f"\n\n## {title}\n")[1].split("\n\n## ")[0]


def test_the_review_lists_what_each_merged_task_deferred(dev, tmp_path):
    project_id, one, two = deferring_project(dev)

    prompt = project_prompt(dev, project_id, tmp_path)

    assert section(prompt, "Deferred observations") == (
        f"- One (#{one}):\n"
        "  - [1:r1:2] tests · a.py:3 — First kept\n"
        "    evidence: a.py:3 asserts nothing\n"
        "    fix: Assert the behaviour\n"
        "  - [1:r2:1] tests · a.py:3 — Second kept\n"
        "    evidence: a.py:3 asserts nothing\n"
        "    fix: Assert the behaviour\n"
        f"- Two (#{two}):\n"
        "  - [2:r1:1] tests · a.py:3 — Third kept\n"
        "    evidence: a.py:3 asserts nothing\n"
        "    fix: Assert the behaviour"
    )
    assert (
        prompt.index("## Merged changes")
        < prompt.index("## Deferred observations")
        < prompt.index("## Working documents")
    )


def test_the_rest_of_a_tasks_rounds_stays_out_of_the_review(dev, tmp_path):
    project_id, _one, _two = deferring_project(dev)

    prompt = project_prompt(dev, project_id, tmp_path)

    for text in ("Must fix this", "4e1c2a0", "A claim", "A reason", "Round validate"):
        assert text not in prompt


def test_an_abandoned_task_and_another_project_defer_nothing(dev, tmp_path):
    deferring_project(dev)
    task_id, _number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    dev.finish_step(
        dev.latest_step(task_id).id,
        validate_done("pass", deferred=deferred_to_review("Given up", "3:r1:1")),
    )
    dev.drive()
    dev.owner_abandons_task(task_id)
    step = start_project_review(dev, project_id)

    prompt = prompt_of(dev, step.id, tmp_path)

    assert "## Deferred observations" not in prompt


def test_a_second_round_has_the_full_list_and_its_ledger(dev, tmp_path):
    project_id, _one, _two = deferring_project(dev)
    finish_round(dev, project_id, "No test", "1:1")
    start_project_review(dev, project_id)

    prompt = project_prompt(dev, project_id, tmp_path)

    deferred = section(prompt, "Deferred observations")
    assert all(f"[{i}]" in deferred for i in ("1:r1:2", "1:r2:1", "2:r1:1"))
    assert "[1:1]" in section(prompt, "Review ledger")


def test_only_the_project_review_lists_deferred_observations(dev, tmp_path):
    project_id, _one, two = deferring_project(dev)
    validate = next(s for s in dev.steps(task_id=two) if s.kind == "validate")
    plan = next(s for s in dev.project_steps(project_id) if s.kind == "plan")

    for step in (validate, plan):
        prompt = prompt_of(dev, step.id, tmp_path / step.kind)

        assert "## Deferred observations" not in prompt


def test_a_review_with_nothing_deferred_has_no_section(dev, tmp_path):
    project_id = merged_project(dev, tmp_path)

    prompt = project_prompt(dev, project_id, tmp_path)

    assert "## Deferred observations" not in prompt


@pytest.mark.parametrize(
    "stored",
    [
        # From before findings were structured.
        {"status": "done", "verdict": "fail", "findings": ["an old text"]},
        {
            "status": "needs_input",
            "question": "Which?",
            "deferred": [
                finding("First kept", finding_id="1:r1:2").model_dump(mode="json")
            ],
        },
        None,
    ],
    ids=["old-shape", "stopped-with-a-question", "no-result"],
)
def test_a_round_that_deferred_nothing_usable_is_skipped(dev, tmp_path, stored):
    project_id, one, _two = deferring_project(dev)
    first = next(s for s in dev.steps(task_id=one) if s.kind == "validate")
    with dev.tx() as db:
        db.get_one(StepRow, first.id).result = stored

    prompt = project_prompt(dev, project_id, tmp_path)

    assert "[1:r1:2]" not in prompt
    assert "[1:r2:1]" in prompt


def test_an_observations_text_cannot_open_a_section(dev, tmp_path):
    project_id = merged_project(
        dev, tmp_path, deferred=deferred_to_review("Two lines\n## Step", "1:r1:1")
    )

    prompt = project_prompt(dev, project_id, tmp_path)

    assert "Two lines" in prompt
    assert prompt.splitlines().count("## Step") == 1


def test_the_review_is_given_the_roadmap_items_no_task_wrote(dev, tmp_path):
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    project_id = dev.task(task_id).project_id
    flag = Flag(what="A thing.", why="It matters.", suggestion="Do it.")
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass", flags=[flag]))
    dev.drive()
    dev.manage(project_id, "none", "Outside.", roadmap=["Lock the port."])
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()

    roadmap_section = section(
        project_prompt(dev, project_id, tmp_path), "Roadmap items"
    )

    assert "- Lock the port." in roadmap_section
    assert "Recommend one Task" in roadmap_section
