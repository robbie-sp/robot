import pytest
from fakes.memory_github import MemoryGitHub

from core.tools.github import GitHubError

REPO = "o/r"


def make():
    fake = MemoryGitHub()
    fake.create_repo(REPO, {})
    return fake, fake.open_pr(REPO, "b", {"a.txt": "x"})


def test_view_files_comments_and_merge():
    fake, number = make()
    fake.add_comment(REPO, number, "me", "hi", "review_comment", path="a.txt", line=3)
    assert fake.pr_view(REPO, number).state == "open"
    assert fake.pr_files(REPO, number) == ["a.txt"]
    (comment,) = fake.pr_comments(REPO, number)
    assert (comment.external_id, comment.path, comment.line) == (
        "review-comment:1",
        "a.txt",
        3,
    )
    fake.pr_merge(REPO, number, "squash")
    assert fake.pr_view(REPO, number).merged_by == "robbie-sp"
    with pytest.raises(GitHubError):
        fake.pr_close(REPO, number)


def test_refused_merge_fails_once():
    fake, number = make()
    fake.refuse_next_merge("conflict")
    with pytest.raises(GitHubError, match="conflict"):
        fake.pr_merge(REPO, number, "squash")
    fake.pr_merge(REPO, number, "squash")
    assert fake.pr(REPO, number)["state"] == "merged"


def test_checks_and_mergeability():
    fake, number = make()
    run = fake.add_check(REPO, number, "lint", "failure", title="bad", text="x")
    fake.add_check(REPO, number, "tests", "success")
    fake.add_check(REPO, number, "slow")
    fake.set_mergeable(REPO, number, "conflicting")
    checks = fake.pr_checks(REPO, number)
    assert [(c.name, c.state) for c in checks] == [
        ("lint", "fail"),
        ("tests", "pass"),
        ("slow", "pending"),
    ]
    assert (checks[0].run_id, checks[0].output) == (run, "bad\n\nx")
    assert fake.pr_view(REPO, number).mergeable == "conflicting"
    assert fake.pr_view(REPO, number).head_sha
    assert fake.pr_view(REPO, number).body == "B"


def test_completing_a_pending_check():
    fake, number = make()
    run = fake.add_check(REPO, number, "slow")
    fake.complete_check(REPO, number, run, "success")
    (check,) = fake.pr_checks(REPO, number)
    assert (check.run_id, check.state) == (run, "pass")


def test_set_base_and_rebase():
    fake, number = make()
    fake.pr_set_base(REPO, number, "other")
    assert fake.pr_view(REPO, number).base_ref == "other"
    before = fake.pr_view(REPO, number).head_sha
    result = fake.rebase_branch(REPO, "b", "main", "a1")
    assert (result.conflicts, result.base_sha) == ([], "tip-main")
    assert fake.rebases == [(REPO, "b", "main", "a1")]
    assert fake.pr_view(REPO, number).head_sha != before


def test_rebase_conflicts_and_refusal():
    fake, _number = make()
    fake.set_rebase_conflicts("b", ["a.py"])
    fake.set_branch_tip("main", "m1")
    result = fake.rebase_branch(REPO, "b", "main", "a1")
    assert (result.conflicts, result.base_sha) == (["a.py"], "m1")
    fake.refuse_next_rebase("lease")
    with pytest.raises(GitHubError, match="lease"):
        fake.rebase_branch(REPO, "b", "main", "a1")


def test_the_branch_tip_follows_the_pr_unless_set():
    fake, number = make()
    assert fake.branch_tip(REPO, "b") == fake.pr_view(REPO, number).head_sha
    fake.set_branch_tip("b", "pushed")
    assert fake.branch_tip(REPO, "b") == "pushed"


def test_a_branch_does_not_hold_a_base_it_conflicted_with():
    fake, _number = make()
    fake.set_rebase_conflicts("b", ["a.py"])
    fake.set_branch_tip("main", "m1")
    fake.rebase_branch(REPO, "b", "main", "a1")

    assert fake.fork_point(REPO, "b", ["m1", "a1"]) == "a1"
    with pytest.raises(GitHubError, match="not in the history"):
        fake.rebase_branch(REPO, "b", "main", "m1")

    fake.resolve_conflict("b")
    assert fake.fork_point(REPO, "b", ["m1", "a1"]) == "m1"


def test_update_branch_rebases_only_a_branch_that_is_behind():
    fake, number = make()
    fake.add_check(REPO, number, "tests", "success")
    assert not fake.pr_update_branch(REPO, number).updated
    fake.set_behind(REPO, number)
    before = fake.pr_view(REPO, number).head_sha
    assert fake.pr_update_branch(REPO, number).updated
    assert fake.pr_view(REPO, number).head_sha != before
    assert fake.pr_checks(REPO, number) == []
    assert not fake.pr_update_branch(REPO, number).updated


def test_branch_checks():
    fake, _number = make()
    fake.set_branch_tip("main", "m1")
    fake.set_branch_checks(
        REPO,
        "main",
        {"lint": "success", "ui": "failure", "tests": "cancelled", "slow": None},
    )
    branch = fake.branch_checks(REPO, "main")
    assert (branch.sha, branch.running) == ("m1", True)
    assert [(c.name, c.state) for c in branch.checks] == [
        ("lint", "pass"),
        ("ui", "fail"),
        ("tests", "pending"),
        ("slow", "pending"),
    ]

    fake.set_branch_checks(REPO, "main", {"ui": "success"})
    rerun = fake.branch_checks(REPO, "main")
    assert [(c.name, c.state) for c in rerun.checks] == [("ui", "pass")]
    assert not rerun.running
    fake.set_branch_tip("main", "m2")
    assert fake.branch_checks(REPO, "main").checks == []
