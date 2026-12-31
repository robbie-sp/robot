from github_support import open_pr
from manager_support import OWNER, REPO
from reader_support import assert_meets_reader_contract

from core.broker import BrokerSession, dispatch
from core.broker.trust import session_trust
from core.sources import (
    ItemArrived,
    ItemBatch,
    RawItem,
    ReadResult,
    SweepSchedule,
    installed_readers,
    run_sweep,
)
from core.tools.github import GitHubError
from core.work import ProjectAbandonRequested
from development.github_reader import GitHubReader, read_pr


def opened(dev, branch="b"):
    return open_pr(
        dev.github,
        dev.services.github,
        REPO,
        dev.tmp_path / f"wt-{branch}",
        branch,
        {"x": "x"},
    )


def test_read_pr_comments_as_is(dev):
    number = opened(dev)
    dev.github.add_comment(REPO, number, "alice", "looks odd")
    dev.github.add_comment(
        REPO, number, "bob", "rename", "review_comment", path="x", line=3
    )

    items = read_pr(dev.services.github, REPO, number)

    assert [(i.kind, i.originator, i.verified, i.body) for i in items] == [
        ("pr_comment", "alice", True, "looks odd"),
        ("review_comment", "bob", True, "rename"),
    ]
    assert (items[1].path, items[1].line) == ("x", 3)
    assert items[0].external_id.startswith("issue-comment:")


def test_read_pr_merged_state_item(dev):
    number = opened(dev)
    dev.github.merge_on_github(REPO, number, "carol")

    (item,) = read_pr(dev.services.github, REPO, number)

    assert isinstance(item, RawItem)
    assert (item.kind, item.originator, item.verified) == ("pr_merged", "carol", True)
    assert item.external_id == f"{REPO}#{number}:merged"


def test_read_pr_merged_without_merger_is_unknown(dev):
    number = opened(dev)
    dev.github.merge_on_github(REPO, number, None)

    (item,) = read_pr(dev.services.github, REPO, number)

    assert (item.kind, item.originator, item.verified) == (
        "pr_merged",
        "unknown",
        False,
    )


def test_read_pr_closed_with_its_base_is_told_apart_from_a_closed_one(dev):
    number = opened(dev)
    dev.github.pr(REPO, number)["base"] = "beneath"
    dev.github.delete_branch(REPO, "beneath")

    (item,) = read_pr(dev.services.github, REPO, number)

    assert item.kind == "pr_closed_with_base"
    # Not the id of a closing, which the owner may still do once it is reopened.
    assert item.external_id != f"{REPO}#{number}:closed"
    assert not item.verified


def test_a_second_closing_with_a_base_is_a_new_item(dev):
    number = opened(dev)
    ids = set()
    for head in ("first", "second"):
        dev.github.pr(REPO, number)["base"] = "beneath"
        dev.github.set_head_sha(REPO, number, head)
        dev.github.delete_branch(REPO, "beneath")
        (item,) = read_pr(dev.services.github, REPO, number)
        ids.add(item.external_id)
        dev.services.github.pr_reopen(REPO, number)

    assert len(ids) == 2


def test_read_pr_closed_state_item(dev):
    number = opened(dev)
    dev.github.close_on_github(REPO, number)

    (item,) = read_pr(dev.services.github, REPO, number)

    assert item.kind == "pr_closed"
    assert item.external_id == f"{REPO}#{number}:closed"
    assert not item.verified


def test_read_pr_open_without_comments(dev):
    assert read_pr(dev.services.github, REPO, opened(dev)) == []


def test_due_while_a_development_project_is_active(dev):
    reader = GitHubReader()
    with dev.tx() as db:
        assert reader.channel == "github"
        assert not reader.due(db)

    project_id = dev.new_project()
    with dev.tx() as db:
        assert reader.due(db)

    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="Not needed"))
    with dev.tx() as db:
        assert not reader.due(db)


def test_read_returns_a_batch_per_open_pr(dev):
    task_id, number = dev.task_validating()
    project_id = dev.task(task_id).project_id
    dev.github.add_comment(REPO, number, "alice", "hi")

    with dev.tx() as db:
        result = GitHubReader().read(db, dev.services)

    assert result.errors == []
    (batch,) = result.batches
    assert isinstance(batch, ItemBatch)
    assert (batch.app, batch.project_id, batch.task_id) == (
        "development",
        project_id,
        task_id,
    )
    assert [item.body for item in batch.items] == ["hi"]


def test_github_reader_meets_the_reader_contract(dev):
    _task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "alice", "hi")
    dev.github.add_comment(
        REPO, number, "bob", "rename", "review_comment", path="x", line=3
    )

    with dev.tx() as db:
        result = assert_meets_reader_contract(GitHubReader(), db, dev.services)

    assert len([i for b in result.batches for i in b.items]) == 2


def test_read_reports_a_pr_github_fails_to_read(dev, monkeypatch):
    _, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "alice", "later")

    def github_down(*_args):
        msg = "gh: HTTP 502"
        raise GitHubError(msg)

    with monkeypatch.context() as patch:
        patch.setattr(dev.services.github, "pr_comments", github_down)
        with dev.tx() as db:
            result = GitHubReader().read(db, dev.services)
    assert result == ReadResult(batches=[], errors=[f"{REPO}#{number}: gh: HTTP 502"])
    with dev.tx() as db:
        (batch,) = GitHubReader().read(db, dev.services).batches
    assert [item.body for item in batch.items] == ["later"]


def test_sweep_reads_the_other_prs_when_one_fails(dev, monkeypatch):
    _, failing = dev.task_validating()
    other_task_id, other = dev.task_validating()
    dev.github.add_comment(REPO, failing, "alice", "lost for now")
    dev.github.add_comment(REPO, other, "alice", "arrives")
    pr_comments = dev.services.github.pr_comments

    def flaky(repo, number):
        if number == failing:
            msg = "gh: HTTP 502"
            raise GitHubError(msg)
        return pr_comments(repo, number)

    monkeypatch.setattr(dev.services.github, "pr_comments", flaky)

    dev.sweep()

    items = dev.payloads("ItemArrived")
    assert [(item.task_id, item.body) for item in items] == [(other_task_id, "arrives")]
    health = dev.services.sweep_health
    assert health.last_error == f"{REPO}#{failing}: gh: HTTP 502"
    assert health.last_ok_at is None


def test_sweep_records_github_items_with_trust(dev):
    task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "robbie-sp", "owner says")
    dev.github.add_comment(REPO, number, "stranger", "stranger says")

    dev.sweep()

    (owner_row, owner), (_, stranger) = dev.facts("ItemArrived")
    assert isinstance(owner, ItemArrived)
    assert isinstance(stranger, ItemArrived)
    assert (owner.channel, owner.kind, owner.task_id) == (
        "github",
        "pr_comment",
        task_id,
    )
    assert (owner.trust_level, stranger.trust_level) == ("internal", "unknown")
    assert (owner_row.app, owner_row.task_id) == ("development", task_id)


def test_read_pr_check_items(dev):
    number = opened(dev)
    failed = dev.github.add_check(
        REPO, number, "lint", "failure", app="actions", title="2 errors", text="E1"
    )
    passed = dev.github.add_check(REPO, number, "tests", "success")
    dev.github.add_check(REPO, number, "slow")

    items = read_pr(dev.services.github, REPO, number)

    assert [(i.kind, i.originator, i.verified, i.body) for i in items] == [
        ("check_failed", "actions", True, "lint failed.\n\n2 errors\n\nE1"),
        ("check_passed", "github-actions", True, "tests passed."),
    ]
    assert [i.external_id for i in items] == [
        f"{REPO}#{number}:check:{failed}",
        f"{REPO}#{number}:check:{passed}",
    ]
    assert items[0].url == f"https://github.com/{REPO}/actions/runs/{failed}"
    assert (items[0].path, items[0].line) == (None, None)


def test_read_pr_conflict_item_is_keyed_to_the_head_commit(dev):
    number = opened(dev)
    dev.github.set_mergeable(REPO, number, "unknown")
    assert read_pr(dev.services.github, REPO, number) == []

    dev.github.set_mergeable(REPO, number, "conflicting")
    (item,) = read_pr(dev.services.github, REPO, number)

    head = dev.services.github.pr_view(REPO, number).head_sha
    assert (item.kind, item.originator, item.verified) == (
        "pr_conflict",
        "unknown",
        False,
    )
    assert item.external_id == f"{REPO}#{number}:conflict:{head}"
    assert item.body == "Conflicts with main."


def test_read_pr_has_no_check_or_conflict_items_once_merged_or_closed(dev):
    merged = opened(dev, "m")
    closed = opened(dev, "c")
    for number in (merged, closed):
        dev.github.add_check(REPO, number, "lint", "failure")
        dev.github.set_mergeable(REPO, number, "conflicting")
    dev.github.merge_on_github(REPO, merged, "carol")
    dev.github.close_on_github(REPO, closed)

    kinds = [
        [i.kind for i in read_pr(dev.services.github, REPO, number)]
        for number in (merged, closed)
    ]

    assert kinds == [["pr_merged"], ["pr_closed"]]


def test_github_reader_meets_the_contract_with_checks(dev):
    _task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "lint", "failure")
    dev.github.add_check(REPO, number, "tests", "success")

    with dev.tx() as db:
        result = assert_meets_reader_contract(GitHubReader(), db, dev.services)

    assert [i.kind for b in result.batches for i in b.items] == [
        "check_failed",
        "check_passed",
    ]


def session_of(dev, task_id):
    """A Session identity for the Task's newest Step, as the broker would load it."""
    step = dev.latest_step(task_id)
    return BrokerSession(
        session_id=900 + step.id,
        app="development",
        step_id=step.id,
        task_id=task_id,
        project_id=step.project_id,
    )


def tool(dev, session, name, **args):
    result = dispatch(dev.services, session, name, args)
    assert not result.is_error, result.data
    return result.data


def test_a_session_sweeps_github_and_reads_the_items(dev):
    task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "stranger", "stranger says")
    session = session_of(dev, task_id)

    swept = tool(dev, session, "sweep")

    assert (swept["new_items"], swept["errors"]) == (1, [])
    read = tool(
        dev, session, "read_history", after_id=swept["after_id"], types=["ItemArrived"]
    )
    (fact,) = read["facts"]
    assert fact["payload"]["originator"] == "stranger"
    assert fact["payload"]["trust_level"] == "unknown"
    assert fact["task_id"] == task_id
    with dev.tx() as db:
        assert session_trust(db, session.session_id) == "unknown"


def test_reading_an_internal_item_does_not_lower_the_session(dev):
    task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "robbie-sp", "owner says")
    session = session_of(dev, task_id)

    swept = tool(dev, session, "sweep")
    tool(dev, session, "read_history", after_id=swept["after_id"])

    assert swept["new_items"] == 1
    with dev.tx() as db:
        assert session_trust(db, session.session_id) == "internal"


def test_a_session_sweep_returns_one_prs_error_and_the_others_items(dev, monkeypatch):
    _, failing = dev.task_validating()
    other_task_id, other = dev.task_validating()
    dev.github.add_comment(REPO, failing, "alice", "lost for now")
    dev.github.add_comment(REPO, other, "alice", "arrives")
    pr_comments = dev.services.github.pr_comments

    def flaky(repo, number):
        if number == failing:
            msg = "gh: HTTP 502"
            raise GitHubError(msg)
        return pr_comments(repo, number)

    monkeypatch.setattr(dev.services.github, "pr_comments", flaky)

    swept = tool(dev, session_of(dev, other_task_id), "sweep")

    assert swept["new_items"] == 1
    assert swept["errors"] == [f"{REPO}#{failing}: gh: HTTP 502"]


def test_manual_session_and_scheduled_sweeps_record_no_duplicates(dev):
    task_id, number = dev.task_validating()
    dev.github.add_comment(REPO, number, "alice", "once")
    session = session_of(dev, task_id)

    with dev.tx() as db:
        manual = run_sweep(db, dev.services, OWNER, None)
    from_session = tool(dev, session, "sweep")
    with dev.tx() as db:
        SweepSchedule(
            dev.services.engine,
            dev.services.bus,
            dev.services.router,
            10,
            installed_readers(dev.services.apps),
            dev.services.sweep_health,
        ).tick(db)

    assert (manual.new_items, from_session["new_items"]) == (1, 0)
    assert len(dev.payloads("ItemArrived")) == 1
