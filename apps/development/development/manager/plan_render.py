from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

from core.work import AbandonOp, CreateOp, EditOp, MoveOp

if TYPE_CHECKING:
    from core.work import PlanChange, TaskRow

MARK_ORDER = ("+", "~", "↕")


@dataclass
class _Line:
    """One Task in the resulting order; `ref` is its id, or `new:<i>` if created."""

    ref: int | str
    title: str
    closing: bool = False  # an old Project's closing Task: it stays last
    hidden: bool = False
    marks: set[str] = field(default_factory=set)
    abandoned_reason: str | None = None


def _index(lines: list[_Line], ref: int | str) -> int:
    return next(i for i, line in enumerate(lines) if line.ref == ref)


def _apply(lines: list[_Line], change: PlanChange) -> None:
    """Apply `change`'s ops to `lines` in order, as work's handler applies them."""
    for index, op in enumerate(change.ops):
        match op:
            case CreateOp():
                at = (
                    next(
                        (i for i, line in enumerate(lines) if line.closing), len(lines)
                    )
                    if op.after is None
                    else _index(lines, op.after) + 1
                )
                lines.insert(at, _Line(ref=f"new:{index}", title=op.title, marks={"+"}))
            case EditOp():
                line = lines[_index(lines, op.task_id)]
                if op.title is not None:
                    line.title = op.title
                line.marks.add("~")
            case MoveOp():
                line = lines.pop(_index(lines, op.task_id))
                at = 0 if op.after is None else _index(lines, op.after) + 1
                lines.insert(at, line)
                line.marks.add("↕")
            case AbandonOp():
                lines[_index(lines, op.task_id)].abandoned_reason = op.reason


def _render_line(line: _Line) -> str:
    if line.abandoned_reason is not None:
        return f"- ~~{line.title}~~ — {line.abandoned_reason}"
    marks = "".join(mark for mark in MARK_ORDER if mark in line.marks)
    return f"- {marks} {line.title}" if marks else f"- {line.title}"


def render_plan_change(tasks: list[TaskRow], change: PlanChange) -> str:
    """Render the Task order `change` results in, as a markdown list.

    New Tasks are marked `+`, edited `~` and moved `↕`; an abandoned Task is
    struck through with its reason. Tasks abandoned earlier are left out. A
    title and goal revision is shown first.
    """
    # Tasks of a Project have positions.
    lines = [
        _Line(
            ref=task.id,
            title=task.title,
            closing=task.closing,
            hidden=task.state == "abandoned",
        )
        for task in sorted(tasks, key=lambda task: cast("int", task.position))
    ]
    _apply(lines, change)
    rendered = "\n".join(_render_line(line) for line in lines if not line.hidden)
    if change.project is None:
        return rendered
    return (
        f"**Title:** {change.project.title}\n\n"
        f"**Goal:** {change.project.goal}\n\n{rendered}"
    )
