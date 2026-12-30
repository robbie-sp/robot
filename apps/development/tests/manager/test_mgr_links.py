from core.db import writing_as
from development import documents
from development.manager.links import note_links
from development.models import DevTaskRow


def store(dev, project_id, kind, task_id=None):
    with dev.tx() as db:
        documents.store(
            db,
            principal="manager:development",
            project_id=project_id,
            task_id=task_id,
            kind=kind,
            text="text",
            source="import",
        )


def labels(dev, project_id, task_id):
    with dev.tx() as db:
        return [link.label for link in note_links(db, project_id, task_id)]


def test_a_task_with_no_plan_or_pull_request_links_neither(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    assert not {"Task plan", "Diff"} & {
        x.split(" v")[0] for x in labels(dev, project_id, task.id)
    }


def test_the_accepted_design_plan_and_diff_are_linked(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    store(dev, project_id, documents.PROJECT_DESIGN)
    store(dev, project_id, documents.TASK_PLAN, task.id)
    with dev.tx() as db, writing_as(db, "development"):
        db.get_one(DevTaskRow, task.id).pr_url = "https://github.com/o/r/pull/2"

    with dev.tx() as db:
        links = note_links(db, project_id, task.id)

    assert [(link.label.split(" v")[0], link.url) for link in links] == [
        ("Project design", f"#/projects/{project_id}"),
        ("Task plan", f"#/tasks/{task.id}"),
        ("Diff", "https://github.com/o/r/pull/2/files"),
    ]


def test_a_project_note_links_no_task_parts(dev):
    project_id = dev.project_with_tasks("One")
    store(dev, project_id, documents.PROJECT_DESIGN)
    (label,) = labels(dev, project_id, None)
    assert label.startswith("Project design v")
