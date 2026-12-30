"""One approval merges a PR whose base moved on, once its new checks pass."""

from manager_support import (
    OWNER,
    REPO,
    execute_done,
    recommended,
    rounds_spent,
    task_plan_done,
    validate_done,
)

from core.sources import SweepRequested, installed_readers
from core.sources.sweep import read_all
from core.tools.github import GitHubError
from development.models import DevTaskRow
from development.steps import StepInput


def at_merge_gate(dev, **kwargs):
    """The first Task at its merge gate, its checks having passed and been read."""
    t = dev.task_at_merge_gate(**kwargs)
    checks_end(dev, t, "success")
    return t


def approve_behind(dev, t):
    """Approve the merge of a PR whose base has moved on since it was asked for."""
    dev.github.set_behind(REPO, t.pr_number)
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()


def checks_end(dev, t, conclusion):
    dev.github.add_check(REPO, t.pr_number, "tests", conclusion)
    dev.sweep()
    dev.drive()


def test_an_approved_merge_goes_through_once_the_new_checks_pass(dev):
    t = at_merge_gate(dev)
    steps = [s.id for s in dev.steps(task_id=t.id)]

    approve_behind(dev, t)

    task = dev.task(t.id)
    assert (task.state, task.blocked_on, task.blocked_reason) == (
        "blocked",
        "world",
        "awaiting checks",
    )
    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"
    assert dev.task(t.id).state == "done"
    assert [s.id for s in dev.steps(task_id=t.id)] == steps
    first, second = [row.id for row, _ in dev.facts("PrMergeRequested")]
    approved = {approval.request_id for approval in dev.payloads("RequestApproved")}
    assert (first in approved, second in approved) == (True, False)
    asked = [n for n in dev.notes(kind="review") if "ready to merge" in n.title]
    assert [note.request_id for note in asked] == [first]


def assert_the_owner_is_asked_again(dev, t):
    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"
    assert dev.task(t.id).blocked_reason == "awaiting approval: merge_pr"
    note = dev.open_note(task_id=t.id, kind="review")
    assert dev.request(note.request_id).state == "held"


def executes_without_a_commit(dev, t):
    """Execute finds nothing to change, and the branch's tip stays as it was."""
    head = dev.github.pr(REPO, t.pr_number)["head_sha"]
    step = dev.latest_step(t.id)
    assert step.kind == "execute"
    dev.finish_step(step.id, execute_done(t.pr_number))
    dev.drive()
    assert dev.github.pr(REPO, t.pr_number)["head_sha"] == head


def comment_goes_to_execute(dev, t):
    dev.github.add_comment(REPO, t.pr_number, "robbie-sp", "Wait: is x safe?")
    dev.sweep()
    dev.drive()
    dev.manage_approved(
        t.project_id, "execute", "A change.", item_ids=dev.unhandled_item_ids(t.id)
    )
    executes_without_a_commit(dev, t)
    dev.github.add_check(REPO, t.pr_number, "tests", "success")


def test_a_comment_answered_without_a_commit_asks_the_owner_again(dev):
    t = at_merge_gate(dev)
    approve_behind(dev, t)
    comment_goes_to_execute(dev, t)

    dev.finish_step(dev.latest_step(t.id).id, validate_done("pass"))
    dev.drive()

    assert_the_owner_is_asked_again(dev, t)


def test_going_to_the_merge_after_a_failed_validate_asks_the_owner_again(dev):
    t = at_merge_gate(dev)
    approve_behind(dev, t)
    comment_goes_to_execute(dev, t)
    rounds_spent(dev, t.id)

    dev.answer(recommended(dev, t.id).id, "go_to_merge")
    dev.drive()

    assert_the_owner_is_asked_again(dev, t)


def test_a_failing_check_answered_without_a_commit_asks_the_owner_again(dev):
    t = at_merge_gate(dev)
    approve_behind(dev, t)
    checks_end(dev, t, "failure")
    executes_without_a_commit(dev, t)
    dev.github.pr(REPO, t.pr_number)["checks"] = []
    dev.github.add_check(REPO, t.pr_number, "tests", "success")

    dev.finish_step(dev.latest_step(t.id).id, validate_done("pass"))
    dev.drive()

    assert_the_owner_is_asked_again(dev, t)


def test_work_on_another_task_leaves_the_approval(dev):
    t = at_merge_gate(dev, titles=("One", "Two"))
    two = dev.build_tasks(t.project_id)[1]
    approve_behind(dev, t)
    dev.finish_step(dev.latest_step(two.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=two.id).id, "approve")
    dev.drive()
    assert dev.latest_step(two.id).kind == "plan"

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"


def test_a_check_read_before_the_approval_does_not_merge_the_new_commit(dev):
    """A sweep reads GitHub, the approval pushes, and then the sweep is recorded."""
    t = at_merge_gate(dev)
    dev.github.add_check(REPO, t.pr_number, "lint", "success")
    with dev.tx() as db:
        reads, errors = read_all(db, installed_readers(dev.services.apps), dev.services)
    approve_behind(dev, t)

    with dev.tx() as db:
        dev.services.router.submit(
            db, SweepRequested().with_reads(reads, errors), OWNER
        )
    dev.drive()

    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"
    assert dev.task(t.id).blocked_reason == "awaiting checks"

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"


def test_checks_no_sweep_has_read_are_waited_for_all_the_same(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_check(REPO, t.pr_number, "tests", "success")

    approve_behind(dev, t)

    assert dev.task(t.id).blocked_reason == "awaiting checks"
    assert [n for n in dev.notes(kind="info") if "no checks" in n.title] == []

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"


def test_the_owner_hears_that_github_would_not_say_if_checks_run(dev, monkeypatch):
    t = at_merge_gate(dev)

    def github_down(*_args):
        msg = "gh api: HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "commit_checks", github_down)
    approve_behind(dev, t)
    monkeypatch.undo()

    assert dev.task(t.id).blocked_reason == "awaiting checks"
    assert "HTTP 502" in dev.open_note(kind="decide", task_id=t.id).body_md

    # Had they run all along, the wait ends as any other.
    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"


def test_a_repository_that_runs_no_checks_asks_again_then_merges(dev):
    t = dev.task_at_merge_gate()

    approve_behind(dev, t)

    assert_the_owner_is_asked_again(dev, t)

    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()

    assert dev.task(t.id).state == "done"


def test_a_commit_someone_else_pushed_meanwhile_asks_the_owner_again(dev):
    t = at_merge_gate(dev)
    approve_behind(dev, t)
    dev.github.add_check(REPO, t.pr_number, "tests", "success")
    dev.github.set_head_sha(REPO, t.pr_number, "foreign")

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"
    assert dev.task(t.id).blocked_reason == "awaiting approval: merge_pr"
    assert dev.open_note(task_id=t.id, kind="review").request_id is not None


def test_checks_that_fail_after_the_update_go_to_execute(dev):
    t = at_merge_gate(dev)
    approve_behind(dev, t)

    checks_end(dev, t, "failure")

    step = dev.latest_step(t.id)
    assert (step.kind, dev.task(t.id).state) == ("execute", "active")
    assert [c.name for c in StepInput.from_json(step.input).checks] == ["tests"]


def test_a_conflict_found_at_the_approval_goes_to_execute_with_the_files(dev):
    t = at_merge_gate(dev)
    dev.github.set_rebase_conflicts(dev.get(DevTaskRow, t.id).branch, ["a.py"])

    approve_behind(dev, t)

    step = dev.latest_step(t.id)
    assert (step.kind, dev.task(t.id).state) == ("execute", "active")
    inp = StepInput.from_json(step.input)
    assert inp.merge_error is None
    assert inp.rebase_conflict is not None
    assert (inp.rebase_conflict.onto, inp.rebase_conflict.files) == ("main", ["a.py"])


def test_a_task_abandoned_before_the_manager_reads_the_wait_stays_abandoned(dev):
    t = at_merge_gate(dev)
    dev.github.set_behind(REPO, t.pr_number)
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")

    dev.owner_abandons_task(t.id)

    assert dev.task(t.id).state == "abandoned"
    assert dev.runner.stopped == {}


def test_the_task_above_follows_the_update_and_then_the_merge(dev):
    one, two_id = dev.stacked_pair()
    checks_end(dev, one, "success")
    dev.task_to_merge(two_id)
    branch_one, branch_two = (
        dev.get(DevTaskRow, one.id).branch,
        dev.get(DevTaskRow, two_id).branch,
    )
    dev.github.set_branch_tip(branch_one, "sha-1-0+up")

    approve_behind(dev, one)

    assert dev.github.rebases == [(REPO, branch_two, branch_one, "sha-1-0")]
    assert dev.task(two_id).blocked_reason == "awaiting base merge"

    checks_end(dev, one, "success")

    assert dev.task(one.id).state == "done"
    assert dev.github.rebases[1:] == [(REPO, branch_two, "main", "sha-1-0+up")]
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None
