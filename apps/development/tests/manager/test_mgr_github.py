from manager_support import REPO, plan_done

from core.history import FactContext, append
from core.sources import ItemArrived
from core.work import TaskAbandonRequested, TaskCompleteRequested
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
    assert request == TaskCompleteRequested(
        task_id=t.id, pr_number=t.pr_number, touched_core=True
    )


def test_merged_item_after_core_merge_ignored(dev):
    t = dev.task_at_merge_gate()
    dev.answer(dev.open_note(task_id=t.id, kind="review").id, "approve")
    dev.drive()
    assert dev.task(t.id).state == "done"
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

    assert dev.payloads("TaskCompleteRequested") == []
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
    step = dev.latest_project_step(t.project_id)
    assert (step.kind, step.state) == ("plan", "pending")


def test_comment_during_project_plan_step_reruns_execute(dev):
    t = dev.task_at_merge_gate()
    dev.raise_note("What next?", project_id=t.project_id)
    dev.drive()
    plan = dev.latest_project_step(t.project_id)
    dev.activate_step(plan.id)

    dev.github.add_comment(t.repo, t.pr_number, "robbie-sp", "rename foo")
    dev.sweep()
    dev.drive()
    dev.finish_step(plan.id, plan_done())
    dev.drive()

    assert dev.task(t.id).state == "active"
    step = dev.latest_step(t.id)
    assert (step.kind, step.state) == ("execute", "pending")
    (comment,) = StepInput.from_json(step.input).comments
    assert comment.body == "rename foo"
