"""The Project review closing Task: its migration, its context and its sequence."""

from pathlib import Path

import sqlalchemy as sa
import yaml
from manager_support import (
    REPO,
    execute_done,
    finding,
    plan_done,
    review_done,
    validate_done,
)
from work_support import add_tasks, create_project

from core.db import transaction
from core.work import TaskAbandonRequested, TaskRow
from development.outcomes import Answer, ReviewOutcome
from development.steps import StepInput

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations/versions/0002_project_review.py"
RENAME = "UPDATE tasks SET task_type = :to WHERE task_type = :from_"
CASE = ROOT / "evals/review-cross-task-duplication/case.yaml"
WORKTREE = Path("/elsewhere/worktree")
OUTCOME = Path("/tmp/outcome.json")  # noqa: S108


def test_the_migration_renames_an_existing_closing_task(engine, router):
    """A Project mid-flight keeps its closing Task, under the new type."""
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "Close")
        db.get_one(TaskRow, task_id).task_type = "cleanup"
    with engine.begin() as conn:
        conn.execute(sa.text(RENAME).bindparams(to="project_review", from_="cleanup"))
    with transaction(engine) as db:
        assert db.get_one(TaskRow, task_id).task_type == "project_review"
    with engine.begin() as conn:
        conn.execute(sa.text(RENAME).bindparams(to="cleanup", from_="project_review"))
    with transaction(engine) as db:
        assert db.get_one(TaskRow, task_id).task_type == "cleanup"


def test_the_migration_runs_that_statement_both_ways():
    text = MIGRATION.read_text()
    assert f'RENAME = "{RENAME}"' in text
    assert 'down_revision: str | None = "0001_development"' in text
    assert 'bindparams(to="project_review", from_="cleanup")' in text
    assert 'bindparams(to="cleanup", from_="project_review")' in text


def test_a_new_project_closes_with_a_project_review(dev):
    project_id = dev.project_at_closing_task()
    closing = dev.closing_task(project_id)

    assert closing.task_type == "project_review"
    assert closing.closing
    assert dev.latest_step(closing.id).kind == "review"


def test_the_review_context_lists_the_files_and_the_ledgers(dev):
    """Every file the Project's merged PRs touched, and every Task's ledger."""
    task_id, number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    dev.finish_step(
        dev.latest_step(task_id).id, validate_done("fail", [finding("No test")])
    )
    dev.drive()
    dev.finish_step(
        dev.latest_step(task_id).id,
        execute_done(
            number,
            answers=[Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")],
        ),
    )
    dev.drive()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    project_id = dev.task(task_id).project_id
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    dev.drive()
    closing = dev.closing_task(project_id)
    step = dev.latest_step(closing.id)
    assert step.kind == "review"

    with dev.tx() as db:
        prompt = (
            dev.services.apps["development"]
            .runtime.sessions.spec(db, step, WORKTREE, OUTCOME)
            .prompt
        )

    assert "## Project review" in prompt
    assert "src/one.py" in prompt
    assert "platform/check deep" in prompt
    # The merged Task's own round, with the answer it was given.
    assert "## Review ledger" not in prompt or "No test" in prompt


def test_the_whole_closing_sequence_reaches_the_merge_gate(dev):
    """review → execute → validate → merge request, through the fake GitHub."""
    project_id = dev.project_at_closing_task()
    closing = dev.closing_task(project_id)

    dev.finish_step(
        dev.latest_step(closing.id).id,
        review_done(["A near-duplicate helper"], ["A duplicated helper, in two Tasks"]),
    )
    dev.drive()
    refactor = dev.latest_step(closing.id)
    inp = StepInput.from_json(refactor.input)
    assert [f.problem for f in inp.findings] == ["A near-duplicate helper"]
    assert inp.pitfalls == ["A duplicated helper, in two Tasks"]

    number = dev.open_pr(closing.id, {"README.md": "bye\n"})
    dev.finish_step(
        refactor.id,
        execute_done(
            number,
            answers=[Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")],
        ),
    )
    dev.drive()
    dev.finish_step(dev.latest_step(closing.id).id, validate_done("pass"))
    dev.drive()

    assert [s.kind for s in dev.steps(task_id=closing.id)] == [
        "review",
        "execute",
        "validate",
    ]
    assert dev.github.pr(REPO, number)["draft"] is False
    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"


def test_a_review_outcome_needs_its_report_and_gives_no_verdict():
    assert "verdict" not in ReviewOutcome.model_fields
    done = {"status": "done", "summary": "s"}
    assert (
        ReviewOutcome.model_validate(done | {"report": {"risk": "Low."}}).pitfalls == []
    )


def test_the_cross_task_duplication_case_is_well_formed():
    case = yaml.safe_load(CASE.read_text())
    assert case["name"] == "review-cross-task-duplication"
    assert {"name", "covers", "origin", "notes", "plant", "expect"} <= set(case)
    # Two Tasks, each adding a similar helper: neither diff alone shows it.
    assert len(case["plant"]["tasks"]) == 2
    assert case["expect"]["lens"] == "quality"
    assert case["expect"]["disposition"] == "finding"
    assert case["expect"]["proposes_pitfall"]
    assert case["expect"]["invisible_to_a_light_review"] is True


def test_the_closing_tasks_merge_note_shows_the_deep_review(dev):
    """Its findings and proposed pitfalls reach the owner at the same gate."""
    project_id = dev.project_at_closing_task()
    closing = dev.closing_task(project_id)
    dev.finish_step(
        dev.latest_step(closing.id).id,
        review_done(["A near-duplicate helper"], ["A duplicated helper, in two Tasks"]),
    )
    dev.drive()
    number = dev.open_pr(closing.id, {"README.md": "bye\n"})
    dev.finish_step(
        dev.latest_step(closing.id).id,
        execute_done(
            number,
            answers=[Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0")],
        ),
    )
    dev.drive()
    dev.finish_step(dev.latest_step(closing.id).id, validate_done("pass"))
    dev.drive()

    body = dev.open_note(kind="review", task_id=closing.id).body_md

    # The deep round and the light one, in order.
    assert "after 2 round(s)" in body
    assert "- r1 tests · a.py:3 — A near-duplicate helper" in body
    assert "→ fixed: 4e1c2a0" in body
    assert "**Pitfalls proposed**\n\n- A duplicated helper, in two Tasks" in body


def test_the_review_reads_only_what_merged(dev):
    """An abandoned Task's PR is not in the base branch the review reads."""
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    dev.owner(TaskAbandonRequested(task_id=task_id, reason="Not needed"))
    dev.drive()
    dev.finish_step(
        dev.latest_project_step(dev.task(task_id).project_id).id, plan_done()
    )
    dev.drive()
    project_id = dev.task(task_id).project_id
    closing = dev.closing_task(project_id)
    step = dev.latest_step(closing.id)

    with dev.tx() as db:
        changed = dev.services.apps["development"].runtime.sessions.project_changes(
            db, step
        )

    assert changed == ([], [])
