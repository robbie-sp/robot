from sqlalchemy import select

from core.history import FactContext, FactRow, append
from core.work import TaskActivated, TaskCreated, TaskRow

ECHO = FactContext(principal="manager:echo", app="echo")


def test_manager_ignores_facts_with_no_project_and_no_app_of_its_own(dev):
    with dev.tx() as db:
        append(
            db,
            TaskCreated(
                project_id=None,
                task_type="chore",
                title="Echo",
                description="Echo.",
                position=None,
                closing=False,
            ),
            ECHO,
        )
        task_id = db.scalars(select(TaskRow.id)).one()
        append(
            db,
            TaskActivated(task_id=task_id),
            ECHO.model_copy(update={"task_id": task_id}),
        )
        before = db.scalars(select(FactRow.id).order_by(FactRow.id.desc())).first()

    dev.drive()

    assert dev.last_fact_id() == before
