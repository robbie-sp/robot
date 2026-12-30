import pytest
from github_support import FailingPrTool
from manager_support import REPO, plan_done, task_plan_done, validate_done

from core.history import FactContext, append
from core.sources import ItemArrived
from core.tools.github import GitHubError, PrCloseFailed, PrCloseRequested
from core.work import (
    ProjectAbandonRequested,
    TaskAbandonRequested,
    TaskCompleteRequested,
)
from development.models import DevTaskRow
from development.steps import StepInput


def test_comment_clears_review_and_reruns_execute(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(task_id=t.id, kind="review")

    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()

    assert dev.note(note.id).state == "cleared"
    assert dev.note(note.id).body_md == note.body_md
    assert dev.request(note.request_id).state == "withdrawn"
    assert dev.task(t.id).state == "blocked"
    assert dev.latest_manage(t.project_id).state == "pending"
    assert [s.kind for s in dev.steps(task_id=t.id)][-1] == "validate"
    dev.manage_approved(
        t.project_id, "execute", "A change.", item_ids=dev.unhandled_item_ids(t.id)
    )
    assert dev.task(t.id).state == "active"
    step = dev.latest_step(t.id)
    assert step.kind == "execute"
    assert step.state == "pending"
    (comment,) = StepInput.from_json(step.input).comments
    assert comment.body == "rename foo"
    assert dev.item(int(comment.item_id)).handled
    (cleared,) = [p for p in dev.payloads("NoteCleared") if p.note_id == note.id]
    assert cleared.reason == "PR comments arrived"


def test_comment_during_session_waits(dev):
    task_id, number = dev.task_validating()
    step = dev.latest_step(task_id)
    dev.activate_step(step.id)

    dev.github.add_comment(REPO, number, "stranger", "nit")
    dev.sweep()
    dev.drive()

    assert dev.latest_step(task_id).id == step.id
    ((item_row, _),) = dev.facts("ItemArrived")
    assert not dev.item(item_row.id).handled


def test_self_echo_comment_causes_no_work(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(task_id=t.id, kind="review")

    dev.github.add_comment(
        t.repo, t.pr_number, "robbie-sp", "done <!-- robot-agent -->"
    )
    dev.sweep()
    dev.drive()

    assert dev.note(note.id).state == "open"
    assert dev.latest_step(t.id).kind == "validate"


@pytest.mark.real_git
def test_merged_on_github_completes_task(dev):
    t = dev.task_at_merge_gate({"apps/development/x.py": "x = 1\n"})
    note = dev.open_note(task_id=t.id, kind="review")

    dev.github.merge_on_github(t.repo, t.pr_number, "robbie-sp")
    dev.sweep()
    dev.drive()

    assert dev.request(note.request_id).state == "withdrawn"
    assert dev.note(note.id).state == "cleared"
    assert dev.task(t.id).state == "done"
    (request,) = dev.payloads("TaskCompleteRequested")
    assert request == TaskCompleteRequested(task_id=t.id)
    (merged,) = [n for n in dev.notes(kind="info") if n.title == "Merged: One"]
    assert f"PR #{t.pr_number} was merged." in merged.body_md
    restart = dev.open_note(kind="decide")
    assert restart.title.startswith("Core changed")


def test_merged_item_after_core_merge_ignored(dev):
    t = dev.task_at_merge_gate()
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()
    assert dev.task(t.id).state == "done"
    completions = len(dev.payloads("TaskCompleteRequested"))
    before = dev.last_fact_id()

    with dev.tx() as db:
        append(
            db,
            ItemArrived(
                channel="github",
                kind="pr_merged",
                external_id=f"{REPO}#{t.pr_number}:merged",
                project_id=t.project_id,
                task_id=t.id,
                originator="robbie-sp",
                verified=True,
                trust_level="internal",
                body="Merged by robbie-sp.",
                url="u",
                path=None,
                line=None,
                handled=False,
            ),
            FactContext(
                principal="core:sources",
                app="development",
                project_id=t.project_id,
                task_id=t.id,
            ),
        )
    dev.drive()

    assert len(dev.payloads("TaskCompleteRequested")) == completions
    assert dev.last_fact_id() == before + 1


def test_closed_on_github_abandons(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(task_id=t.id, kind="review")

    dev.github.close_on_github(t.repo, t.pr_number)
    dev.sweep()
    dev.drive()

    assert dev.task(t.id).state == "abandoned"
    (request,) = dev.payloads("TaskAbandonRequested")
    assert request == TaskAbandonRequested(task_id=t.id, reason="PR closed on GitHub")
    assert dev.note(note.id).state == "cleared"
    assert dev.request(note.request_id).state == "withdrawn"
    (info,) = dev.notes(kind="info")
    assert (info.title, info.state) == ("Task abandoned: One", "open")
    assert "PR closed on GitHub" in info.body_md
    # The only Task is gone and none is done, so there is nothing to review:
    # the Manager is asked what follows.
    step = dev.latest_project_step(t.project_id)
    assert (step.kind, step.state) == ("manage", "pending")


def test_comment_during_project_plan_step_reruns_execute(dev):
    t = dev.task_at_merge_gate()
    dev.raise_note("What next?", project_id=t.project_id)
    dev.drive()
    dev.manage_approved(t.project_id, "plan", "A plan check.")
    plan = dev.latest_project_step(t.project_id)
    dev.activate_step(plan.id)

    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()
    dev.finish_step(plan.id, plan_done())
    dev.drive()
    dev.manage_approved(
        t.project_id,
        "execute",
        "A change.",
        item_ids=dev.unhandled_item_ids(t.id),
    )

    assert dev.task(t.id).state == "active"
    step = dev.latest_step(t.id)
    assert (step.kind, step.state) == ("execute", "pending")
    (comment,) = StepInput.from_json(step.input).comments
    assert comment.body == "rename foo"


@pytest.mark.real_git
def test_abandoning_a_task_with_open_pr_closes_it(dev):
    t = dev.task_at_merge_gate()

    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "abandon_task")
    dev.drive()

    assert dev.task(t.id).state == "abandoned"
    ((row, request),) = dev.facts("PrCloseRequested")
    assert request == PrCloseRequested(repo=REPO, pr_number=t.pr_number)
    assert (row.project_id, row.task_id) == (t.project_id, t.id)
    assert dev.github.pr(REPO, t.pr_number)["state"] == "closed"
    assert dev.get(DevTaskRow, t.id).pr_state == "closed"


def test_abandoning_by_plan_change_or_project_closes_prs(dev):
    t = dev.task_at_merge_gate()

    dev.owner(ProjectAbandonRequested(project_id=t.project_id, reason="stop"))
    dev.drive()

    (request,) = dev.payloads("PrCloseRequested")
    assert request == PrCloseRequested(repo=REPO, pr_number=t.pr_number)
    assert dev.github.pr(REPO, t.pr_number)["state"] == "closed"


def test_abandoning_a_task_without_pr_closes_nothing(dev):
    project_id = dev.project_with_tasks("One")
    (one,) = dev.build_tasks(project_id)

    dev.owner(TaskAbandonRequested(task_id=one.id, reason="Not needed"))
    dev.drive()

    assert dev.payloads("PrCloseRequested") == []


def test_close_failure_raises_info_note(dev, monkeypatch):
    t = dev.task_at_merge_gate()

    def github_down(*_args):
        msg = "gh: HTTP 502 Bad Gateway"
        raise GitHubError(msg)

    monkeypatch.setattr(dev.services.github, "pr_close", github_down)
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "abandon_task")
    dev.drive()

    assert dev.runner.stopped == {}
    assert dev.task(t.id).state == "abandoned"
    (failed,) = dev.payloads("PrCloseFailed")
    assert isinstance(failed, PrCloseFailed)
    info = dev.open_note(kind="info", task_id=t.id)
    assert info.title == f"Closing PR #{t.pr_number} failed"
    assert "HTTP 502" in info.body_md


def test_the_pr_is_marked_ready_before_the_merge_note(dev):
    """The owner never reads a merge Note about a draft."""
    t = dev.task_validating()[0]
    number = dev.get(DevTaskRow, t).pr_number
    assert dev.github.pr(REPO, number)["draft"] is True

    dev.finish_step(dev.latest_step(t).id, validate_done("pass"))
    dev.drive()

    assert dev.github.pr(REPO, number)["draft"] is False
    note = dev.open_note(kind="review", task_id=t)
    assert f"PR #{number} is ready to merge" in note.title
    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "held"


def test_a_github_failure_requesting_the_merge_blocks_on_the_github_note(dev):
    """The GitHub failure Note, whose Retry reruns the validate Step.

    Reading the checks is the first read, so it is the one that fails here.
    """
    t = dev.task_validating()[0]
    number = dev.get(DevTaskRow, t).pr_number
    step_id = dev.latest_step(t).id
    dev.services.github = FailingPrTool(dev.services.github, {number})

    dev.finish_step(step_id, validate_done("pass"))
    dev.drive()

    assert dev.task(t).state == "blocked"
    note = dev.open_note(kind="decide", task_id=t)
    assert note.title == "Could not ask for the merge"
    assert "check-runs" in note.body_md
    assert note.provenance["step_id"] == str(step_id)
    assert dev.facts("PrMergeRequested") == []


def _failing_check(dev, t, name="lint", **fields):
    return dev.github.add_check(
        t.repo, t.pr_number, name, "failure", title="2 errors", **fields
    )


def test_failing_check_clears_review_and_reruns_execute(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(task_id=t.id, kind="review")
    run = _failing_check(dev, t)

    dev.sweep()
    dev.drive()

    assert dev.note(note.id).state == "cleared"
    assert dev.request(note.request_id).state == "withdrawn"
    step = dev.latest_step(t.id)
    assert (step.kind, step.state) == ("execute", "pending")
    inp = StepInput.from_json(step.input)
    (check,) = inp.checks
    assert inp.comments == []
    assert (check.kind, check.name) == ("check_failed", "lint")
    assert check.output == "2 errors"
    assert check.url == f"https://github.com/{t.repo}/actions/runs/{run}"
    assert dev.item(int(check.item_id)).handled


def test_conflict_reruns_execute_with_it(dev):
    t = dev.task_at_merge_gate()
    dev.github.set_mergeable(t.repo, t.pr_number, "conflicting")

    dev.sweep()
    dev.drive()

    (check,) = StepInput.from_json(dev.latest_step(t.id).input).checks
    assert (check.kind, check.name) == ("pr_conflict", "merge conflict")
    assert check.output == "Conflicts with main."


def test_passing_check_starts_nothing_and_is_recorded(dev):
    t = dev.task_at_merge_gate()
    note = dev.open_note(task_id=t.id, kind="review")
    dev.github.add_check(t.repo, t.pr_number, "tests", "success")

    dev.sweep()
    dev.drive()

    assert dev.note(note.id).state == "open"
    assert dev.latest_step(t.id).kind == "validate"
    ((_, fact),) = dev.facts("ItemArrived")
    assert fact.kind == "check_passed"


def test_failing_check_during_session_waits_for_the_next_execute(dev):
    task_id, number = dev.task_validating()
    step = dev.latest_step(task_id)
    dev.activate_step(step.id)
    dev.github.add_check(REPO, number, "lint", "failure")

    dev.sweep()
    dev.drive()

    assert dev.latest_step(task_id).id == step.id
    ((item_row, _),) = dev.facts("ItemArrived")
    assert not dev.item(item_row.id).handled


def test_a_comment_and_a_failing_check_start_execute_for_the_check_only(dev):
    t = dev.task_at_merge_gate()
    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    _failing_check(dev, t)

    dev.sweep()
    dev.drive()

    inp = StepInput.from_json(dev.latest_step(t.id).input)
    assert inp.comments == []
    assert [c.name for c in inp.checks] == ["lint"]
    assert len([s for s in dev.steps(task_id=t.id) if s.kind == "execute"]) == 2
    # The comment waits for the Manager, whose Step queues behind that execute.
    assert [s.state for s in dev.manage_steps(t.project_id)] == ["pending"]


def test_the_same_failing_run_read_twice_starts_one_execute(dev):
    t = dev.task_at_merge_gate()
    _failing_check(dev, t)

    dev.sweep()
    dev.drive()
    dev.sweep()
    dev.drive()

    assert len(dev.payloads("ItemArrived")) == 1
    assert len([s for s in dev.steps(task_id=t.id) if s.kind == "execute"]) == 2


class _DescriptionFails:
    """A GitHub Tool whose `pr_view` raises after its first read.

    The first read is the merge request's check of the PR's base; the later one is
    the Review Note's description.
    """

    def __init__(self, tool):
        self._tool = tool
        self._reads = 0

    def __getattr__(self, name):
        return getattr(self._tool, name)

    def pr_view(self, repo, number):
        self._reads += 1
        if self._reads == 1:
            return self._tool.pr_view(repo, number)
        msg = f"gh pr view {number} -R {repo}: HTTP 502"
        raise GitHubError(msg)


GOOD_IMAGE = f"https://github.com/{REPO}/blob/abc123/slug/after/home.png?raw=true"


def test_the_merge_note_carries_the_description_and_the_design_version(dev):
    t, number = dev.task_validating()
    dev.github.pr(REPO, number)["body"] = (
        f"Did it.\n\n![ok]({GOOD_IMAGE})\n\n![bad](https://evil.example/x.png)"
    )

    dev.finish_step(dev.latest_step(t).id, validate_done("pass"))
    dev.drive()

    body = dev.open_note(kind="review", task_id=t).body_md
    assert f"**Description**\n\nDid it.\n\n![ok]({GOOD_IMAGE})" in body
    assert "bad (https://evil.example/x.png)" in body
    assert "![bad]" not in body
    assert f"- Design: accepted Task design v2 · #/tasks/{t}" in body


def test_an_unreadable_description_is_said_logged_and_does_not_hold_the_merge(
    dev, caplog
):
    t, _ = dev.task_validating()
    dev.services.github = _DescriptionFails(dev.services.github)

    dev.finish_step(dev.latest_step(t).id, validate_done("pass"))
    dev.drive()

    body = dev.open_note(kind="review", task_id=t).body_md
    assert "**Description**\n\nUnknown: GitHub would not say." in body
    assert "reading the description" in caplog.text
    assert dev.task(t).blocked_reason == "awaiting approval: merge_pr"


def test_a_staged_task_design_keeps_its_blocks_and_refuses_foreign_images(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    document = (
        "## Design\n\n```mermaid\nflowchart LR\n  A --> B\n```\n\n"
        '```html mockup\n<div style="x"><img src="https://e.x/m.png"></div>\n```\n\n'
        f"![ok]({GOOD_IMAGE})\n\n![bad](https://evil.example/x.png)\n"
    )

    dev.finish_step(dev.latest_step(task.id).id, task_plan_done(), document)
    dev.drive()

    body = dev.open_note(kind="review", task_id=task.id).body_md
    assert "```mermaid\nflowchart LR\n  A --> B\n```" in body
    assert (
        '```html mockup\n<div style="x"><img src="https://e.x/m.png"></div>\n```'
        in body
    )
    assert f"![ok]({GOOD_IMAGE})" in body
    assert "bad (https://evil.example/x.png)" in body
    assert "![bad]" not in body


def test_a_staged_project_design_refuses_foreign_images(dev):
    project_id = dev.project_designing()
    document = f"## D\n\n![ok]({GOOD_IMAGE})\n\n![bad](https://evil.example/x.png)"

    dev.finish_step(dev.latest_project_step(project_id).id, task_plan_done(), document)
    dev.drive()

    body = dev.open_note(kind="review", project_id=project_id).body_md
    assert f"![ok]({GOOD_IMAGE})" in body
    assert "bad (https://evil.example/x.png)" in body
    assert "![bad]" not in body


def test_comment_read_before_the_held_merge_is_withdrawn_without_a_note(dev):
    """The last check passes and a comment arrives before the Manager reads either.

    The merge is requested on the check's Fact, so its held Fact comes after
    the comment's. No Note holds the Request when the comment is read; the
    comment withdraws it, and the late held Fact raises nothing.
    """
    t = dev.task_validating()[0]
    number = dev.get(DevTaskRow, t).pr_number
    ui = dev.github.add_check(REPO, number, "ui")
    dev.finish_step(dev.latest_step(t).id, validate_done("pass"))
    dev.drive()
    assert dev.task(t).blocked_reason == "awaiting checks"

    dev.github.complete_check(REPO, number, ui, "success")
    dev.sweep()
    dev.github.add_comment(REPO, number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()

    _, _, request = dev.last_request("PrMergeRequested")
    assert request.state == "withdrawn"
    assert dev.notes(state="open", kind="review", task_id=t) == []
    assert dev.runner.stopped == {}
