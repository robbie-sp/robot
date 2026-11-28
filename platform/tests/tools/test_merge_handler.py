from github_support import open_pr
from sqlalchemy import select
from work_support import (
    MANAGER,
    add_tasks,
    append_fact,
    create_project,
    seed_levels,
    start_step,
)

from core.db import transaction
from core.history import FactRow, payload_of
from core.tools.github import (
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
    touches,
)
from core.work import StepDone, TaskCompleted, TaskPrRecorded, TaskRow

REPO = "robbie-sp/robot"


def request(task_id, number, *, touches_platform=False, touches_core=False):
    return PrMergeRequested(
        task_id=task_id,
        repo=REPO,
        pr_number=number,
        touches_platform=touches_platform,
        touches_core=touches_core,
        summary="s",
        findings=["f"],
    )


def record_pr(db, fake_github, tool, tmp_path, task_id, files):  # noqa: PLR0913, PLR0917
    """Open a PR changing `files` and record it on the Task; return its number."""
    task = db.get_one(TaskRow, task_id)
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", files)
    append_fact(
        db,
        TaskPrRecorded(task_id=task_id, pr_number=number, pr_url="u"),
        task.project_id,
        task_id,
    )
    return number


def facts_of(db, *types):
    rows = db.scalars(
        select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
    )
    return [payload_of(row) for row in rows]


def test_merge_gate_selection():
    assert request(1, 1, touches_platform=True).gate() == "merge_platform_pr"
    assert request(1, 1, touches_core=True).gate() == "merge_pr"
    assert request(1, 1).gate() == "merge_pr"


def test_touches():
    core = "robbie-sp/robot"
    assert touches("o/other", core, ["platform/a.py"]) == (False, False)
    assert touches(core, core, ["docs/a.md"]) == (False, False)
    assert touches(core, core, ["docs/a.md", "platform/core/a.py"]) == (True, True)
    assert touches(core, core, ["apps/development/a.py"]) == (False, True)
    assert touches(core, core, []) == (False, False)
    assert touches(core, core, ["platformx/a.py"]) == (False, False)


def test_merge_handler_success(tmp_path, engine, router, tool, fake_github):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        seed_levels(db, "development", {"merge_pr": "act_silently"})
        number = record_pr(
            db, fake_github, tool, tmp_path, task_id, {"apps/x.py": "x = 1\n"}
        )

        outcome = router.submit(
            db, request(task_id, number, touches_core=True), MANAGER
        )

        assert outcome == "allowed"
        assert facts_of(db, "PrMerged", "TaskCompleted") == [
            PrMerged(task_id=task_id, pr_number=number),
            TaskCompleted(task_id=task_id, pr_number=number, touched_core=True),
        ]
        assert db.get_one(TaskRow, task_id).state == "done"
        completed = db.scalars(
            select(FactRow).where(FactRow.type == "TaskCompleted")
        ).one()
        assert (completed.project_id, completed.task_id, completed.principal) == (
            project_id,
            task_id,
            "core:tools",
        )
    assert fake_github.pr(REPO, number)["state"] == "merged"


def test_merge_handler_failure(tmp_path, engine, router, tool, fake_github):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        seed_levels(db, "development", {"merge_pr": "act_silently"})
        number = record_pr(db, fake_github, tool, tmp_path, task_id, {"x.txt": "x"})
        fake_github.refuse_next_merge("merge conflict in x.txt")

        router.submit(db, request(task_id, number), MANAGER)

        (failed,) = facts_of(db, "PrMergeFailed")
        assert isinstance(failed, PrMergeFailed)
        assert (failed.task_id, failed.pr_number) == (task_id, number)
        assert "merge conflict in x.txt" in failed.error
        assert not facts_of(db, "PrMerged", "TaskCompleted")
        assert db.get_one(TaskRow, task_id).state == "active"


def test_merge_request_resets_validate_failures(
    tmp_path, engine, router, tool, fake_github
):
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        step_id = start_step(db, router, project_id, task_id=task_id, kind="validate")
        number = record_pr(db, fake_github, tool, tmp_path, task_id, {"x.txt": "x"})
        append_fact(
            db,
            StepDone(step_id=step_id, result={"status": "done", "verdict": "fail"}),
            project_id,
            task_id,
        )
        task = db.get_one(TaskRow, task_id)
        assert task.validate_failures == 1
        seed_levels(db, "development", {"merge_pr": "always_ask"})

        outcome = router.submit(db, request(task_id, number), MANAGER)

        assert outcome == "held"
        assert task.validate_failures == 0
