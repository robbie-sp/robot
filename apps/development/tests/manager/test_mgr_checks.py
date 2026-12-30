"""The merge is requested only once every check on the PR has passed."""

from manager_support import REPO, execute_done, validate_done

from development.models import DevTaskRow
from development.steps import StepInput


def _validate_passes(dev, task_id):
    dev.finish_step(dev.latest_step(task_id).id, validate_done("pass"))
    dev.drive()


def test_green_checks_raise_the_merge_note(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "tests", "success")

    _validate_passes(dev, task_id)

    assert (
        f"PR #{number} is ready to merge"
        in dev.open_note(kind="review", task_id=task_id).title
    )
    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"


def test_a_pending_check_waits_with_the_pr_still_a_draft(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "tests", "success")
    dev.github.add_check(REPO, number, "ui")

    _validate_passes(dev, task_id)

    task = dev.task(task_id)
    assert (task.state, task.blocked_on, task.blocked_reason) == (
        "blocked",
        "world",
        "awaiting checks",
    )
    assert dev.facts("PrMergeRequested") == []
    assert dev.notes(state="open", kind="review", task_id=task_id) == []
    assert dev.github.pr(REPO, number)["draft"] is True


def test_the_merge_note_follows_the_last_check_passing(dev):
    task_id, number = dev.task_validating()
    ui = dev.github.add_check(REPO, number, "ui")
    tests = dev.github.add_check(REPO, number, "tests")
    _validate_passes(dev, task_id)

    dev.github.complete_check(REPO, number, ui, "success")
    dev.sweep()
    dev.drive()
    assert dev.facts("PrMergeRequested") == []
    assert dev.task(task_id).blocked_reason == "awaiting checks"

    dev.github.complete_check(REPO, number, tests, "success")
    dev.sweep()
    dev.drive()

    assert dev.github.pr(REPO, number)["draft"] is False
    assert (
        f"PR #{number} is ready to merge"
        in dev.open_note(kind="review", task_id=task_id).title
    )
    row, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"
    validate = [s for s in dev.steps(task_id=task_id) if s.kind == "validate"][-1]
    assert row.step_id == validate.id
    assert dev.task(task_id).blocked_reason == "awaiting approval: merge_pr"


def test_a_pending_check_that_fails_reruns_execute(dev):
    task_id, number = dev.task_validating()
    run = dev.github.add_check(REPO, number, "ui")
    _validate_passes(dev, task_id)

    dev.github.complete_check(REPO, number, run, "failure")
    dev.sweep()
    dev.drive()

    assert dev.task(task_id).state == "active"
    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    (check,) = StepInput.from_json(step.input).checks
    assert check.name == "ui"
    assert dev.facts("PrMergeRequested") == []


def test_a_failing_check_the_poll_has_not_read_reruns_execute(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "ui", "failure", title="api.ts is stale")

    _validate_passes(dev, task_id)

    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    (check,) = StepInput.from_json(step.input).checks
    assert (check.name, check.output) == ("ui", "api.ts is stale")
    assert dev.facts("PrMergeRequested") == []


def test_a_check_still_failing_after_execute_goes_to_the_owner(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "ui", "failure")
    _validate_passes(dev, task_id)
    execute = dev.latest_step(task_id)
    dev.finish_step(execute.id, execute_done(number))
    dev.drive()

    _validate_passes(dev, task_id)

    task = dev.task(task_id)
    assert (task.state, task.blocked_on, task.blocked_reason) == (
        "blocked",
        "owner",
        "checks failing",
    )
    note = dev.open_note(kind="decide", task_id=task_id)
    assert note.title == "Checks on the PR are failing"
    assert f"https://github.com/{REPO}/actions/runs/" in note.body_md
    assert "ui" in note.body_md
    assert [r["id"] for r in note.responses] == ["guidance", "abandon_task"]
    assert note.provenance["step_id"] == str(execute.id)
    assert dev.facts("PrMergeRequested") == []


def test_guidance_on_failing_checks_reruns_execute(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "ui", "failure")
    _validate_passes(dev, task_id)
    dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
    dev.drive()
    _validate_passes(dev, task_id)

    dev.answer(
        dev.open_note(kind="decide", task_id=task_id).id, "guidance", "Run gen-api"
    )
    dev.drive()

    assert dev.task(task_id).state == "active"
    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    assert StepInput.from_json(step.input).guidance == "Run gen-api"


def test_a_comment_while_awaiting_checks_reruns_execute(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "ui")
    _validate_passes(dev, task_id)

    dev.github.add_comment(REPO, number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()

    project_id = dev.task(task_id).project_id
    assert dev.task(task_id).state == "blocked"
    dev.manage_approved(
        project_id, "execute", "A change.", item_ids=dev.unhandled_item_ids(task_id)
    )

    assert dev.task(task_id).state == "active"
    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    assert [c.body for c in StepInput.from_json(step.input).comments] == ["rename foo"]


def test_a_branch_behind_its_base_is_updated_and_waits_for_new_checks(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "tests", "success")
    dev.github.set_behind(REPO, number)

    _validate_passes(dev, task_id)

    assert dev.github.updated_branches == [(REPO, number)]
    task = dev.task(task_id)
    assert (task.state, task.blocked_on, task.blocked_reason) == (
        "blocked",
        "world",
        "awaiting checks",
    )
    assert dev.facts("PrMergeRequested") == []
    assert dev.github.pr(REPO, number)["draft"] is True

    dev.github.add_check(REPO, number, "tests", "success")
    dev.sweep()
    dev.drive()

    assert dev.github.updated_branches == [(REPO, number)]
    assert (
        f"PR #{number} is ready to merge"
        in dev.open_note(kind="review", task_id=task_id).title
    )
    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"


def test_a_branch_level_with_its_base_is_not_updated(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "tests", "success")

    _validate_passes(dev, task_id)

    assert dev.github.updated_branches == []


def test_a_branch_conflicting_with_its_base_goes_back_to_execute(dev):
    task_id, number = dev.task_validating()
    dev.github.add_check(REPO, number, "tests", "success")
    dev.github.set_behind(REPO, number)
    dev.github.set_rebase_conflicts(dev.get(DevTaskRow, task_id).branch, ["a.py"])

    _validate_passes(dev, task_id)

    step = dev.latest_step(task_id)
    assert (step.kind, dev.task(task_id).state) == ("execute", "active")
    conflict = StepInput.from_json(step.input).rebase_conflict
    assert conflict is not None
    assert (conflict.onto, conflict.files) == ("main", ["a.py"])
    assert dev.facts("PrMergeRequested") == []
    assert dev.github.updated_branches == []
