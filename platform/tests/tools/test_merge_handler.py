import pytest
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
    Touched,
    touches,
)

REPO = "robbie-sp/robot"
# Another app's Task: the GitHub Tool knows nothing of Development.
ABOUT_TASK = FactContext(principal="manager:stub", app="stub", project_id=5, task_id=6)


def request(
    number, *, touches_platform=False, touches_manifest=False, touches_core=False
):
    return PrMergeRequested(
        repo=REPO,
        pr_number=number,
        touches_platform=touches_platform,
        touches_manifest=touches_manifest,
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
    assert request(1, touches_manifest=True).gate() == "merge_platform_pr"
    assert request(1, touches_core=True).gate() == "merge_pr"
    assert request(1).gate() == "merge_pr"


def test_a_merge_logged_without_the_manifest_flag_loads():
    logged = {"repo": REPO, "pr_number": 1, "summary": "s", "findings": []}

    old = PrMergeRequested.model_validate(logged)

    assert (old.touches_manifest, old.gate()) == (False, "merge_pr")


CORE = "robbie-sp/robot"
NOTHING = Touched(platform=False, manifest=False, core=False)
APP = Touched(platform=False, manifest=False, core=True)
PLATFORM = Touched(platform=True, manifest=False, core=True)
MANIFEST = Touched(platform=False, manifest=True, core=True)
BOTH = Touched(platform=True, manifest=True, core=True)


@pytest.mark.parametrize(
    ("repo", "core_repo", "files", "touched"),
    [
        ("o/other", CORE, ["platform/a.py"], NOTHING),
        ("o/other", CORE, ["apps/development/manifest.yaml"], NOTHING),
        (CORE, CORE, [], NOTHING),
        (CORE, CORE, ["docs/a.md"], NOTHING),
        (CORE, CORE, ["platformx/a.py"], NOTHING),
        (CORE, CORE, ["docs/a.md", "platform/core/a.py"], PLATFORM),
        ("Robbie-SP/Robot", CORE, ["platform/a.py"], PLATFORM),
        (CORE, "Robbie-SP/Robot", ["apps/a.py"], APP),
        (CORE, CORE, ["apps/development/a.py"], APP),
        (CORE, CORE, ["apps/development/manifest.yaml"], MANIFEST),
        (
            "Robbie-SP/Robot",
            CORE,
            ["apps/new/manifest.yaml", "platform/a.py"],
            BOTH,
        ),
        (CORE, CORE, ["manifest.yaml"], NOTHING),
        (CORE, CORE, ["docs/apps/x/manifest.yaml"], NOTHING),
        (CORE, CORE, ["docs/x/manifest.yaml"], NOTHING),
        (CORE, CORE, ["apps/manifest.yaml"], APP),
        (CORE, CORE, ["apps/x/tests/manifest.yaml"], APP),
        (CORE, CORE, ["apps/x/manifest.yaml.bak"], APP),
    ],
)
def test_touches(repo, core_repo, files, touched):
    assert touches(repo, core_repo, files) == touched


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


@pytest.fixture
def stacked(tmp_path, engine, tool, fake_github):
    """An open PR and one based on its branch; merges go ahead. Return both numbers."""
    with transaction(engine) as db:
        seed_levels(db, "stub", {"merge_pr": "act_silently"})
    lower = opened(fake_github, tool, tmp_path, {"x.txt": "x"})
    upper = open_pr(
        fake_github, tool, REPO, tmp_path / "up", "dev/p/2-two", {"y.txt": "y"}
    )
    tool.pr_set_base(REPO, upper, "dev/p/1-one")
    return lower, upper


def submit_merge(engine, router, number):
    """Submit the merge; return the Facts of how it went."""
    with transaction(engine) as db:
        router.submit(db, request(number), ABOUT_TASK)
        return [fact for _, fact in facts_of(db, "PrMerged", "PrMergeFailed")]


def test_merging_keeps_a_pr_built_on_the_branch_open(
    engine, router, fake_github, stacked
):
    lower, upper = stacked

    (merged,) = submit_merge(engine, router, lower)

    assert isinstance(merged, PrMerged)
    above = fake_github.pr(REPO, upper)
    assert (above["state"], above["base"]) == ("open", "main")


def test_a_failed_merge_puts_the_pr_above_back_on_the_branch(
    engine, router, fake_github, stacked
):
    lower, upper = stacked
    fake_github.refuse_next_merge("merge conflict in x.txt")

    submit_merge(engine, router, lower)

    above = fake_github.pr(REPO, upper)
    assert (above["state"], above["base"]) == ("open", "dev/p/1-one")


def fail_set_base(monkeypatch, tool, onto):
    """Make every move of a PR onto the branch `onto` fail."""
    real = tool.pr_set_base

    def set_base(repo, number, base):
        if base == onto:
            msg = "gh api: HTTP 502"
            raise GitHubError(msg)
        real(repo, number, base)

    monkeypatch.setattr(tool, "pr_set_base", set_base)


def test_nothing_merges_when_a_pr_above_cannot_be_moved(  # noqa: PLR0913, PLR0917
    engine, router, tool, fake_github, stacked, monkeypatch
):
    lower, upper = stacked
    fail_set_base(monkeypatch, tool, "main")

    (failed,) = submit_merge(engine, router, lower)

    assert isinstance(failed, PrMergeFailed)
    assert "HTTP 502" in failed.error
    assert fake_github.pr(REPO, lower)["state"] == "open"
    assert fake_github.pr(REPO, upper)["base"] == "dev/p/1-one"


def test_a_move_that_failed_after_reaching_github_is_put_back(  # noqa: PLR0913, PLR0917
    engine, router, tool, fake_github, stacked, monkeypatch
):
    lower, upper = stacked
    real = tool.pr_set_base

    def times_out(repo, number, base):
        real(repo, number, base)
        if base == "main":
            msg = "gh api timed out after 120s"
            raise GitHubError(msg)

    monkeypatch.setattr(tool, "pr_set_base", times_out)

    submit_merge(engine, router, lower)

    assert fake_github.pr(REPO, lower)["state"] == "open"
    assert fake_github.pr(REPO, upper)["base"] == "dev/p/1-one"


def test_a_merge_that_reached_github_is_merged_though_gh_failed(  # noqa: PLR0913, PLR0917
    engine, router, tool, fake_github, stacked, monkeypatch
):
    lower, upper = stacked
    real = tool.pr_merge

    def times_out(repo, number, method, *, head_sha):
        real(repo, number, method, head_sha=head_sha)
        msg = "gh pr merge timed out after 120s"
        raise GitHubError(msg)

    monkeypatch.setattr(tool, "pr_merge", times_out)

    (merged,) = submit_merge(engine, router, lower)

    assert isinstance(merged, PrMerged)
    above = fake_github.pr(REPO, upper)
    assert (above["state"], above["base"]) == ("open", "main")


def test_a_failed_merge_is_put_back_when_github_will_not_say_more(  # noqa: PLR0913, PLR0917
    engine, router, tool, fake_github, stacked, monkeypatch
):
    lower, upper = stacked
    real = tool.pr_view
    failed = []

    def merge_fails(*_args, **_kwargs):
        failed.append(True)
        msg = "gh pr merge: HTTP 502"
        raise GitHubError(msg)

    def view(repo, number):
        if failed:
            msg = "gh pr view: HTTP 503"
            raise GitHubError(msg)
        return real(repo, number)

    monkeypatch.setattr(tool, "pr_merge", merge_fails)
    monkeypatch.setattr(tool, "pr_view", view)

    (fact,) = submit_merge(engine, router, lower)

    assert isinstance(fact, PrMergeFailed)
    assert "HTTP 502" in fact.error
    assert fake_github.pr(REPO, upper)["base"] == "dev/p/1-one"


def test_a_pr_above_that_cannot_be_put_back_is_named_in_the_failure(  # noqa: PLR0913, PLR0917
    engine, router, tool, fake_github, stacked, monkeypatch
):
    lower, upper = stacked
    fake_github.refuse_next_merge("merge conflict in x.txt")
    fail_set_base(monkeypatch, tool, "dev/p/1-one")

    (failed,) = submit_merge(engine, router, lower)

    assert isinstance(failed, PrMergeFailed)
    assert "merge conflict in x.txt" in failed.error
    assert f"#{upper} could not be put back on dev/p/1-one" in failed.error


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
