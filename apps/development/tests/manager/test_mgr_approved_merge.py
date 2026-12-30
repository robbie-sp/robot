"""One approval merges a PR whose base moved on, once its new checks pass."""

from manager_support import REPO

from development.models import DevTaskRow
from development.steps import StepInput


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
    t = dev.task_at_merge_gate()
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


def test_a_commit_someone_else_pushed_meanwhile_asks_the_owner_again(dev):
    t = dev.task_at_merge_gate()
    approve_behind(dev, t)
    dev.github.set_head_sha(REPO, t.pr_number, "foreign")

    checks_end(dev, t, "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"
    assert dev.task(t.id).blocked_reason == "awaiting approval: merge_pr"
    assert dev.open_note(task_id=t.id, kind="review").request_id is not None


def test_checks_that_fail_after_the_update_go_to_execute(dev):
    t = dev.task_at_merge_gate()
    approve_behind(dev, t)

    checks_end(dev, t, "failure")

    step = dev.latest_step(t.id)
    assert (step.kind, dev.task(t.id).state) == ("execute", "active")
    assert [c.name for c in StepInput.from_json(step.input).checks] == ["tests"]


def test_a_conflict_found_at_the_approval_goes_to_execute_with_the_files(dev):
    t = dev.task_at_merge_gate()
    dev.github.set_rebase_conflicts(dev.get(DevTaskRow, t.id).branch, ["a.py"])

    approve_behind(dev, t)

    step = dev.latest_step(t.id)
    assert (step.kind, dev.task(t.id).state) == ("execute", "active")
    inp = StepInput.from_json(step.input)
    assert inp.merge_error is None
    assert inp.rebase_conflict is not None
    assert (inp.rebase_conflict.onto, inp.rebase_conflict.files) == ("main", ["a.py"])


def test_a_task_abandoned_before_the_manager_reads_the_wait_stays_abandoned(dev):
    t = dev.task_at_merge_gate()
    dev.github.set_behind(REPO, t.pr_number)
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")

    dev.owner_abandons_task(t.id)

    assert dev.task(t.id).state == "abandoned"
    assert dev.runner.stopped == {}


def test_the_task_above_follows_the_update_and_then_the_merge(dev):
    one, two_id = dev.stacked_pair()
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
