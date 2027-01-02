"""Approved moves at a Task's fork: each leaves it going on, asking or waiting."""

from typing import TYPE_CHECKING

import pytest
from manager_support import (
    FULL_CHECK,
    REPO,
    create_ops,
    execute_done,
    needs_input,
    plan_done,
    report,
    rounds_spent,
    spike_outcome,
    task_plan_done,
    validate_done,
)

from development.forks import Fork, offered
from development.models import DevTaskRow
from development.outcomes import (
    DocumentOutcome,
    ExecuteOutcome,
    Flag,
    ValidateOutcome,
)
from development.steps import StepInput

if TYPE_CHECKING:
    from collections.abc import Callable


def fork_note(dev, task_id, fork):
    """The open Note recommending a move at `fork` about the Task."""
    (note,) = [
        n
        for n in dev.notes(state="open", kind="decide", task_id=task_id)
        if n.provenance.get("fork") == fork
    ]
    return note


def answer(dev, note, response):
    dev.answer(note.id, response)
    dev.drive()


def finish(dev, task_id, outcome):
    dev.finish_step(dev.latest_step(task_id).id, outcome)
    dev.drive()


def approve(dev, task_id):
    answer(dev, dev.open_note(kind="review", task_id=task_id), "approve")


def re_plan(dev, task_id, **fields):
    """The Manager recommends planning the Task again and the owner agrees."""
    project_id = dev.task(task_id).project_id
    dev.manage_approved(project_id, "replan", "The plan is wrong.", **fields)


def kinds(dev, task_id):
    return [step.kind for step in dev.steps(task_id=task_id)]


def not_applied(dev):
    return [n for n in dev.notes(kind="info") if n.title.startswith("Not applied:")]


# Planning the Task again


def test_a_re_plan_after_spent_rounds_plans_the_task_again(dev):
    task_id, number = dev.task_validating()
    rounds_spent(dev, task_id)

    re_plan(dev, task_id, guidance="Cut X")

    assert dev.task(task_id).state == "active"
    planning = dev.latest_step(task_id)
    assert (planning.kind, planning.state) == ("plan", "pending")
    inp = StepInput.from_json(planning.input)
    assert (inp.guidance, [f.problem for f in inp.findings]) == ("Cut X", ["Gap"])
    assert inp.comments == []

    finish(dev, task_id, task_plan_done())

    assert dev.task(task_id).blocked_reason == "awaiting approval: accept_task_plan"
    assert dev.latest_step(task_id).id == planning.id

    approve(dev, task_id)

    execute = dev.latest_step(task_id)
    assert (execute.kind, execute.state) == ("execute", "pending")
    row = dev.get(DevTaskRow, task_id)
    assert (row.validate_failures, row.pr_number) == (0, number)

    finish(dev, task_id, execute_done(number))
    finish(dev, task_id, validate_done("fail", ["F2"]))

    again = dev.latest_step(task_id)
    assert (again.kind, again.state) == ("execute", "pending")


def stopped_at(dev, kind):
    """A Task whose `kind` Step stopped with a question; return its id."""
    if kind == "execute":
        task_id = dev.task_executing()
        finish(dev, task_id, needs_input("Which?", ExecuteOutcome))
        return task_id
    if kind == "validate":
        task_id, _ = dev.task_validating()
        finish(dev, task_id, needs_input("Which?", ValidateOutcome))
        return task_id
    task_id = dev.build_tasks(dev.project_with_tasks("One"))[0].id
    if kind == "plan":
        finish(dev, task_id, task_plan_done())
        approve(dev, task_id)
    finish(dev, task_id, needs_input("Which?", DocumentOutcome))
    return task_id


@pytest.mark.parametrize(
    ("asker", "planning"),
    [
        ("design", "design"),
        ("plan", "plan"),
        ("execute", "plan"),
        ("validate", "plan"),
    ],
)
def test_a_re_plan_at_a_stop_reruns_the_latest_planning_step(dev, asker, planning):
    task_id = stopped_at(dev, asker)

    re_plan(dev, task_id)

    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == (planning, "pending")
    assert StepInput.from_json(step.input).guidance == "The plan is wrong."


def test_a_re_plan_keeps_the_planning_steps_input(dev):
    task_id = dev.task_at_task_plan_gate()
    note = dev.open_note(kind="review", task_id=task_id)
    dev.answer(note.id, "request_changes", "Smaller")
    dev.drive()
    finish(dev, task_id, needs_input("Which?"))

    re_plan(dev, task_id, guidance="Cut X")

    inp = StepInput.from_json(dev.latest_step(task_id).input)
    assert (inp.feedback, inp.guidance) == ("Smaller", "Cut X")


def test_a_re_plan_after_execute_stops_carries_the_failed_findings(dev):
    task_id, _ = dev.task_validating()
    finish(dev, task_id, validate_done("fail", ["F1"]))
    finish(dev, task_id, needs_input("Which?", ExecuteOutcome))

    re_plan(dev, task_id)

    inp = StepInput.from_json(dev.latest_step(task_id).input)
    assert [f.problem for f in inp.findings] == ["F1"]


def comment_and_check(dev, move="execute"):
    """A Task with a comments question open and execute pending for a failing check.

    Return the Task and the comment.
    """
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "stranger", "rename foo")
    dev.github.add_check(t.repo, t.pr_number, "lint", "failure")
    dev.sweep()
    dev.drive()
    (comment,) = dev.unhandled_item_ids(t.id)
    dev.manage(t.project_id, move, "Because.", item_ids=[comment])
    return t, comment


def fix_the_check(dev, t):
    """The pending execute Step ends, and its push leaves the failing check behind."""
    dev.github.set_head_sha(t.repo, t.pr_number, "sha-fixed")
    finish(dev, t.id, execute_done(t.pr_number))


def two_questions(dev, fork="rounds"):
    """A Task with a comments question open, and a question at `fork` since.

    Return the Task and the comment.
    """
    t, comment = comment_and_check(dev)
    if fork == "stop":
        finish(dev, t.id, needs_input("Which?", ExecuteOutcome))
    else:
        finish(dev, t.id, execute_done(t.pr_number))
        rounds_spent(dev, t.id)
    return t, comment


@pytest.mark.parametrize("response", ["do_it", "dismiss_all"])
@pytest.mark.parametrize("planning", ["pending", "spiking", "at its gate"])
def test_a_comments_answer_is_not_applied_while_the_task_is_planned_again(
    dev, planning, response
):
    t, comment = two_questions(dev)
    dev.manage(t.project_id, "replan", "The plan is wrong.")
    answer(dev, fork_note(dev, t.id, "rounds"), "do_it")
    if planning == "spiking":
        asking = needs_input("Which?").model_copy(update={"spikes": ["Does A?"]})
        finish(dev, t.id, asking)
    if planning == "at its gate":
        finish(dev, t.id, task_plan_done())
    task = dev.task(t.id)
    before = (task.state, task.blocked_reason, kinds(dev, t.id))

    answer(dev, fork_note(dev, t.id, "comments"), response)

    task = dev.task(t.id)
    assert (task.state, task.blocked_reason, kinds(dev, t.id)) == before
    assert not dev.item(comment).handled
    assert len(not_applied(dev)) == 1

    if planning == "spiking":
        finish(dev, t.id, spike_outcome("It does."))
    if planning != "at its gate":
        finish(dev, t.id, task_plan_done())
    approve(dev, t.id)
    finish(dev, t.id, execute_done(t.pr_number))
    finish(dev, t.id, validate_done("pass"))

    again = dev.latest_manage(t.project_id)
    assert (again.state, StepInput.from_json(again.input).fork) == (
        "pending",
        "comments",
    )


@pytest.mark.parametrize("fork", ["stop", "rounds"])
def test_a_re_plan_is_not_applied_once_another_step_is_pending(dev, fork):
    t, _comment = two_questions(dev, fork)
    dev.manage(t.project_id, "replan", "The plan is wrong.")
    answer(dev, fork_note(dev, t.id, "comments"), "do_it")
    plans = kinds(dev, t.id).count("plan")

    answer(dev, fork_note(dev, t.id, fork), "do_it")

    pending = [s.kind for s in dev.steps(task_id=t.id) if s.state == "pending"]
    assert pending == ["execute"]
    assert kinds(dev, t.id).count("plan") == plans
    assert len(not_applied(dev)) == 1


def test_the_owners_words_on_a_re_plan_reach_the_manager_beside_a_pending_step(dev):
    t, _comment = two_questions(dev)
    dev.manage(t.project_id, "replan", "The plan is wrong.")
    answer(dev, fork_note(dev, t.id, "comments"), "do_it")

    note = fork_note(dev, t.id, "rounds")
    dev.answer(note.id, "something_else", "Wait for it")
    dev.drive()

    inp = StepInput.from_json(dev.latest_manage(t.project_id).input)
    assert (inp.fork, inp.owner_text) == ("rounds", "Wait for it")
    assert not_applied(dev) == []


@pytest.mark.parametrize("planning", ["pending", "at its gate"])
@pytest.mark.parametrize("move", ["execute", "answer", "replan"])
def test_an_older_stop_answer_is_not_applied_once_the_task_is_planned_again(
    dev, move, planning
):
    t, _comment = two_questions(dev, "stop")
    dev.manage(t.project_id, move, "Because.", **FIELDS["stop", move])
    older = fork_note(dev, t.id, "stop")
    answer(dev, fork_note(dev, t.id, "comments"), "do_it")
    fix_the_check(dev, t)
    rounds_spent(dev, t.id)
    dev.manage(t.project_id, "replan", "The plan is wrong.")
    answer(dev, fork_note(dev, t.id, "rounds"), "do_it")
    if planning == "at its gate":
        finish(dev, t.id, task_plan_done())
    task = dev.task(t.id)
    before = (task.state, task.blocked_reason, kinds(dev, t.id))

    answer(dev, older, "do_it")

    task = dev.task(t.id)
    assert (task.state, task.blocked_reason, kinds(dev, t.id)) == before
    assert len(not_applied(dev)) == 1


@pytest.mark.parametrize("since", ["execute", "validate", "validate failed"])
def test_go_to_merge_is_not_applied_once_the_task_has_gone_on(dev, since):
    t, _comment = two_questions(dev)
    dev.manage(t.project_id, "none", "Yours to judge.")
    older = fork_note(dev, t.id, "rounds")
    answer(dev, fork_note(dev, t.id, "comments"), "do_it")
    if since != "execute":
        fix_the_check(dev, t)
    if since == "validate failed":
        fail_twice_the_step(dev, t.id)
    task = dev.task(t.id)
    before = (task.state, task.blocked_reason, kinds(dev, t.id))
    merges = len(dev.payloads("PrMergeRequested"))

    answer(dev, older, "go_to_merge")

    task = dev.task(t.id)
    assert (task.state, task.blocked_reason, kinds(dev, t.id)) == before
    assert len(dev.payloads("PrMergeRequested")) == merges
    assert len(not_applied(dev)) == 1


# Every offered move leaves the Task going on, asking or waiting


def assert_goes_on(dev, task_id):
    """Something runs, asks or waits: the Task cannot be idle for good."""
    task = dev.task(task_id)
    steps = dev.steps(task_id=task_id)
    if task.state == "active":
        assert {s.state for s in steps} & {"pending", "active"}, "nothing runs"
        return
    assert task.state == "blocked"
    asking = [
        n
        for n in dev.notes(state="open", task_id=task_id)
        if n.kind in {"question", "decide", "review"}
    ]
    judging = [
        s
        for s in dev.manage_steps(task.project_id)
        if StepInput.from_json(s.input).scope_task_id == task_id
        and s.state in {"pending", "active"}
    ]
    assert asking or judging or task.blocked_on == "world", "nothing asks or waits"


def asked_at_stop(dev):
    return stopped_at(dev, "design")


def asked_at_rounds(dev):
    task_id, _ = dev.task_validating()
    rounds_spent(dev, task_id)
    return task_id


def asked_at_comments(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "stranger", "rename foo")
    dev.sweep()
    dev.drive()
    return t.id


ASKED: dict[Fork, Callable] = {
    "stop": asked_at_stop,
    "rounds": asked_at_rounds,
    "comments": asked_at_comments,
}
ANSWER = {"answer": "core.work", "source": "the Project design"}
# The fields each offered move needs; a move with no entry fails the test.
FIELDS = {
    ("stop", "execute"): {},
    ("stop", "replan"): {"guidance": "Cut X"},
    ("stop", "answer"): ANSWER,
    ("stop", "none"): {},
    ("rounds", "execute"): {"guidance": "A hint"},
    ("rounds", "replan"): {"guidance": "Cut X"},
    ("rounds", "none"): {},
    ("comments", "execute"): {"item_ids": []},
    ("comments", "dismiss_items"): {"item_ids": []},
    ("comments", "none"): {},
}


@pytest.mark.parametrize(
    ("fork", "action"),
    [(fork, action) for fork in ASKED for action in offered(1, fork)],
)
def test_an_approved_move_leaves_the_task_going_or_asking(dev, fork, action):
    task_id = ASKED[fork](dev)
    project_id = dev.task(task_id).project_id
    fields = dict(FIELDS[fork, action])
    if "item_ids" in fields:
        fields["item_ids"] = dev.unhandled_item_ids(task_id)

    # A `none` Note has no "Do it": the move is the Note itself.
    apply = dev.manage if action == "none" else dev.manage_approved
    apply(project_id, action, "Because.", **fields)

    assert_goes_on(dev, task_id)


# An open Note recommending a move its fork does not offer


def assert_asked_again(dev, project_id, asked):
    """The move was not applied and the same question waits on the Manager."""
    assert len(not_applied(dev)) == 1
    again = dev.latest_manage(project_id)
    assert (again.state, again.id != asked.id) == ("pending", True)
    before, after = (StepInput.from_json(s.input) for s in (asked, again))
    assert (after.fork, after.scope_task_id, after.trigger_fact_id) == (
        before.fork,
        before.scope_task_id,
        before.trigger_fact_id,
    )


@pytest.mark.parametrize(
    ("fork", "action"),
    [
        ("stop", "plan"),
        ("stop", "design"),
        ("rounds", "plan"),
        ("rounds", "design"),
        ("rounds", "answer"),
        ("comments", "plan"),
        ("comments", "design"),
        ("comments", "answer"),
    ],
)
def test_an_older_note_whose_move_is_not_offered_is_asked_again(dev, fork, action):
    task_id = ASKED[fork](dev)
    project_id = dev.task(task_id).project_id
    asked = dev.latest_manage(project_id)
    dev.manage(project_id, action, "Because.", **(ANSWER if action == "answer" else {}))
    steps = dev.steps(task_id=task_id)
    unhandled = dev.unhandled_item_ids(task_id)

    answer(dev, fork_note(dev, task_id, fork), "do_it")

    assert dev.task(task_id).state == "blocked"
    assert [s.id for s in dev.steps(task_id=task_id)] == [s.id for s in steps]
    assert dev.unhandled_item_ids(task_id) == unhandled
    assert_asked_again(dev, project_id, asked)


def flagged_project(dev):
    task_id, _ = dev.task_validating()
    outcome = validate_done("pass").model_copy(
        update={"flags": [FLAG], "report": report(), "check": FULL_CHECK}
    )
    finish(dev, task_id, outcome)
    return dev.task(task_id).project_id


def noted_project(dev):
    project_id = dev.new_project()
    dev.raise_note("Rework it", project_id=project_id)
    dev.drive()
    return project_id


def idle_project(dev):
    return dev.project_stalled()


FLAG = Flag(what="A thing.", why="It matters.", suggestion="Do it.")


@pytest.mark.parametrize(
    "project",
    [flagged_project, noted_project, idle_project],
    ids=["flag", "owner_note", "idle"],
)
def test_an_older_project_answer_is_asked_again(dev, project):
    project_id = project(dev)
    asked = dev.latest_manage(project_id)
    dev.manage(project_id, "answer", "Because.", **ANSWER)
    (note,) = dev.notes(state="open", kind="decide", project_id=project_id)
    steps = len(dev.project_steps(project_id))

    answer(dev, note, "do_it")

    assert len(dev.project_steps(project_id)) == steps + 1
    assert_asked_again(dev, project_id, asked)


# Project work beside a waiting Task


def decline(dev, project_id):
    finish_project_step(dev, project_id, plan_done(create_ops("Fix")))
    answer(dev, dev.open_note(kind="review", project_id=project_id), "decline")


def apply_change(dev, project_id):
    finish_project_step(dev, project_id, plan_done(create_ops("Fix")))
    answer(dev, dev.open_note(kind="review", project_id=project_id), "approve")


def change_nothing(dev, project_id):
    finish_project_step(dev, project_id, plan_done())


def fail_twice(dev, project_id):
    for _ in range(2):
        dev.fail_step(dev.latest_project_step(project_id).id)
        dev.drive()


def accept_design(dev, project_id):
    finish_project_step(dev, project_id, task_plan_done())
    answer(dev, dev.open_note(kind="review", project_id=project_id), "approve")


def send_design_back(dev, project_id):
    finish_project_step(dev, project_id, task_plan_done())
    note = dev.open_note(kind="review", project_id=project_id)
    dev.answer(note.id, "request_changes", "Not like that")
    dev.drive()


def finish_project_step(dev, project_id, outcome):
    dev.finish_step(dev.latest_project_step(project_id).id, outcome)
    dev.drive()


@pytest.mark.parametrize(
    ("move", "end"),
    [
        ("plan", apply_change),
        ("plan", decline),
        ("plan", change_nothing),
        ("plan", fail_twice),
        ("design", accept_design),
        ("design", send_design_back),
        ("design", fail_twice),
    ],
    ids=[
        "change applied",
        "change declined",
        "empty change",
        "plan failed",
        "design accepted",
        "design sent back",
        "design failed",
    ],
)
def test_project_work_leaves_a_waiting_task_its_question(dev, move, end):
    task_id, _ = dev.task_validating(titles=("One", "Two"))
    rounds_spent(dev, task_id)
    project_id = dev.task(task_id).project_id
    dev.manage(project_id, "none", "Yours to judge.")
    note = fork_note(dev, task_id, "rounds")
    dev.raise_note("The plan is wrong", project_id=project_id)
    dev.drive()
    dev.manage(project_id, move, "The Project is wrong.")
    assert dev.latest_project_step(project_id).kind == move

    end(dev, project_id)

    assert dev.task(task_id).blocked_reason == "awaiting the Manager"
    assert dev.note(note.id).state == "open"
    assert_goes_on(dev, task_id)


# Going on after a dismissal


@pytest.mark.parametrize(
    ("action", "response"),
    [("dismiss_items", "do_it"), ("none", "dismiss_all")],
)
def test_a_dismissal_after_a_merge_despite_findings_asks_for_the_merge_again(
    dev, action, response
):
    task_id = asked_at_rounds(dev)
    project_id = dev.task(task_id).project_id
    dev.manage(project_id, "none", "Good enough.")
    answer(dev, fork_note(dev, task_id, "rounds"), "go_to_merge")
    number = dev.get(DevTaskRow, task_id).pr_number
    dev.github.add_comment(REPO, number, "stranger", "nit: spacing")
    dev.sweep()
    dev.drive()
    asked_before = len(dev.payloads("PrMergeRequested"))
    items = dev.unhandled_item_ids(task_id)
    fields = {"item_ids": items} if action == "dismiss_items" else {}
    dev.manage(project_id, action, "A nit.", **fields)

    answer(dev, fork_note(dev, task_id, "comments"), response)

    assert len(dev.payloads("PrMergeRequested")) == asked_before + 1
    assert dev.task(task_id).blocked_reason == "awaiting approval: merge_pr"
    review = dev.open_note(kind="review", task_id=task_id)
    assert (review.why or "").startswith("Validate did not pass")


def fail_twice_the_step(dev, task_id):
    for _ in range(2):
        dev.fail_step(dev.latest_step(task_id).id)
        dev.drive()


def validate_stops(dev, t):
    finish(dev, t.id, needs_input("Which?", ValidateOutcome))


def later_execute_stops(dev, t):
    finish(dev, t.id, validate_done("fail", ["F1"]))
    finish(dev, t.id, needs_input("Which?", ExecuteOutcome))


def validate_fails_twice(dev, t):
    fail_twice_the_step(dev, t.id)


def rounds_are_spent(dev, t):
    rounds_spent(dev, t.id)


@pytest.mark.parametrize(
    ("move", "response"),
    [("dismiss_items", "do_it"), ("execute", "dismiss_all")],
)
@pytest.mark.parametrize(
    "ends",
    [validate_stops, later_execute_stops, validate_fails_twice, rounds_are_spent],
)
def test_a_dismissal_leaves_a_task_blocked_on_its_other_question(
    dev, ends, move, response
):
    t, comment = comment_and_check(dev, move)
    fix_the_check(dev, t)
    ends(dev, t)
    blocked = dev.task(t.id).blocked_reason
    merges = len(dev.payloads("PrMergeRequested"))

    answer(dev, fork_note(dev, t.id, "comments"), response)

    assert dev.item(comment).handled
    assert dev.task(t.id).blocked_reason == blocked
    assert len(dev.payloads("PrMergeRequested")) == merges
    assert_goes_on(dev, t.id)
