"""Core derives a merge's gate from the PR itself, not from the Manager's word."""

import pytest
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
from core.history import FactRow
from core.route import RequestRow
from core.tools.github import GitHubError, MergeRequestMismatch, PrMergeRequested
from core.work import TaskPrRecorded

REPO = "robbie-sp/robot"


@pytest.fixture
def pr_task(tmp_path, engine, router, tool, fake_github):
    """A Task whose recorded PR changes `platform/`; returns (task_id, number)."""
    with transaction(engine) as db:
        project_id = create_project(db, router)
        (task_id,) = add_tasks(db, router, project_id, "One")
        start_step(db, router, project_id, task_id=task_id)
        number = open_pr(
            fake_github,
            tool,
            REPO,
            tmp_path / "wt",
            "dev/p/1-one",
            {"docs/a.md": "a\n", "platform/core/a.py": "a = 1\n"},
        )
        append_fact(
            db,
            TaskPrRecorded(task_id=task_id, pr_number=number, pr_url="u"),
            project_id,
            task_id,
        )
        seed_levels(
            db,
            "development",
            {"merge_pr": "act_silently", "merge_platform_pr": "always_ask"},
        )
    return task_id, number


def merge(task_id, number, *, repo=REPO, touches_platform=True, touches_core=True):
    return PrMergeRequested(
        task_id=task_id,
        repo=repo,
        pr_number=number,
        touches_platform=touches_platform,
        touches_core=touches_core,
        summary="s",
        findings=[],
    )


def requests(db):
    return list(
        db.scalars(select(FactRow.type).where(FactRow.type == "PrMergeRequested"))
    )


def test_truthful_platform_merge_is_held_at_the_pinned_gate(engine, router, pr_task):
    task_id, number = pr_task
    with transaction(engine) as db:
        assert router.submit(db, merge(task_id, number), MANAGER) == "held"
        (held,) = db.scalars(
            select(RequestRow).where(RequestRow.type == "PrMergeRequested")
        )
        assert held.gate == "merge_platform_pr"


def test_manager_lying_about_platform_is_rejected(engine, router, pr_task, fake_github):
    task_id, number = pr_task
    with transaction(engine) as db:
        with pytest.raises(MergeRequestMismatch, match="platform"):
            router.submit(
                db,
                merge(task_id, number, touches_platform=False, touches_core=False),
                MANAGER,
            )
        assert requests(db) == []
    assert fake_github.pr(REPO, number)["state"] == "open"


def test_merge_of_another_pr_is_rejected(engine, router, pr_task):
    task_id, number = pr_task
    with transaction(engine) as db:
        with pytest.raises(MergeRequestMismatch, match="PR"):
            router.submit(db, merge(task_id, number + 1), MANAGER)
        with pytest.raises(MergeRequestMismatch, match="PR"):
            router.submit(db, merge(task_id, number, repo="robbie-sp/other"), MANAGER)
        assert requests(db) == []


def test_merge_check_reads_files_from_github(
    engine, router, pr_task, monkeypatch, tool
):
    task_id, number = pr_task

    def github_down(*_args):
        msg = "HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(tool, "pr_files", github_down)
    with transaction(engine) as db:
        with pytest.raises(GitHubError, match="502"):
            router.submit(db, merge(task_id, number), MANAGER)
        assert requests(db) == []
