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


def test_set_base_and_update():
    fake, number = make()
    fake.pr_set_base(REPO, number, "other")
    assert fake.pr_view(REPO, number).base_ref == "other"
    before = fake.pr_view(REPO, number).head_sha
    assert fake.update_branch(REPO, "b", "main").updated
    assert fake.merges == [(REPO, "b", "main", None)]
    assert fake.pr_view(REPO, number).head_sha != before
    assert not fake.update_branch(REPO, "b", "main").updated


def test_merge_conflicts_resolution_and_refusal():
    fake, _number = make()
    fake.set_merge_conflicts("b", ["a.py"])
    fake.set_branch_tip("main", "m1")
    conflict = fake.update_branch(REPO, "b", "main").conflict
    assert conflict is not None
    assert (conflict.files, conflict.merge) == (["a.py"], "m1")
    assert not fake.branch_holds(REPO, "b", "m1")
    fake.resolve_conflict("b")
    assert fake.branch_holds(REPO, "b", "m1")
    fake.set_branch_tip("main", "m2")
    fake.refuse_next_update("rejected")
    with pytest.raises(GitHubError, match="rejected"):
        fake.update_branch(REPO, "b", "main")


def test_a_branch_replaces_the_one_beneath_it_once():
    fake, _number = make()
    assert fake.update_branch(REPO, "b", "main", replaced=1).updated
    assert not fake.update_branch(REPO, "b", "main", replaced=1).updated


def test_update_branch_merges_only_into_a_branch_that_is_behind():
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
