from github_support import open_pr
from sqlalchemy import select
from work_support import seed_levels

from core.db import transaction
from core.history import FactContext, FactRow, payload_of
from core.tools.github import (
    GitHubError,
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
    touches,
)

REPO = "robbie-sp/robot"
# Another app's Task: the GitHub Tool knows nothing of Development.
ABOUT_TASK = FactContext(principal="manager:stub", app="stub", project_id=5, task_id=6)


def request(number, *, touches_platform=False, touches_core=False):
    return PrMergeRequested(
        repo=REPO,
        pr_number=number,
        touches_platform=touches_platform,
        touches_core=touches_core,
        summary="s",
        findings=["f"],
    )


def opened(fake_github, tool, tmp_path, files):
    return open_pr(fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", files)


def facts_of(db, *types):
    rows = db.scalars(
        select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
    )
    return [(row, payload_of(row)) for row in rows]


def test_merge_gate_selection():
    assert request(1, touches_platform=True).gate() == "merge_platform_pr"
    assert request(1, touches_core=True).gate() == "merge_pr"
    assert request(1).gate() == "merge_pr"


def test_touches():
    core = "robbie-sp/robot"
    assert touches("o/other", core, ["platform/a.py"]) == (False, False)
    assert touches(core, core, ["docs/a.md"]) == (False, False)
    assert touches(core, core, ["docs/a.md", "platform/core/a.py"]) == (True, True)
    assert touches(core, core, ["apps/development/a.py"]) == (False, True)
    assert touches("Robbie-SP/Robot", core, ["platform/a.py"]) == (True, True)
    assert touches(core, "Robbie-SP/Robot", ["apps/a.py"]) == (False, True)
    assert touches(core, core, []) == (False, False)
    assert touches(core, core, ["platformx/a.py"]) == (False, False)


def test_merge_handler_success(tmp_path, engine, router, tool, fake_github):
    number = opened(fake_github, tool, tmp_path, {"apps/x.py": "x = 1\n"})
    with transaction(engine) as db:
        seed_levels(db, "stub", {"merge_pr": "act_silently"})

        assert router.submit(db, request(number), ABOUT_TASK) == "allowed"

        ((row, merged),) = facts_of(db, "PrMerged", "PrMergeFailed", "TaskCompleted")
        assert merged == PrMerged(repo=REPO, pr_number=number, touched_core=True)
        assert (row.project_id, row.task_id, row.principal) == (5, 6, "core:tools")
    assert fake_github.pr(REPO, number)["state"] == "merged"


def test_merge_handler_failure(tmp_path, engine, router, tool, fake_github):
    number = opened(fake_github, tool, tmp_path, {"x.txt": "x"})
    fake_github.refuse_next_merge("merge conflict in x.txt")
    with transaction(engine) as db:
        seed_levels(db, "stub", {"merge_pr": "act_silently"})

        router.submit(db, request(number), ABOUT_TASK)

        ((row, failed),) = facts_of(db, "PrMerged", "PrMergeFailed")
        assert isinstance(failed, PrMergeFailed)
        assert (failed.repo, failed.pr_number) == (REPO, number)
        assert "merge conflict in x.txt" in failed.error
        assert (row.project_id, row.task_id) == (5, 6)
    assert fake_github.pr(REPO, number)["state"] == "open"


def test_close_is_an_ungated_tool_call(tmp_path, engine, router, tool, fake_github):
    number = opened(fake_github, tool, tmp_path, {"x.txt": "x"})
    with transaction(engine) as db:
        close = PrCloseRequested(repo=REPO, pr_number=number)
        assert close.gate() is None

        assert router.submit(db, close, ABOUT_TASK) == "allowed"

        ((row, closed),) = facts_of(db, "PrClosed", "PrCloseFailed")
        assert closed == PrClosed(repo=REPO, pr_number=number)
        assert (row.project_id, row.task_id) == (5, 6)
    assert fake_github.pr(REPO, number)["state"] == "closed"


def test_close_failure_is_a_fact(engine, router, tool, monkeypatch):
    def github_down(*_args):
        msg = "gh: HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(tool, "pr_close", github_down)
    with transaction(engine) as db:
        router.submit(db, PrCloseRequested(repo=REPO, pr_number=3), ABOUT_TASK)

        ((_, failed),) = facts_of(db, "PrClosed", "PrCloseFailed")
        assert failed == PrCloseFailed(repo=REPO, pr_number=3, error="gh: HTTP 502")
