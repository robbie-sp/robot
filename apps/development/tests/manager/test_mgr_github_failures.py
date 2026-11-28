"""The Manager never raises out of a reaction when GitHub fails or state moved on."""

from manager_support import REPO, create_ops, plan_done, validate_done

from core.tools.github import GitHubError
from core.work import ProjectAbandonRequested, TaskAbandonRequested


def github_down(*_args):
    msg = "gh: HTTP 502 Bad Gateway"
    raise GitHubError(msg)


def test_merge_request_when_github_fails_asks_the_owner(dev, monkeypatch):
    task_id, _ = dev.task_validating()
    validate = dev.latest_step(task_id)
    monkeypatch.setattr(dev.services.github, "pr_files", github_down)

    dev.finish_step(validate.id, validate_done("pass"))
    dev.drive()

    assert dev.runner.stopped == {}
    assert dev.payloads("PrMergeRequested") == []
    assert dev.task(task_id).state == "blocked"
    note = dev.open_note(kind="decide", task_id=task_id)
    assert "HTTP 502" in note.body_md
    assert [r["id"] for r in note.responses] == ["retry", "abandon_task"]

    monkeypatch.undo()
    dev.answer(note.id, "retry")
    dev.drive()

    assert dev.task(task_id).state == "active"
    step = dev.latest_step(task_id)
    assert (step.kind, step.state) == ("validate", "pending")


def test_merged_on_github_when_files_fail_still_completes(dev, monkeypatch):
    t = dev.task_at_merge_gate()
    dev.github.merge_on_github(t.repo, t.pr_number, "robbie-sp")
    dev.sweep()
    monkeypatch.setattr(dev.services.github, "pr_files", github_down)

    dev.drive()

    assert dev.task(t.id).state == "done"
    (request,) = dev.payloads("TaskCompleteRequested")
    assert request.touched_core  # unknown files in Core's repo: offer a restart


def test_abandon_when_github_fails_tells_the_owner(dev, monkeypatch):
    t = dev.task_at_merge_gate()
    review = dev.open_note(kind="review", task_id=t.id)
    monkeypatch.setattr(dev.services.github, "pr_close", github_down)

    dev.answer(review.id, "abandon_task")
    dev.drive()

    assert dev.runner.stopped == {}
    assert dev.task(t.id).state != "abandoned"
    assert dev.payloads("TaskAbandonRequested") == []
    info = dev.open_note(kind="info", task_id=t.id)
    assert info.title == "Abandoning failed: One"
    assert "HTTP 502" in info.body_md


def test_abandon_answer_after_owner_abandoned_the_task(dev):
    """Abandoning from the Task screen, then from its Review Note, is no error."""
    t = dev.task_at_merge_gate()
    review = dev.open_note(kind="review", task_id=t.id)
    dev.owner(TaskAbandonRequested(task_id=t.id, reason="from the Task screen"))
    dev.answer(review.id, "abandon_task")

    dev.drive()

    assert dev.runner.stopped == {}
    assert dev.task(t.id).state == "abandoned"
    assert len(dev.payloads("TaskAbandonRequested")) == 1


def test_abandon_answer_after_owner_abandoned_the_project(dev):
    project_id = dev.new_project()
    dev.finish_step(
        dev.latest_project_step(project_id).id, plan_done(create_ops("One"))
    )
    dev.drive()
    review = dev.open_note(kind="review", project_id=project_id)
    dev.owner(ProjectAbandonRequested(project_id=project_id, reason="from Projects"))
    dev.answer(review.id, "abandon_project")

    dev.drive()

    assert dev.runner.stopped == {}
    assert dev.project(project_id).state == "abandoned"
    assert len(dev.payloads("ProjectAbandoned")) == 1
    assert dev.project(project_id).repo == REPO
