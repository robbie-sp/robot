"""Stacked Tasks: starting on the branch beneath, the merge guard, restacking."""

import pytest
from github_support import git
from manager_support import (
    REPO,
    execute_done,
    recommended,
    rounds_spent,
    task_plan_done,
    validate_done,
)

from core.db import writing_as
from core.history import FactContext, append
from core.inbox import NoteRaiseRequested, NoteResponse
from core.tools.github import GitHubError
from core.work import StepRow, TaskRow
from development.forks import offered
from development.manager import github, schedule, stack
from development.manager.notes import ABANDON_TASK, _provenance, steer_note
from development.models import DevTaskRow, TaskStacked
from development.steps import DevelopmentSessions, StepInput


def row(dev, task_id):
    return dev.get(DevTaskRow, task_id)


def stacked_at_base_wait(dev):
    """One at its merge gate, Two built on it and waiting for its base to merge."""
    one, two_id = dev.stacked_pair()
    number = dev.task_to_merge(two_id)
    return one, two_id, number


def test_the_next_task_starts_on_the_branch_beneath(dev):
    one, two_id = dev.stacked_pair()

    assert dev.task(one.id).blocked_reason == "awaiting approval: merge_pr"
    assert dev.task(two_id).state == "active"
    assert dev.latest_step(two_id).kind == "design"
    two = row(dev, two_id)
    assert two.base_task_id == one.id


@pytest.mark.real_git
def test_a_stacked_task_works_in_a_worktree_of_the_branch_beneath(dev):
    _one, two_id = dev.stacked_pair()
    step = dev.latest_step(two_id)

    workdir = dev.services.apps["development"].runtime.sessions.prepare_workdir(
        dev.services, step.id
    )

    assert git(workdir, "rev-parse", "--abbrev-ref", "HEAD") == row(dev, two_id).branch
    assert (workdir / "docs/one.md").read_text() == "one\n"


def test_a_third_task_waits_while_two_are_in_flight(dev):
    project_id = dev.task_at_merge_gate(titles=("One", "Two", "Three")).project_id
    two, three = dev.build_tasks(project_id)[1:]

    dev.task_to_merge(two.id)

    assert dev.task(two.id).blocked_reason == "awaiting base merge"
    assert dev.task(three.id).state == "ready"
    assert dev.steps(task_id=three.id) == []


def test_depth_one_switches_stacking_off(dev):
    dev.manager.config.stack_depth = 1
    _one, two_id = dev.stacked_pair()

    assert dev.task(two_id).state == "ready"
    assert row(dev, two_id).base_task_id is None


def test_an_unstacked_task_still_waits_for_the_project_to_be_idle(dev):
    project_id = dev.project_with_tasks("One", "Two")
    one, two = dev.build_tasks(project_id)

    assert dev.task(one.id).state == "active"
    assert dev.task(two.id).state == "ready"


def test_the_task_context_names_the_stacked_base(dev):
    one, two_id = dev.stacked_pair()
    step = dev.latest_step(two_id)
    with dev.tx() as db:
        sessions = DevelopmentSessions(dev.manager.config, dev.services.github)
        sessions.artifacts = dev.manager.artifacts
        spec = sessions.spec(db, step, dev.tmp_path, dev.tmp_path / "out.json")
    beneath = row(dev, one.id).branch
    assert f"- base branch: {beneath}" in spec.prompt
    assert f"- stacked on: Task 1, PR #{one.pr_number}" in spec.prompt


def test_the_task_context_drops_a_base_that_merged_before_the_branch_moved_off(dev):
    one, two_id, _number, step = execute_of_conflict(dev)
    with dev.tx() as db:
        sessions = DevelopmentSessions(dev.manager.config, dev.services.github)
        sessions.artifacts = dev.manager.artifacts
        spec = sessions.spec(db, step, dev.tmp_path, dev.tmp_path / "out.json")

    assert row(dev, two_id).base_task_id == one.id
    assert "- base branch: main" in spec.prompt
    assert "stacked on" not in spec.prompt
    assert "- merge_conflict" in spec.prompt


def test_the_task_context_keeps_an_abandoned_base_until_the_branch_moves_off(dev):
    """A Step that ran before the owner decided would otherwise keep its work."""
    one, two_id = dev.stacked_pair()
    step = dev.latest_step(two_id)
    abandon_beneath(dev, one)
    with dev.tx() as db:
        sessions = DevelopmentSessions(dev.manager.config, dev.services.github)
        sessions.artifacts = dev.manager.artifacts
        spec = sessions.spec(db, step, dev.tmp_path, dev.tmp_path / "out.json")

    assert f"- base branch: {row(dev, one.id).branch}" in spec.prompt
    assert "- stacked on: Task 1" in spec.prompt


def test_the_task_page_says_what_it_is_stacked_on(dev):
    one, two_id = dev.stacked_pair()
    with dev.tx() as db:
        details = dev.services.apps["development"].runtime.describe_task(db, two_id)
        beneath = dev.services.apps["development"].runtime.describe_task(db, one.id)
    assert ("Stacked on", "Task 1") in [(d.label, d.value) for d in details]
    assert "Stacked on" not in [d.label for d in beneath]


# Stack room


def start(dev, depth=2):
    """The Project of One at its merge gate, with nothing started above it."""
    dev.manager.config.stack_depth = 1
    one = dev.task_at_merge_gate(titles=("One", "Two"))
    dev.manager.config.stack_depth = depth
    return one


def room(dev, project_id, depth=2):
    with dev.tx() as db:
        found = schedule.stack_base(db, project_id, depth)
        return None if found is None else found.id


def test_stack_base_is_the_one_open_task_waiting_at_its_merge(dev):
    one = start(dev)
    assert room(dev, one.project_id) == one.id
    assert room(dev, one.project_id, depth=1) is None


def test_stack_base_waits_for_a_step_or_an_answer(dev):
    one = start(dev)
    dev.raise_note("What next?", project_id=one.project_id)
    dev.drive()
    assert room(dev, one.project_id) is None


def test_stack_base_waits_for_an_open_steer_note(dev):
    one = start(dev)
    with dev.tx() as db:
        task = dev.task(one.id)
        dev.manager.note(
            db,
            steer_note(
                dev.project(task.project_id),
                task,
                StepRow(
                    id=1,
                    app="development",
                    project_id=task.project_id,
                    task_id=task.id,
                    kind="execute",
                ),
                "summary",
                "Which?",
            ),
        )
    assert room(dev, one.project_id) is None


def test_stack_base_ignores_a_task_blocked_elsewhere(dev):
    one = start(dev)
    with dev.tx() as db:
        dev.manager.block(db, db.get_one(TaskRow, one.id), "awaiting an answer")
    assert room(dev, one.project_id) is None


def test_stack_base_is_none_when_two_tasks_are_open(dev):
    one, _two_id, _ = stacked_at_base_wait(dev)
    assert room(dev, one.project_id) is None


def test_stack_base_is_none_when_the_open_task_is_itself_stacked(dev):
    one = start(dev)
    (elsewhere,) = dev.build_tasks(dev.project_with_tasks("Elsewhere"))
    with dev.tx() as db:
        append(
            db,
            TaskStacked(task_id=one.id, base_task_id=elsewhere.id),
            FactContext(principal="manager:development", app="development"),
        )
    assert room(dev, one.project_id) is None


def test_stack_base_accepts_awaiting_checks(dev):
    one = start(dev)
    with dev.tx() as db:
        dev.manager.block(
            db, db.get_one(TaskRow, one.id), "awaiting checks", on="world"
        )
    assert room(dev, one.project_id) == one.id


# The merge guard


def test_a_stacked_merge_is_not_requested_while_it_targets_the_branch_beneath(dev):
    one, two_id, number = stacked_at_base_wait(dev)

    assert dev.github.pr(REPO, number)["base"] == row(dev, one.id).branch
    task = dev.task(two_id)
    assert (task.state, task.blocked_reason) == ("blocked", "awaiting base merge")
    assert dev.notes(state="open", kind="review", task_id=two_id) == []
    assert [r.pr_number for r in dev.payloads("PrMergeRequested")] == [one.pr_number]


# Restacking when the base merges


def merge_beneath(dev, one):
    dev.answer(dev.open_note(task_id=one.id, kind="review").id, "approve")
    dev.drive()


def test_the_task_above_takes_main_in_and_retargeted_when_the_base_merges(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    branch_two = row(dev, two_id).branch
    merge_beneath(dev, one)

    assert dev.task(one.id).state == "done"
    assert dev.github.merges == [(REPO, branch_two, "main", one.pr_number)]
    assert dev.github.pr(REPO, number)["base"] == "main"
    assert row(dev, two_id).base_task_id is None
    (restacked,) = [n for n in dev.notes(kind="info") if n.title == "Restacked: Two"]
    assert restacked.task_id == two_id
    merge = dev.open_note(task_id=two_id, kind="review")
    assert merge.request_id is not None
    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"


def test_restacking_twice_for_one_merge_merges_once(dev):
    one, two_id, _ = stacked_at_base_wait(dev)
    merge_beneath(dev, one)
    assert len(dev.github.merges) == 1

    with dev.tx() as db:
        assert (
            stack.restack(dev.manager, db, db.get_one(TaskRow, two_id)) == "unstacked"
        )

    assert len(dev.github.merges) == 1


def test_a_conflicting_merge_goes_to_execute_with_the_files(dev):
    one, two_id, _ = stacked_at_base_wait(dev)
    dev.github.set_merge_conflicts(row(dev, two_id).branch, ["a.py"])

    merge_beneath(dev, one)

    assert row(dev, two_id).base_task_id == one.id
    assert dev.task(two_id).state == "active"
    step = dev.latest_step(two_id)
    assert step.kind == "execute"
    conflict = StepInput.from_json(step.input).merge_conflict
    assert conflict is not None
    assert (conflict.onto, conflict.files) == ("main", ["a.py"])
    assert dev.github.merges[-1][3] == one.pr_number


def execute_of_conflict(dev):
    """Two's execute Step, given the conflict that One's merge raised."""
    one, two_id, number = stacked_at_base_wait(dev)
    dev.github.set_merge_conflicts(row(dev, two_id).branch, ["a.py"])
    merge_beneath(dev, one)
    step = dev.latest_step(two_id)
    dev.activate_step(step.id)
    return one, two_id, number, step


def test_a_restack_waits_while_the_step_given_a_conflict_is_queued(dev):
    one, two_id, _ = stacked_at_base_wait(dev)
    dev.github.set_merge_conflicts(row(dev, two_id).branch, ["a.py"])
    merge_beneath(dev, one)
    queued = dev.latest_step(two_id)

    with dev.tx() as db:
        task = db.get_one(TaskRow, two_id)
        assert stack.restack(dev.manager, db, task) == "waiting"
    dev.drive()

    assert dev.latest_step(two_id).id == queued.id


def test_a_resolved_conflict_unstacks_the_task_and_goes_on(dev):
    _one, two_id, number, step = execute_of_conflict(dev)
    dev.github.resolve_conflict(row(dev, two_id).branch)

    dev.finish_step(step.id, execute_done(number))
    dev.drive()

    assert row(dev, two_id).base_task_id is None
    assert dev.github.pr(REPO, number)["base"] == "main"
    assert dev.latest_step(two_id).kind == "validate"


def test_a_conflict_the_step_left_unmerged_asks_the_owner_once(dev):
    one, two_id, number, step = execute_of_conflict(dev)

    dev.finish_step(step.id, execute_done(number))
    dev.drive()

    assert dev.latest_step(two_id).id == step.id
    assert row(dev, two_id).base_task_id == one.id
    assert dev.task(two_id).blocked_reason == "restack failed"
    note = dev.open_note(kind="decide", task_id=two_id)
    assert "did not" in note.body_md

    dev.answer(note.id, "retry")
    dev.drive()

    again = dev.latest_step(two_id)
    assert (again.kind, again.id != step.id) == ("execute", True)


def test_a_failed_merge_changes_nothing_and_retry_tries_again(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    dev.github.refuse_next_update("push refused")

    merge_beneath(dev, one)

    assert row(dev, two_id).base_task_id == one.id
    note = dev.open_note(kind="decide", task_id=two_id)
    assert note.title == "Could not update the Task's branch"
    assert "push refused" in note.body_md
    assert merges_asked(dev, number) == 0

    dev.answer(note.id, "retry")
    dev.drive()

    assert row(dev, two_id).base_task_id is None
    assert dev.github.pr(REPO, number)["base"] == "main"
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None


def merges_asked(dev, number):
    return [r.pr_number for r in dev.payloads("PrMergeRequested")].count(number)


def merge_with_retargets_failing(dev, one, monkeypatch):
    """Merge One, then fail every retarget until `monkeypatch` is undone."""
    dev.answer(dev.open_note(task_id=one.id, kind="review").id, "approve")

    def set_base(*_args):
        msg = "gh api: HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "pr_set_base", set_base)
    dev.drive()


def test_a_retarget_that_fails_after_the_merge_is_retried_alone(dev, monkeypatch):
    one, two_id, number = stacked_at_base_wait(dev)

    merge_with_retargets_failing(dev, one, monkeypatch)

    assert len(dev.github.merges) == 1
    assert [n for n in dev.notes(kind="info") if n.title.startswith("Restacked")] == []
    assert merges_asked(dev, number) == 0
    note = dev.open_note(kind="decide", task_id=two_id)
    assert note.title == "Could not move the PR to the base branch"
    monkeypatch.undo()
    dev.answer(note.id, "retry")
    dev.drive()

    assert len(dev.github.merges) == 1
    assert dev.github.pr(REPO, number)["base"] == "main"
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None


def stacked_and_validating(dev):
    """One at its merge gate, Two built on it with its validate Step running."""
    one, two_id = dev.stacked_pair()
    for _ in range(2):
        dev.finish_step(dev.latest_step(two_id).id, task_plan_done())
        dev.drive()
        dev.answer(dev.open_note(kind="review", task_id=two_id).id, "approve")
        dev.drive()
    number = dev.open_pr(two_id, {"docs/two.md": "two\n"})
    dev.finish_step(dev.latest_step(two_id).id, execute_done(number))
    dev.drive()
    dev.activate_step(dev.latest_step(two_id).id)
    return one, two_id, number


def test_retry_goes_on_after_a_retarget_that_failed_as_a_step_ended(dev, monkeypatch):
    one, two_id, number = stacked_and_validating(dev)
    validate = dev.latest_step(two_id)
    merge_with_retargets_failing(dev, one, monkeypatch)
    dev.finish_step(validate.id, validate_done("pass"))
    dev.drive()
    assert merges_asked(dev, number) == 0
    monkeypatch.undo()

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert dev.task(two_id).state == "active"
    again = dev.latest_step(two_id)
    assert (again.kind, again.state, again.id != validate.id) == (
        "validate",
        "pending",
        True,
    )


def test_a_stacked_merge_is_not_requested_though_the_pr_targets_the_base_branch(dev):
    """A failed merge of the Task beneath can leave the pull request there."""
    _one, two_id, number = stacked_and_validating(dev)
    dev.github.pr(REPO, number)["base"] = "main"

    dev.finish_step(dev.latest_step(two_id).id, validate_done("pass"))
    dev.drive()

    assert dev.task(two_id).blocked_reason == "awaiting base merge"
    assert merges_asked(dev, number) == 0


def comment_pending_as_the_base_merges(dev):
    """Two's PR gets a comment, and One merges while the Manager is asked about it."""
    one, two_id, number = stacked_at_base_wait(dev)
    dev.github.add_comment(REPO, number, "stranger", "rename foo")
    dev.sweep()
    dev.drive()
    merge_beneath(dev, one)
    assert dev.github.merges == []
    return one, two_id, number


def test_dismissing_a_comment_after_the_base_merged_restacks_and_asks_once(dev):
    one, two_id, number = comment_pending_as_the_base_merges(dev)

    dev.manage_approved(
        one.project_id,
        "dismiss_items",
        "Not needed.",
        item_ids=dev.unhandled_item_ids(two_id),
    )

    assert len(dev.github.merges) == 1
    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"
    assert merges_asked(dev, number) == 1


def test_a_dismissal_with_a_check_waiting_restacks_before_execute(dev):
    one, two_id, number = comment_pending_as_the_base_merges(dev)
    comments = dev.unhandled_item_ids(two_id)
    dev.github.add_check(REPO, number, "lint", "failure")
    dev.sweep()
    dev.drive()

    dev.manage_approved(
        one.project_id, "dismiss_items", "Not needed.", item_ids=comments
    )

    assert len(dev.github.merges) == 1
    execute = dev.latest_step(two_id)
    assert (execute.kind, execute.state) == ("execute", "pending")
    assert [c.name for c in StepInput.from_json(execute.input).checks] == ["lint"]
    assert merges_asked(dev, number) == 0


def test_a_restack_owed_waits_while_a_dismissal_leaves_a_comment(dev):
    one, two_id, number = comment_pending_as_the_base_merges(dev)
    dev.github.add_comment(REPO, number, "stranger", "and bar")
    dev.sweep()
    dev.drive()
    first, _ = dev.unhandled_item_ids(two_id)

    dev.manage_approved(one.project_id, "dismiss_items", "A nit.", item_ids=[first])

    assert dev.github.merges == []
    assert dev.latest_manage(one.project_id).state == "pending"


def test_going_to_the_merge_after_the_base_merged_restacks_and_asks_once(dev):
    one, two_id, number = stacked_and_validating(dev)
    rounds_spent(dev, two_id)
    merge_beneath(dev, one)
    assert dev.github.merges == []

    dev.answer(recommended(dev, two_id).id, "go_to_merge")
    dev.drive()

    assert len(dev.github.merges) == 1
    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"
    assert merges_asked(dev, number) == 1


def test_a_merge_asked_for_while_awaiting_the_merged_base_is_requested_once(dev):
    """The restack asks for the merge itself when the Task was waiting for its base."""
    one, two_id, number = stacked_at_base_wait(dev)
    dev.github.merge_on_github(REPO, one.pr_number, "robbie-sp")
    dev.complete_task(one.id)

    with dev.tx() as db:
        task = db.get_one(TaskRow, two_id)
        github.request_merge(
            dev.manager, db, task, github.latest_step(db, task, "validate")
        )

    assert dev.task(two_id).state == "active"
    assert merges_asked(dev, number) == 1


def test_a_restack_that_conflicts_on_the_way_to_the_merge_goes_to_execute(dev):
    one, two_id, number = comment_pending_as_the_base_merges(dev)
    dev.github.set_merge_conflicts(row(dev, two_id).branch, ["a.py"])

    dev.manage_approved(
        one.project_id,
        "dismiss_items",
        "Not needed.",
        item_ids=dev.unhandled_item_ids(two_id),
    )

    assert merges_asked(dev, number) == 0
    assert (dev.latest_step(two_id).kind, dev.task(two_id).state) == (
        "execute",
        "active",
    )


def test_a_restack_that_fails_on_the_way_to_the_merge_asks_the_owner(dev):
    one, two_id, number = comment_pending_as_the_base_merges(dev)
    dev.github.refuse_next_update("push refused")

    dev.manage_approved(
        one.project_id,
        "dismiss_items",
        "Not needed.",
        item_ids=dev.unhandled_item_ids(two_id),
    )

    assert merges_asked(dev, number) == 0
    assert dev.task(two_id).blocked_reason == "restack failed"
    note = dev.open_note(kind="decide", task_id=two_id)
    assert note.title == "Could not update the Task's branch"


# The pull request closed because its base branch was deleted


def merge_on_github_site(dev, one):
    """The owner merges One on GitHub, which deletes its branch."""
    dev.github.merge_on_github(REPO, one.pr_number, "robbie-sp")
    dev.github.delete_branch(REPO, row(dev, one.id).branch)
    dev.sweep()
    dev.drive()


def test_a_pr_closed_with_its_base_branch_asks_the_owner_and_retry_goes_on(dev):
    one, two_id, number = stacked_at_base_wait(dev)

    merge_on_github_site(dev, one)

    task = dev.task(two_id)
    assert (task.state, task.blocked_on) == ("blocked", "owner")
    # A push now would stop GitHub reopening it.
    assert dev.github.merges == []
    note = dev.open_note(kind="decide", task_id=two_id)
    assert f"PR #{number}" in note.title
    assert [r["id"] for r in note.responses] == ["retry", "abandon_task"]

    dev.answer(note.id, "retry")
    dev.drive()

    assert dev.github.pr(REPO, number)["state"] == "open"
    assert dev.github.merges == [(REPO, row(dev, two_id).branch, "main", one.pr_number)]
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None
    assert merges_asked(dev, number) == 1


def test_a_pr_closed_with_its_base_after_the_restack_is_taken_from_its_gate(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    merge_beneath(dev, one)
    held = dev.open_note(task_id=two_id, kind="review")
    assert row(dev, two_id).base_task_id is None
    dev.github.pr(REPO, number)["base"] = "gone"
    dev.github.delete_branch(REPO, "gone")

    dev.sweep()
    dev.drive()

    assert dev.request(held.request_id).state == "withdrawn"
    assert dev.note(held.id).state == "cleared"
    assert dev.task(two_id).state == "blocked"

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert dev.github.pr(REPO, number)["state"] == "open"
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None


def test_retry_goes_on_to_the_merge_the_owner_chose_despite_the_verdict(dev):
    one, two_id, number = stacked_and_validating(dev)
    rounds_spent(dev, two_id)
    dev.answer(recommended(dev, two_id).id, "go_to_merge")
    dev.drive()
    assert dev.task(two_id).blocked_reason == "awaiting base merge"
    merge_on_github_site(dev, one)

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"
    assert merges_asked(dev, number) == 1


def reopened_on_github(dev, number):
    dev.services.github.pr_reopen(REPO, number)
    dev.github.add_check(REPO, number, "tests", "success")
    dev.sweep()
    dev.drive()


def test_a_pr_the_owner_reopened_on_github_goes_on_when_its_checks_pass(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)

    reopened_on_github(dev, number)

    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"
    assert merges_asked(dev, number) == 1


def test_a_pr_reopened_before_the_poll_saw_it_closed_goes_on(dev):
    """No item says it was closed, so its checks are all that can wake the Task."""
    one, two_id, number = stacked_at_base_wait(dev)
    dev.answer(dev.open_note(task_id=one.id, kind="review").id, "approve")
    dev.github.close_on_github(REPO, number)
    dev.drive()
    assert dev.task(two_id).blocked_reason == "PR closed on GitHub"

    reopened_on_github(dev, number)

    assert dev.task(two_id).blocked_reason == "awaiting approval: merge_pr"


def test_a_failing_check_on_a_reopened_pr_goes_to_execute(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)
    dev.services.github.pr_reopen(REPO, number)
    dev.github.add_check(REPO, number, "tests", "failure")

    dev.sweep()
    dev.drive()

    assert (dev.latest_step(two_id).kind, dev.task(two_id).state) == (
        "execute",
        "active",
    )


def test_a_conflict_on_a_reopened_pr_is_met_by_its_restack_first(dev):
    """Until the restack, the branch is still built on the Task beneath."""
    one, two_id, number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)
    dev.services.github.pr_reopen(REPO, number)
    dev.github.set_mergeable(REPO, number, "conflicting")

    dev.sweep()
    dev.drive()

    assert dev.github.merges == [(REPO, row(dev, two_id).branch, "main", one.pr_number)]
    assert row(dev, two_id).base_task_id is None
    assert dev.latest_step(two_id).kind == "execute"


def test_a_closed_pr_is_not_pushed_to_on_the_way_to_its_merge(dev):
    """GitHub would not reopen it, and the poll has not read that it closed."""
    task_id, number = dev.task_validating()
    dev.github.set_behind(REPO, number)
    dev.github.close_on_github(REPO, number)

    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()

    assert dev.github.updated_branches == []
    assert dev.task(task_id).blocked_reason == "PR closed on GitHub"


def test_a_reopening_github_refuses_is_said_and_can_be_abandoned(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)
    dev.github.pr(REPO, number)["force_pushed"] = True

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert dev.task(two_id).state == "blocked"
    assert dev.github.merges == []
    note = dev.open_note(kind="decide", task_id=two_id)
    assert "Could not open the pull request." in note.body_md

    dev.answer(note.id, "abandon_task")
    dev.drive()

    assert dev.task(two_id).state == "abandoned"


def test_a_pr_closed_with_its_base_during_a_session_waits_at_its_merge(dev):
    one, two_id, number = stacked_and_validating(dev)

    merge_on_github_site(dev, one)
    note = dev.open_note(kind="decide", task_id=two_id)
    assert dev.task(two_id).state == "active"
    dev.finish_step(dev.latest_step(two_id).id, validate_done("pass"))
    dev.drive()

    assert dev.task(two_id).state == "blocked"
    assert dev.github.merges == []

    dev.answer(note.id, "retry")
    dev.drive()

    assert dev.github.pr(REPO, number)["base"] == "main"
    assert row(dev, two_id).base_task_id is None
    assert merges_asked(dev, number) == 1


def test_a_conflict_after_the_reopening_goes_to_execute(dev):
    one, two_id, _number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)
    dev.github.set_merge_conflicts(row(dev, two_id).branch, ["a.py"])

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert dev.latest_step(two_id).kind == "execute"
    assert dev.task(two_id).state == "active"


def test_a_comment_on_the_closed_pr_is_answered_before_its_merge(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    merge_on_github_site(dev, one)
    dev.github.add_comment(REPO, number, "stranger", "rename foo")
    dev.sweep()
    dev.drive()

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "retry")
    dev.drive()

    assert merges_asked(dev, number) == 0
    inp = StepInput.from_json(dev.latest_manage(one.project_id).input)
    assert (inp.fork, inp.scope_task_id) == ("comments", two_id)


def test_a_stacked_pr_the_owner_closed_abandons_its_task(dev):
    _one, two_id, number = stacked_at_base_wait(dev)

    dev.github.close_on_github(REPO, number)
    dev.sweep()
    dev.drive()

    assert dev.task(two_id).state == "abandoned"


def test_new_commits_on_the_task_beneath_merge_into_the_task_above(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    branch_one = row(dev, one.id).branch
    dev.answer(
        dev.open_note(task_id=one.id, kind="review").id, "request_changes", "Fix it"
    )
    dev.drive()
    dev.github.set_head_sha(REPO, one.pr_number, "sha-1-1")
    dev.github.set_branch_tip(branch_one, "sha-1-1")

    dev.finish_step(dev.latest_step(one.id).id, execute_done(one.pr_number))
    dev.drive()

    assert dev.github.merges == [(REPO, row(dev, two_id).branch, branch_one, None)]
    assert row(dev, two_id).base_task_id == one.id
    assert dev.github.pr(REPO, number)["base"] == branch_one
    assert dev.task(two_id).blocked_reason == "awaiting base merge"


def test_no_merge_when_the_beneath_tip_did_not_move(dev):
    one, _two_id, _ = stacked_at_base_wait(dev)
    dev.answer(
        dev.open_note(task_id=one.id, kind="review").id, "request_changes", "Fix it"
    )
    dev.drive()

    dev.finish_step(dev.latest_step(one.id).id, execute_done(one.pr_number))
    dev.drive()

    assert dev.github.merges == []


def test_the_merge_waits_for_a_running_step_of_the_task_above(dev):
    one, two_id = dev.stacked_pair()
    dev.github.set_branch_tip("main", "m1")
    dev.activate_step(dev.latest_step(two_id).id)

    merge_beneath(dev, one)

    assert dev.github.merges == []
    assert row(dev, two_id).base_task_id == one.id

    dev.finish_step(dev.latest_step(two_id).id, task_plan_done())
    dev.drive()

    assert dev.github.merges == [(REPO, row(dev, two_id).branch, "main", one.pr_number)]
    assert row(dev, two_id).base_task_id is None


# The Task beneath is abandoned


def abandon_beneath(dev, one):
    dev.owner_abandons_task(one.id)


def recommends(dev, two_id, action, **fields):
    """The Manager's Step about the Task above recommends `action`; return the Note."""
    dev.manage(dev.task(two_id).project_id, action, "It follows.", **fields)
    (note,) = [
        n
        for n in dev.notes(state="open", kind="decide", task_id=two_id)
        if "manage_step_id" in n.provenance
    ]
    return note


def test_an_abandoned_base_asks_the_manager_and_holds_the_task_above(dev):
    one, two_id = dev.stacked_pair()

    abandon_beneath(dev, one)

    step = dev.latest_manage(one.project_id)
    inp = StepInput.from_json(step.input)
    assert (inp.fork, inp.scope_task_id) == ("beneath", two_id)
    assert dev.notes(kind="decide", task_id=two_id) == []
    assert dev.task(two_id).state == "blocked"
    note = recommends(dev, two_id, "rebase")
    assert note.title == "Move onto the base branch"
    assert [r["id"] for r in note.responses] == [
        "do_it",
        "abandon_task",
        "something_else",
    ]
    assert dev.task(two_id).state == "blocked"
    assert dev.github.merges == []


def test_rebase_drops_the_abandoned_work_and_goes_on(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    abandon_beneath(dev, one)
    assert dev.github.merges == []

    dev.answer(recommends(dev, two_id, "rebase").id, "do_it")
    dev.drive()

    assert dev.github.merges == [(REPO, row(dev, two_id).branch, "main", one.pr_number)]
    assert row(dev, two_id).base_task_id is None
    assert dev.github.pr(REPO, number)["base"] == "main"
    assert dev.open_note(task_id=two_id, kind="review").request_id is not None


def test_rebase_unblocks_a_task_that_was_running(dev):
    one, two_id = dev.stacked_pair()
    dev.finish_step(dev.latest_step(two_id).id, task_plan_done())
    dev.drive()
    abandon_beneath(dev, one)
    # Two's design gate is open: it is held, not running.
    note = recommends(dev, two_id, "rebase")

    dev.answer(note.id, "do_it")
    dev.drive()

    assert row(dev, two_id).base_task_id is None


def test_re_plan_restacks_then_plans_again_with_guidance(dev):
    one, two_id = dev.stacked_pair()
    abandon_beneath(dev, one)

    dev.answer(recommends(dev, two_id, "replan").id, "do_it")
    dev.drive()

    assert row(dev, two_id).base_task_id is None
    step = dev.latest_step(two_id)
    assert step.kind == "plan"
    assert "One (#" in (StepInput.from_json(step.input).guidance or "")
    assert dev.task(two_id).state == "active"


def test_reopening_the_pr_asks_for_no_merge_of_a_task_being_planned_again(dev):
    one, two_id, number = stacked_at_base_wait(dev)
    beneath = row(dev, one.id).branch
    abandon_beneath(dev, one)
    note = recommends(dev, two_id, "replan")
    dev.github.delete_branch(REPO, beneath)
    dev.sweep()
    dev.drive()
    closed = dev.open_note(kind="decide", task_id=two_id)
    assert "was closed" in closed.title
    dev.answer(note.id, "do_it")
    dev.drive()
    assert dev.latest_step(two_id).kind == "plan"

    dev.answer(closed.id, "retry")
    dev.drive()

    assert merges_asked(dev, number) == 0
    assert dev.latest_step(two_id).kind == "plan"


def test_abandon_abandons_the_task_above_too(dev):
    one, two_id = dev.stacked_pair()
    abandon_beneath(dev, one)

    dev.answer(recommends(dev, two_id, "rebase").id, "abandon_task")
    dev.drive()

    assert dev.task(two_id).state == "abandoned"


def test_the_offered_moves_for_a_task_beneath_hold_no_abandon():
    assert set(offered(1, "beneath")) == {"rebase", "replan", "none"}


def test_a_note_raised_before_the_manager_still_answers(dev, monkeypatch):
    one, two_id = dev.stacked_pair()
    # Before the Manager judged the fork, no Step was asked about the abandonment.
    monkeypatch.setattr("development.manager.ask.ask", lambda *_a, **_k: None)
    abandon_beneath(dev, one)
    with dev.tx() as db:
        dev.manager.note(db, _old_beneath_note(db, two_id, one.id))
    dev.drive()

    dev.answer(dev.open_note(kind="decide", task_id=two_id).id, "rebase")
    dev.drive()

    assert row(dev, two_id).base_task_id is None


def _old_beneath_note(db, two_id, one_id):
    task = db.get_one(TaskRow, two_id)
    return NoteRaiseRequested(
        kind="decide",
        title="Task beneath abandoned: Two",
        why="Old.",
        body_md="Old.",
        responses=[
            NoteResponse(id="rebase", label="Rebase", starts="the rebase"),
            NoteResponse(id="re_plan", label="Re-plan", starts="a re-plan"),
            ABANDON_TASK,
        ],
        priority="high",
        provenance=_provenance(
            project_id=task.project_id,
            task_id=task.id,
            stack="beneath_abandoned",
            beneath_id=one_id,
        ),
        project_id=task.project_id,
        task_id=task.id,
    )


def test_an_abandoned_project_raises_no_stacking_note(dev):
    one, two_id = dev.stacked_pair()
    with dev.tx() as db:
        dev.manager.abandon_project(db, one.project_id, "No longer wanted")
    dev.drive()

    assert dev.notes(kind="decide", task_id=two_id) == []


def test_a_task_above_with_no_branch_is_only_re_recorded(dev):
    one, two_id = dev.stacked_pair()
    with dev.tx() as db, writing_as(db, "development"):
        db.get_one(DevTaskRow, two_id).branch = None
    abandon_beneath(dev, one)

    dev.answer(recommends(dev, two_id, "rebase").id, "do_it")
    dev.drive()

    assert dev.github.merges == []
    assert row(dev, two_id).base_task_id is None


def test_retry_after_the_base_was_abandoned_meanwhile_waits_for_the_decision(dev):
    one, two_id, _ = stacked_at_base_wait(dev)
    dev.github.refuse_next_update("push refused")
    dev.answer(
        dev.open_note(task_id=one.id, kind="review").id, "request_changes", "Fix it"
    )
    dev.drive()
    dev.github.set_head_sha(REPO, one.pr_number, "sha-1-1")
    dev.finish_step(dev.latest_step(one.id).id, execute_done(one.pr_number))
    dev.drive()
    failed = dev.open_note(kind="decide", task_id=two_id)
    assert failed.title == "Could not update the Task's branch"
    abandon_beneath(dev, one)

    dev.answer(failed.id, "retry")
    dev.drive()

    assert dev.github.merges == []
    assert dev.latest_manage(one.project_id).state == "pending"

    dev.answer(recommends(dev, two_id, "rebase").id, "do_it")
    dev.drive()

    assert dev.github.merges[-1][2] == "main"
    assert row(dev, two_id).base_task_id is None
