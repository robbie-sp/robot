"""The base branch's checks: red and green per repository, and what waits on it."""

import manager_support
import pytest
from manager_support import REPO

from core.tools.github import GitHubError
from core.work import split
from development import base_checks
from development.github_reader import GitHubReader


def main_checks(dev, **checks):
    """Set the checks of the latest commit of `main`; a second call is a rerun."""
    dev.github.set_branch_checks(REPO, "main", checks)


def is_red(dev):
    with dev.tx() as db:
        return base_checks.is_red(db, REPO, "main")


def base_items(dev):
    return [
        (item.external_id, item.body, item.url)
        for item in dev.payloads("ItemArrived")
        if item.kind in base_checks.BASE_KINDS
    ]


def test_a_failed_check_on_main_records_the_repository_red(dev):
    dev.new_project()
    main_checks(dev, tests="failure", lint="success", gate="failure")

    dev.sweep()

    ((external_id, body, url),) = base_items(dev)
    assert external_id == f"{REPO}:main:base_red:tip-main:0"
    assert body.startswith(f"[tests](https://github.com/{REPO}/actions/runs/")
    assert "), [gate](" in body
    assert "lint" not in body
    assert url == f"https://github.com/{REPO}/commit/tip-main"
    assert is_red(dev)


@pytest.mark.parametrize("red", [False, True])
@pytest.mark.parametrize(
    "checks",
    [
        pytest.param({"tests": "cancelled"}, id="cancelled"),
        pytest.param({"tests": None}, id="running"),
        pytest.param({"lint": "success", "tests": None}, id="one-still-running"),
        pytest.param({}, id="no-checks"),
    ],
)
def test_a_cancelled_or_running_check_changes_nothing(dev, red, checks):
    dev.new_project()
    if red:
        main_checks(dev, tests="failure")
        dev.sweep()
    before = base_items(dev)

    main_checks(dev, **checks)
    dev.sweep()

    assert base_items(dev) == before
    assert is_red(dev) is red


def test_green_needs_every_check_of_the_latest_commit(dev):
    dev.new_project()
    main_checks(dev, tests="failure")
    dev.sweep()
    main_checks(dev, lint="success", tests="cancelled")
    dev.sweep()
    assert is_red(dev)

    main_checks(dev, lint="success", tests="success")
    dev.sweep()

    ((red_row, _),) = [
        (row, item)
        for row, item in dev.facts("ItemArrived")
        if item.kind == base_checks.RED_KIND
    ]
    external_id, body, _ = base_items(dev)[-1]
    assert external_id == f"{REPO}:main:base_green:tip-main:{red_row.id}"
    assert body == "Every check passed."
    assert not is_red(dev)


def test_a_rerun_flips_the_same_commit_each_time(dev):
    dev.new_project()
    for conclusion in ("failure", "success", "failure"):
        main_checks(dev, tests=conclusion)
        dev.sweep()

    kinds = [external_id.split(":")[2] for external_id, _, _ in base_items(dev)]
    assert kinds == ["base_red", "base_green", "base_red"]
    assert is_red(dev)


@pytest.mark.real_git
def test_a_run_still_going_keeps_a_red_main_red(dev):
    """A job that `needs:` others has no check run until they finish."""
    dev.new_project()
    dev.github.add_branch_check(REPO, "main", "tests", "failure")
    dev.sweep()

    dev.github.add_branch_check(REPO, "main", "lint", "success", suite=2)
    dev.github.add_suite(REPO, "main", 1, "completed", "cancelled")
    dev.github.add_suite(REPO, "main", 2, "in_progress")
    dev.sweep()

    assert is_red(dev)


def test_the_base_is_read_before_the_pull_requests(dev):
    task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "alice", "hi")
    main_checks(dev, tests="failure")

    with dev.tx() as db:
        result = GitHubReader().read(db, dev.services)

    assert [(batch.project_id, batch.task_id) for batch in result.batches] == [
        (None, None),
        (dev.task(task_id).project_id, task_id),
    ]


def test_a_base_github_fails_to_read_is_reported_and_the_prs_still_read(
    dev, monkeypatch
):
    _, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "alice", "hi")

    def github_down(*_args):
        msg = "gh: HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "branch_checks", github_down)
    with dev.tx() as db:
        result = GitHubReader().read(db, dev.services)

    assert result.errors == [f"{REPO}@main: gh: HTTP 502"]
    (batch,) = result.batches
    assert [item.body for item in batch.items] == ["hi"]


def startable(dev):
    with dev.tx() as db:
        return [step.id for step in split(db, dev.services.apps, 9, draining=False)[0]]


def test_only_execute_waits_while_main_is_red(dev):
    execute = dev.latest_step(dev.task_executing())
    plan = dev.latest_project_step(dev.new_project())
    main_checks(dev, tests="failure")
    dev.sweep()
    dev.drive()

    assert (execute.kind, plan.kind) == ("execute", "plan")
    assert startable(dev) == [plan.id]

    main_checks(dev, tests="success")
    dev.sweep()
    dev.drive()

    assert startable(dev) == [execute.id, plan.id]


def test_a_red_repository_leaves_another_alone(dev, monkeypatch):
    other = "o/other"
    dev.github.create_repo(other, {})
    dev.services.apps["development"].runtime.config.repos.append(other)
    with monkeypatch.context() as patch:
        patch.setattr(manager_support, "REPO", other)
        execute = dev.latest_step(dev.task_executing())
    dev.new_project()
    main_checks(dev, tests="failure")
    dev.sweep()
    dev.drive()

    assert is_red(dev)
    assert execute.id in startable(dev)
