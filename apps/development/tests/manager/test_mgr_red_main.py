"""While a base branch is red no merge is requested; on green the Tasks go on."""

from manager_support import REPO, validate_done

from core.tools.github import GitHubError, approved_head
from core.work import ProjectPauseRequested
from development.steps import StepInput

BASE_RED = ("blocked", "world", "base branch red")


def main_turns(dev, conclusion):
    """Give the latest commit of `main` one check, and let Development react."""
    dev.github.set_branch_checks(REPO, "main", {"tests": conclusion})
    dev.sweep()
    dev.drive()


def red(dev):
    main_turns(dev, "failure")


def green(dev):
    main_turns(dev, "success")


def notes_titled(dev, title):
    return [note for note in dev.notes(kind="info") if note.title == title]


def green_note(dev):
    (note,) = notes_titled(dev, f"Main is green: {REPO}")
    return note.body_md.split("\n\n")


def held_at_red(dev):
    """A Task whose validate passed while `main` was red."""
    task_id, number = dev.task_validating()
    red(dev)
    validate_passes(dev, task_id)
    assert waiting(dev, task_id) == BASE_RED
    return task_id, number


def waiting(dev, task_id):
    task = dev.task(task_id)
    return (task.state, task.blocked_on, task.blocked_reason)


def pr_check(dev, number, name, conclusion=None):
    """Add a check to the PR, and let Development react to it."""
    run = dev.github.add_check(REPO, number, name, conclusion)
    dev.sweep()
    dev.drive()
    return run


def validate_passes(dev, task_id):
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()


def approve(dev, task_id):
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()


def approved(dev, number):
    with dev.tx() as db:
        return approved_head(db, REPO, number)


def approved_behind_red(dev):
    """A merge the owner approved, its branch rebased onto a red `main`."""
    t = dev.task_at_merge_gate()
    pr_check(dev, t.pr_number, "tests", "success")
    red(dev)
    dev.github.set_behind(REPO, t.pr_number)
    approve(dev, t.id)
    assert waiting(dev, t.id) == ("blocked", "world", "awaiting checks")
    return t


def test_a_passing_validate_while_red_waits_for_main(dev):
    task_id, number = dev.task_validating()
    dev.github.set_behind(REPO, number)
    red(dev)

    validate_passes(dev, task_id)

    assert waiting(dev, task_id) == BASE_RED
    assert dev.facts("PrMergeRequested") == []
    assert dev.github.updated_branches == []


def test_a_failing_check_while_red_waits(dev):
    task_id, number = dev.task_validating()
    red(dev)
    pr_check(dev, number, "ui", "failure")

    validate_passes(dev, task_id)
    pr_check(dev, number, "lint", "failure")

    assert waiting(dev, task_id) == BASE_RED
    assert dev.latest_step(task_id).kind == "validate"
    assert len(dev.unhandled_item_ids(task_id)) == 2
    assert dev.notes(kind="decide", task_id=task_id) == []


def test_a_task_awaiting_checks_moves_to_base_red(dev):
    task_id, number = dev.task_validating()
    run = pr_check(dev, number, "ui")
    validate_passes(dev, task_id)
    assert dev.task(task_id).blocked_reason == "awaiting checks"
    red(dev)

    dev.github.complete_check(REPO, number, run, "failure")
    dev.sweep()
    dev.drive()

    assert waiting(dev, task_id) == BASE_RED
    assert dev.latest_step(task_id).kind == "validate"


def test_an_open_merge_note_stays_and_approving_it_merges(dev):
    t = dev.task_at_merge_gate()
    red(dev)
    pr_check(dev, t.pr_number, "ui", "failure")
    note = dev.open_note(kind="review", task_id=t.id)
    assert dev.request(note.request_id).state == "held"
    assert dev.latest_step(t.id).kind == "validate"

    approve(dev, t.id)

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"
    assert dev.task(t.id).state == "done"


def test_an_approved_merge_that_fails_on_the_red_base_gives_up_the_approval(dev):
    t = approved_behind_red(dev)

    pr_check(dev, t.pr_number, "tests", "failure")

    assert waiting(dev, t.id) == BASE_RED
    assert dev.latest_step(t.id).kind == "validate"
    assert approved(dev, t.pr_number) is None
    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"


def test_an_approved_merge_that_passes_on_the_red_base_merges(dev):
    t = approved_behind_red(dev)

    pr_check(dev, t.pr_number, "tests", "success")

    assert dev.github.pr(REPO, t.pr_number)["state"] == "merged"
    assert dev.task(t.id).state == "done"


def test_a_pending_check_keeps_the_approval(dev):
    t = approved_behind_red(dev)
    pr_check(dev, t.pr_number, "ui")

    pr_check(dev, t.pr_number, "tests", "success")

    assert waiting(dev, t.id) == ("blocked", "world", "awaiting checks")
    assert approved(dev, t.pr_number) == dev.github.pr(REPO, t.pr_number)["head_sha"]


def test_an_approved_commit_with_no_check_yet_keeps_the_approval(dev):
    t = approved_behind_red(dev)

    dev.github.set_mergeable(REPO, t.pr_number, "conflicting")
    dev.sweep()
    dev.drive()

    assert waiting(dev, t.id) == ("blocked", "world", "awaiting checks")
    assert approved(dev, t.pr_number) == dev.github.pr(REPO, t.pr_number)["head_sha"]


def test_a_commit_someone_else_pushed_while_red_waits_for_main(dev):
    t = approved_behind_red(dev)
    dev.github.set_head_sha(REPO, t.pr_number, "foreign")

    pr_check(dev, t.pr_number, "tests", "success")

    assert waiting(dev, t.id) == BASE_RED
    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"


def test_an_execute_move_while_red_carries_no_failing_check(dev):
    task_id, number = dev.task_validating()
    red(dev)
    pr_check(dev, number, "ui", "failure")
    validate_passes(dev, task_id)

    dev.github.add_comment(REPO, number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()
    dev.manage_approved(dev.task(task_id).project_id, "execute", "A change.")

    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    inp = StepInput.from_json(step.input)
    assert [c.body for c in inp.comments] == ["rename foo"]
    assert inp.checks == []
    assert len(dev.unhandled_item_ids(task_id)) == 1


def test_the_next_task_is_designed_beside_a_task_waiting_for_main(dev):
    task_id, _ = dev.task_validating(titles=("One", "Two"))
    two = dev.build_tasks(dev.task(task_id).project_id)[1]
    red(dev)

    validate_passes(dev, task_id)

    assert waiting(dev, task_id) == BASE_RED
    step = dev.latest_step(two.id)
    assert (step.kind, step.state) == ("design", "pending")


def test_red_main_raises_one_high_priority_note(dev):
    project_id = dev.new_project()
    dev.github.set_branch_tip("main", "abc1234def")

    red(dev)
    dev.sweep()
    dev.drive()

    (note,) = notes_titled(dev, f"Main is red: {REPO}")
    assert (note.priority, note.project_id) == ("high", None)
    assert f"`main` at `abc1234` fails: [tests](https://github.com/{REPO}" in (
        note.body_md
    )
    assert dev.project(project_id).title in note.body_md


def test_green_asks_for_the_waiting_merge(dev):
    task_id, _ = held_at_red(dev)

    green(dev)

    assert dev.task(task_id).blocked_reason == "awaiting approval: merge_pr"
    assert green_note(dev) == [f"Merges resumed: One (#{task_id})"]


def test_green_asks_for_the_merge_of_a_project_you_paused(dev):
    task_id, _ = held_at_red(dev)
    project = dev.project(dev.task(task_id).project_id)
    dev.owner(ProjectPauseRequested(project_id=project.id))

    green(dev)

    assert dev.task(task_id).blocked_reason == "awaiting approval: merge_pr"
    assert green_note(dev) == [
        f"Merges resumed: One (#{task_id})",
        f"Still paused by you: {project.title}",
    ]


def test_green_rebases_a_branch_behind_and_drops_the_waiting_failures(dev):
    task_id, number = held_at_red(dev)
    pr_check(dev, number, "ui", "failure")
    dev.github.set_behind(REPO, number)

    green(dev)

    assert waiting(dev, task_id) == ("blocked", "world", "awaiting checks")
    assert dev.github.updated_branches == [(REPO, number)]
    assert dev.unhandled_item_ids(task_id) == []
    assert dev.latest_step(task_id).kind == "validate"


def test_green_sends_a_level_branch_with_failures_to_execute(dev):
    task_id, number = held_at_red(dev)
    pr_check(dev, number, "ui", "failure")

    green(dev)

    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    assert [c.name for c in StepInput.from_json(step.input).checks] == ["ui"]


def test_green_asks_again_for_an_approval_given_up(dev):
    t = approved_behind_red(dev)
    pr_check(dev, t.pr_number, "tests", "failure")
    dev.github.set_behind(REPO, t.pr_number)

    green(dev)
    pr_check(dev, t.pr_number, "tests", "success")

    assert dev.task(t.id).blocked_reason == "awaiting approval: merge_pr"
    assert dev.github.pr(REPO, t.pr_number)["state"] == "open"
    note = dev.open_note(kind="review", task_id=t.id)
    assert dev.request(note.request_id).state == "held"


def test_green_names_resumed_steps_and_projects_you_paused(dev):
    running = dev.task_executing()
    paused = dev.task_executing()
    paused_project = dev.project(dev.task(paused).project_id)
    dev.owner(ProjectPauseRequested(project_id=paused_project.id))
    red(dev)

    green(dev)

    assert green_note(dev) == [
        f"Execute Steps resumed: One (#{running})",
        f"Still paused by you: {paused_project.title}",
    ]


def test_green_with_nothing_waiting_says_so(dev):
    dev.new_project()
    red(dev)

    green(dev)

    assert green_note(dev) == ["Nothing was waiting."]


def green_read_with_a_failed_check(dev, *, behind):
    """One sweep reads `main` green and the failed check of a Task awaiting it."""
    task_id, number = dev.task_validating()
    run = pr_check(dev, number, "ui")
    validate_passes(dev, task_id)
    red(dev)
    dev.github.complete_check(REPO, number, run, "failure")
    if behind:
        dev.github.set_behind(REPO, number)
    green(dev)
    return task_id


def test_a_failure_read_with_green_does_not_strand_a_task_awaiting_checks(dev):
    task_id = green_read_with_a_failed_check(dev, behind=False)

    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    assert [c.name for c in StepInput.from_json(step.input).checks] == ["ui"]


def test_a_failure_dropped_at_green_leaves_the_rebased_task_waiting(dev):
    task_id = green_read_with_a_failed_check(dev, behind=True)

    assert waiting(dev, task_id) == ("blocked", "world", "awaiting checks")
    assert dev.latest_step(task_id).kind == "validate"


def test_a_green_overtaken_by_red_resumes_nothing(dev):
    task_id, _ = held_at_red(dev)

    for conclusion in ("success", "failure"):
        dev.github.set_branch_checks(REPO, "main", {"tests": conclusion})
        dev.sweep()
    dev.drive()

    assert waiting(dev, task_id) == BASE_RED
    assert dev.facts("PrMergeRequested") == []
    assert notes_titled(dev, f"Main is green: {REPO}") == []


def test_an_abandoned_tasks_execute_step_is_not_listed_as_resumed(dev):
    task_id = dev.task_executing()
    red(dev)
    dev.owner_abandons_task(task_id)

    green(dev)

    assert green_note(dev) == ["Nothing was waiting."]


def failed_at_the_gate_while_red(dev):
    """A merge Note opened before `main` turned red, and then its PR failed a check."""
    t = dev.task_at_merge_gate()
    note = dev.open_note(kind="review", task_id=t.id)
    red(dev)
    run = pr_check(dev, t.pr_number, "ui", "failure")
    return t, note, run


def test_green_withdraws_an_open_merge_note_whose_pr_still_fails(dev):
    t, note, _ = failed_at_the_gate_while_red(dev)

    green(dev)

    assert dev.note(note.id).state == "cleared"
    assert dev.request(note.request_id).state == "withdrawn"
    step = dev.latest_step(t.id)
    assert (step.kind, step.state) == ("execute", "pending")
    assert [c.name for c in StepInput.from_json(step.input).checks] == ["ui"]
    assert dev.task(t.id).state == "active"


def test_green_withdraws_an_open_merge_note_whose_pr_conflicts(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(kind="review", task_id=t.id)
    red(dev)
    dev.github.set_mergeable(REPO, t.pr_number, "conflicting")
    dev.sweep()
    dev.drive()

    green(dev)

    assert dev.request(note.request_id).state == "withdrawn"
    step = dev.latest_step(t.id)
    assert (step.kind, step.state) == ("execute", "pending")
    checks = StepInput.from_json(step.input).checks
    assert [c.kind for c in checks] == ["pr_conflict"]


def test_green_keeps_an_open_merge_note_whose_pr_passes_again(dev):
    t, note, run = failed_at_the_gate_while_red(dev)
    dev.github.complete_check(REPO, t.pr_number, run, "success")

    green(dev)

    assert dev.request(note.request_id).state == "held"
    assert dev.latest_step(t.id).kind == "validate"
    assert dev.unhandled_item_ids(t.id) == []


def test_green_starts_no_execute_for_a_failing_pr_merged_on_github(dev):
    t, _, _ = failed_at_the_gate_while_red(dev)
    dev.github.merge_on_github(REPO, t.pr_number, "robbie-sp")

    green(dev)

    assert dev.latest_step(t.id).kind == "validate"
    assert dev.task(t.id).state == "done"


def test_a_merge_note_is_withdrawn_when_github_cannot_say_if_the_pr_passes(
    dev, monkeypatch
):
    t, note, _ = failed_at_the_gate_while_red(dev)
    dev.github.set_branch_checks(REPO, "main", {"tests": "success"})
    dev.sweep()

    def github_down(*_args):
        msg = "gh: HTTP 502"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "commit_checks", github_down)
    dev.drive()

    assert dev.request(note.request_id).state == "withdrawn"
    assert waiting(dev, t.id) == ("blocked", "owner", "GitHub failed")
    retry = dev.open_note(kind="decide", task_id=t.id)
    assert "gh: HTTP 502" in retry.body_md
