"""The Project review: its migration of the old closing Task, case and sequence."""

from pathlib import Path

import sqlalchemy as sa
import yaml
from manager_support import (
    base_repo,
    execute_done,
    finding,
    review_done,
    validate_done,
)
from work_support import add_tasks, create_project

from core.db import transaction
from core.work import TaskAbandonRequested, TaskRow
from development.outcomes import Answer
from development.steps import StepInput

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations/versions/0002_project_review.py"
RENAME = "UPDATE tasks SET task_type = :to WHERE task_type = :from_"
CASE = ROOT / "evals/review-cross-task-duplication/case.yaml"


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


def test_a_new_project_has_no_closing_task_and_reviews_after_its_last_task(dev):
    project_id = dev.project_at_review()

    assert [t.closing for t in dev.tasks(project_id)] == [False]
    step = dev.latest_project_step(project_id)
    assert (step.kind, step.task_id, step.state) == ("review", None, "pending")


def test_the_review_context_lists_the_files_and_the_ledgers(dev, tmp_path):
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
    step = dev.latest_project_step(project_id)
    assert step.kind == "review"

    work = base_repo(tmp_path / "work")
    with dev.tx() as db:
        prompt = (
            dev.services.apps["development"]
            .runtime.sessions.spec(db, step, work, tmp_path / "outcome.json")
            .prompt
        )

    assert "## Merged changes" in prompt
    assert "src/one.py" in prompt
    assert "platform/check deep" in prompt


def test_the_whole_sequence_ends_at_the_gate_with_no_pull_request(dev):
    """review → gate → plan Step → Tasks, and no Task for the review itself."""
    project_id = dev.project_at_review()

    dev.finish_step(
        dev.latest_project_step(project_id).id,
        review_done(["A near-duplicate helper"]),
    )
    dev.drive()

    assert dev.payloads("PrMergeRequested") == []
    note = dev.open_note(kind="review", project_id=project_id)
    assert "A near-duplicate helper" in note.body_md
    assert [t.closing for t in dev.tasks(project_id)] == [False]


def test_the_cross_task_duplication_case_is_well_formed():
    case = yaml.safe_load(CASE.read_text())
    assert case["name"] == "review-cross-task-duplication"
    assert {"name", "covers", "origin", "notes", "plant", "expect"} <= set(case)
    # Two Tasks, each adding a similar helper: neither diff alone shows it.
    assert len(case["plant"]["tasks"]) == 2
    assert case["expect"]["lens"] == "quality"
    assert case["expect"]["disposition"] == "recommendation"
    assert case["expect"]["proposes_pitfall"]
    assert case["expect"]["invisible_to_a_light_review"] is True


def test_the_review_reads_only_what_merged(dev):
    """An abandoned Task's PR is not in the base branch the review reads."""
    task_id, _number = dev.task_validating(files={"src/one.py": "ONE = 1\n"})
    project_id = dev.task(task_id).project_id
    dev.owner(TaskAbandonRequested(task_id=task_id, reason="Not needed"))
    dev.drive()
    with dev.tx() as db:
        dev.manager.start_step(db, "review", project_id, None, StepInput())
    dev.drive()
    step = dev.latest_project_step(project_id)
    assert step.kind == "review"

    with dev.tx() as db:
        changed = dev.services.apps["development"].runtime.sessions.project_changes(
            db, step
        )

    assert changed == ([], [])
