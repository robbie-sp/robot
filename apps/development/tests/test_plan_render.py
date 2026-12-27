import pytest

from core.work import PlanChange, TaskRow
from development.manager.plan_render import MARK_ORDER, render_plan_change


def task(task_id, title, position, *, closing=False, state="ready"):
    return TaskRow(
        id=task_id,
        title=title,
        position=position,
        task_type="build",
        closing=closing,
        state=state,
    )


def change(*ops, project=None):
    return PlanChange.model_validate({"project": project, "ops": list(ops)})


def create(title, after=None):
    return {
        "op": "create",
        "task_type": "build",
        "title": title,
        "description": f"{title}.",
        "after": after,
    }


def edit(task_id, title=None):
    return {"op": "edit", "task_id": task_id, "title": title, "description": None}


def move(task_id, after=None):
    return {"op": "move", "task_id": task_id, "after": after}


def abandon(task_id, reason="obsolete"):
    return {"op": "abandon", "task_id": task_id, "reason": reason}


@pytest.fixture
def tasks():
    return [
        task(1, "One", 1),
        task(2, "Two", 2),
        task(3, "Three", 3),
        task(4, "Cleanup", 4, closing=True),
    ]


def lines(text):
    return text.split("\n")


def test_empty_change_is_a_plain_list(tasks):
    assert lines(render_plan_change(tasks, change())) == [
        "- One",
        "- Two",
        "- Three",
        "- Cleanup",
    ]


def test_empty_tasks_and_empty_change_render_nothing():
    assert render_plan_change([], change()) == ""


def test_tasks_are_sorted_by_position(tasks):
    assert lines(render_plan_change(list(reversed(tasks)), change()))[0] == "- One"
    assert lines(render_plan_change(list(reversed(tasks)), change()))[-1] == (
        "- Cleanup"
    )


def test_create_is_marked_and_goes_before_an_old_closing_task(tasks):
    text = render_plan_change(tasks, change(create("New")))
    assert lines(text) == ["- One", "- Two", "- Three", "- + New", "- Cleanup"]


def test_create_after_a_task(tasks):
    text = render_plan_change(tasks, change(create("New", after=1)))
    assert lines(text)[:3] == ["- One", "- + New", "- Two"]


def test_create_after_an_earlier_create(tasks):
    text = render_plan_change(
        tasks, change(create("A", after=1), create("B", after="new:0"))
    )
    assert lines(text)[:4] == ["- One", "- + A", "- + B", "- Two"]


def test_create_after_ref_uses_op_index_not_create_count(tasks):
    text = render_plan_change(
        tasks, change(edit(1), create("A", after=1), create("B", after="new:1"))
    )
    assert lines(text)[:4] == ["- ~ One", "- + A", "- + B", "- Two"]


def test_edit_with_and_without_title(tasks):
    text = render_plan_change(tasks, change(edit(1, "Uno"), edit(2)))
    assert lines(text)[:3] == ["- ~ Uno", "- ~ Two", "- Three"]


def test_move_to_after_a_task_and_to_first(tasks):
    text = render_plan_change(tasks, change(move(1, after=2)))
    assert lines(text)[:3] == ["- Two", "- ↕ One", "- Three"]
    text = render_plan_change(tasks, change(move(3, after=None)))
    assert lines(text)[:3] == ["- ↕ Three", "- One", "- Two"]


def test_abandon_is_struck_through_with_reason(tasks):
    text = render_plan_change(tasks, change(abandon(2, "no longer needed")))
    assert lines(text)[1] == "- ~~Two~~ — no longer needed"


def test_abandon_shows_no_marks_from_other_ops(tasks):
    text = render_plan_change(tasks, change(edit(2, "Deux"), abandon(2)))
    assert lines(text)[1] == "- ~~Deux~~ — obsolete"


def test_marks_follow_mark_order_whatever_the_op_order(tasks):
    assert MARK_ORDER == ("+", "~", "↕")
    edit_then_move = render_plan_change(tasks, change(edit(2, "Deux"), move(2)))
    move_then_edit = render_plan_change(tasks, change(move(2), edit(2, "Deux")))
    assert lines(edit_then_move)[0] == "- ~↕ Deux"
    assert move_then_edit == edit_then_move


def test_create_and_move_marks_are_independent(tasks):
    # Marks belong to the line each op touches.
    text = render_plan_change(tasks, change(create("A"), move(3, after=1)))
    assert "- + A" in lines(text)
    assert "- ↕ Three" in lines(text)


def test_abandoned_tasks_are_hidden(tasks):
    tasks[1].state = "abandoned"
    assert lines(render_plan_change(tasks, change())) == [
        "- One",
        "- Three",
        "- Cleanup",
    ]


def test_abandoned_task_is_still_a_valid_anchor(tasks):
    tasks[1].state = "abandoned"
    text = render_plan_change(tasks, change(create("New", after=2)))
    assert lines(text) == ["- One", "- + New", "- Three", "- Cleanup"]


def test_project_revision_adds_header(tasks):
    revision = {"title": "New title", "goal": "New goal"}
    header = "**Title:** New title\n\n**Goal:** New goal\n\n"
    plain = render_plan_change(tasks, change())
    assert render_plan_change(tasks, change(project=revision)) == header + plain
    with_ops = render_plan_change(tasks, change(edit(1), project=revision))
    assert with_ops == header + render_plan_change(tasks, change(edit(1)))
    assert render_plan_change([], change(project=revision)) == header


@pytest.mark.parametrize(
    "op",
    [
        edit(99),
        move(99),
        move(1, after=99),
        abandon(99),
        create("A", after=99),
        create("A", after="new:5"),
    ],
)
def test_unknown_refs_raise_stop_iteration(tasks, op):
    # `plan_change_errors` rejects these before a change is rendered, so this is
    # unreachable in practice; pin what happens if it is not.
    with pytest.raises(StopIteration):
        render_plan_change(tasks, change(op))


def test_create_with_no_closing_task_goes_last(tasks):
    text = render_plan_change(tasks[:3], change(create("New")))
    assert lines(text) == ["- One", "- Two", "- Three", "- + New"]


def test_create_after_given_works_without_cleanup_task(tasks):
    text = render_plan_change(tasks[:3], change(create("New", after=3)))
    assert lines(text)[-1] == "- + New"
