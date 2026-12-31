"""Core derives a merge's gate from the PR's files, not from the requester's word."""

import pytest
from github_support import open_pr
from sqlalchemy import select
from work_support import MANAGER, seed_levels

from core.db import transaction
from core.history import FactRow, payload_of
from core.route import RequestRow
from core.tools.github import GitHubError, PrMergeRequested

REPO = "robbie-sp/robot"


@pytest.fixture
def pr(tmp_path, engine, tool, fake_github):
    """An open PR changing `platform/`; returns its number."""
    with transaction(engine) as db:
        seed_levels(
            db,
            "development",
            {"merge_pr": "act_silently", "merge_platform_pr": "always_ask"},
        )
    return open_pr(
        fake_github,
        tool,
        REPO,
        tmp_path / "wt",
        "dev/p/1-one",
        {"docs/a.md": "a\n", "platform/core/a.py": "a = 1\n"},
    )


def merge(
    number, *, touches_platform=False, touches_manifest=False, touches_core=False
):
    return PrMergeRequested(
        repo=REPO,
        pr_number=number,
        touches_platform=touches_platform,
        touches_manifest=touches_manifest,
        touches_core=touches_core,
        summary="s",
        findings=[],
    )


def held_merge(db):
    (held,) = db.scalars(
        select(RequestRow).where(RequestRow.type == "PrMergeRequested")
    )
    return held, payload_of(db.get_one(FactRow, held.id))


def requests(db):
    return list(
        db.scalars(select(FactRow.type).where(FactRow.type == "PrMergeRequested"))
    )


def test_validator_sets_touches_from_files(engine, router, pr):
    with transaction(engine) as db:
        assert router.submit(db, merge(pr), MANAGER) == "held"

        held, request = held_merge(db)
        assert held.gate == "merge_platform_pr"
        assert isinstance(request, PrMergeRequested)
        assert (request.touches_platform, request.touches_core) == (True, True)


def test_validator_overwrites_a_requester_claiming_too_much(
    engine, router, tool, fake_github, tmp_path
):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "docs", "dev/p/2-two", {"d.md": "d"}
    )
    with transaction(engine) as db:
        seed_levels(db, "development", {"merge_pr": "always_ask"})

        claim = merge(
            number, touches_platform=True, touches_manifest=True, touches_core=True
        )
        router.submit(db, claim, MANAGER)

        held, request = held_merge(db)
        assert held.gate == "merge_pr"
        assert isinstance(request, PrMergeRequested)
        assert (
            request.touches_platform,
            request.touches_manifest,
            request.touches_core,
        ) == (False, False, False)


def test_rename_out_of_platform_is_platform(engine, router, pr, fake_github):
    fake_github.report_rename(REPO, pr, "platform/a.py", "docs/a.py")
    with transaction(engine) as db:
        assert router.submit(db, merge(pr), MANAGER) == "held"

        held, _ = held_merge(db)
        assert held.gate == "merge_platform_pr"


def test_a_manifest_change_is_held_at_the_pinned_gate(
    engine, router, tool, fake_github, tmp_path
):
    number = open_pr(
        fake_github,
        tool,
        REPO,
        tmp_path / "manifest",
        "dev/p/2-two",
        {"apps/development/manifest.yaml": "name: development\n"},
    )
    with transaction(engine) as db:
        seed_levels(
            db,
            "development",
            {"merge_pr": "act_silently", "merge_platform_pr": "always_ask"},
        )

        assert router.submit(db, merge(number), MANAGER) == "held"

        held, request = held_merge(db)
        assert held.gate == "merge_platform_pr"
        assert isinstance(request, PrMergeRequested)
        assert (
            request.touches_platform,
            request.touches_manifest,
            request.touches_core,
        ) == (False, True, True)


def test_a_rename_out_of_a_manifest_is_pinned(engine, router, pr, fake_github):
    fake_github.report_rename(REPO, pr, "apps/x/manifest.yaml", "docs/x.yaml")
    with transaction(engine) as db:
        assert router.submit(db, merge(pr), MANAGER) == "held"

        held, request = held_merge(db)
        assert held.gate == "merge_platform_pr"
        assert isinstance(request, PrMergeRequested)
        assert request.touches_manifest


def test_merge_check_reads_files_from_github(engine, router, pr, monkeypatch, tool):
    def github_down(*_args):
        msg = "HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(tool, "pr_files", github_down)
    with transaction(engine) as db:
        with pytest.raises(GitHubError, match="502"):
            router.submit(db, merge(pr), MANAGER)
        assert requests(db) == []
