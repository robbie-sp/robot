"""Working documents: the index, what a Step is handed, the owner's design, import."""

import stat
import subprocess
from pathlib import Path

import pytest
import yaml
from manager_support import PLAN_TEXT, REPO, needs_input, plan_done, task_plan_done
from sqlalchemy import select

from core.db import writing_as
from core.history import FactContext, append
from core.inbox import InvalidOwnerNote
from core.work import StepAccepted, StepRow, TaskRow
from development import documents
from development.documents import DocumentStored
from development.imports import IMPORTS_DIR, import_designs
from development.manager import projects
from development.models import DevDocumentRow
from development.steps import DevelopmentSessions, StepInput


def rows(dev, project_id):
    with dev.tx() as db:
        return [
            (r.task_id, r.kind, r.version, r.state, r.step_id)
            for r in documents.versions(db, project_id)
        ]


def task_rows(dev, project_id):
    """The versions of Task documents, apart from the Project design's."""
    return [row for row in rows(dev, project_id) if row[0] is not None]


def design_rows(dev, project_id):
    return [row for row in rows(dev, project_id) if row[0] is None]


def accept(dev, step_id):
    with dev.tx() as db:
        step = dev.step(step_id)
        append(
            db,
            StepAccepted(step_id=step_id),
            FactContext(
                principal="core:work",
                app="development",
                project_id=step.project_id,
                task_id=step.task_id,
                step_id=step_id,
            ),
        )


def test_a_done_plan_step_stages_version_one_and_a_second_supersedes_it(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    first = dev.latest_step(task.id)

    dev.finish_step(first.id, task_plan_done())
    assert task_rows(dev, project_id) == [
        (task.id, "task_plan", 1, "staged", first.id),
    ]

    dev.drive()
    dev.answer(
        dev.open_note(kind="review", task_id=task.id).id, "request_changes", "More"
    )
    dev.drive()
    second = dev.latest_step(task.id)
    assert second.id != first.id
    dev.finish_step(second.id, task_plan_done())

    assert task_rows(dev, project_id) == [
        (task.id, "task_plan", 1, "superseded", first.id),
        (task.id, "task_plan", 2, "staged", second.id),
    ]


def test_the_version_holds_the_document_text_in_the_database(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    step = dev.latest_step(task.id)
    dev.finish_step(step.id, task_plan_done())
    with dev.tx() as db:
        (row,) = [
            r for r in documents.versions(db, project_id) if r.task_id is not None
        ]
    assert row.body == PLAN_TEXT


def test_accepting_the_design_accepts_its_version(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    assert [row[3] for row in task_rows(dev, project_id)] == ["staged"]
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    assert [row[3] for row in task_rows(dev, project_id)] == ["accepted"]


def test_accepting_the_plan_supersedes_the_accepted_design(dev):
    task_id = dev.task_at_task_plan_gate()
    project_id = dev.task(task_id).project_id
    assert [row[2:4] for row in task_rows(dev, project_id)] == [
        (1, "accepted"),
        (2, "staged"),
    ]
    dev.answer(dev.open_note(kind="review", task_id=task_id).id, "approve")
    dev.drive()
    assert [row[2:4] for row in task_rows(dev, project_id)] == [
        (1, "superseded"),
        (2, "accepted"),
    ]


def test_a_needs_input_or_project_plan_step_stages_nothing(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, needs_input("Which?"))
    dev.finish_step(dev.latest_project_step(project_id).id, plan_done())
    assert task_rows(dev, project_id) == []
    assert [row[1:4] for row in design_rows(dev, project_id)] == [
        ("project_design", 1, "accepted")
    ]


def test_a_stored_document_is_accepted_and_numbers_within_its_key(dev):
    project_id = dev.project_designing()
    for text in ("one", "two"):
        with dev.tx() as db:
            documents.store(
                db,
                principal="manager:development",
                project_id=project_id,
                kind="project_design",
                text=text,
                source="import",
            )
    assert rows(dev, project_id) == [
        (None, "project_design", 1, "superseded", None),
        (None, "project_design", 2, "accepted", None),
    ]
    with dev.tx() as db:
        latest = documents.latest(db, project_id, None, "project_design", "accepted")
        assert latest is not None
        assert latest.body == "two"


# The owner's design


def test_an_owner_note_with_a_design_creates_the_project_with_it_staged(dev):
    text = "Add widgets\n\n## Design\nWidgets everywhere."
    project_id = dev.project_designing(text, document="project_design")
    assert rows(dev, project_id) == [(None, "project_design", 1, "staged", None)]
    with dev.tx() as db:
        (row,) = documents.versions(db, project_id)
        assert row.body == text
    # Only the design Step is waiting: the captured design starts it, and no
    # plan Step runs before the owner accepts what it stages.
    assert [s.kind for s in dev.project_steps(project_id)] == ["design"]


def test_the_design_step_supersedes_a_captured_design_and_approval_accepts_it(dev):
    text = "Add widgets\n\n## Design\nWidgets everywhere."
    project_id = dev.project_designing(text, document="project_design")
    step = dev.latest_project_step(project_id)
    dev.finish_step(step.id, task_plan_done())
    dev.drive()
    assert rows(dev, project_id) == [
        (None, "project_design", 1, "superseded", None),
        (None, "project_design", 2, "staged", step.id),
    ]
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert rows(dev, project_id) == [
        (None, "project_design", 1, "superseded", None),
        (None, "project_design", 2, "accepted", step.id),
    ]


def test_a_done_project_design_step_stages_the_next_version(dev):
    project_id = dev.project_designing()
    first = dev.latest_project_step(project_id)
    dev.finish_step(first.id, task_plan_done())
    dev.drive()
    assert rows(dev, project_id) == [(None, "project_design", 1, "staged", first.id)]
    dev.answer(
        dev.open_note(kind="review", project_id=project_id).id,
        "request_changes",
        "More",
    )
    dev.drive()
    second = dev.latest_project_step(project_id)
    dev.finish_step(second.id, task_plan_done())
    assert rows(dev, project_id) == [
        (None, "project_design", 1, "superseded", first.id),
        (None, "project_design", 2, "staged", second.id),
    ]


def test_an_owner_note_without_a_design_creates_none(dev):
    project_id = dev.project_designing()
    assert rows(dev, project_id) == []


def test_an_old_stored_fact_replays_as_accepted():
    old = {"kind": "project_design", "task_id": None, "text": "t", "source": "import"}
    assert DocumentStored.model_validate(old).state == "accepted"


def test_check_owner_note_rejects_an_unknown_document(dev):
    runtime = dev.services.apps["development"].runtime
    with dev.tx() as db, pytest.raises(InvalidOwnerNote):
        runtime.check_owner_note(
            db, {"repo": REPO, "document": "task_plan"}, dev.services.apps
        )
    with dev.tx() as db:
        runtime.check_owner_note(
            db, {"repo": REPO, "document": "project_design"}, dev.services.apps
        )


# What a Step is handed


def selection(dev, step):
    sessions = dev.services.apps["development"].runtime.sessions
    assert isinstance(sessions, DevelopmentSessions)
    with dev.tx() as db:
        tasks = list(
            db.scalars(
                select(TaskRow)
                .where(TaskRow.project_id == step.project_id)
                .order_by(TaskRow.position)
            )
        )
        task = None if step.task_id is None else db.get_one(TaskRow, step.task_id)
        chosen = documents.select_for_step(db, step, tasks, task)
        return [d.relative for d in chosen.documents], chosen.unwritten


def store_design(dev, project_id, text="DESIGN"):
    with dev.tx() as db:
        documents.store(
            db,
            principal="manager:development",
            project_id=project_id,
            kind="project_design",
            text=text,
            source="import",
        )


def test_a_step_gets_the_design_and_earlier_accepted_plans(dev):
    project_id = dev.project_with_tasks("One", "Two")
    store_design(dev, project_id)
    one, two = dev.build_tasks(project_id)
    dev.finish_step(dev.latest_step(one.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=one.id).id, "approve")
    dev.drive()

    # Task 1's execute Step: the design and its own accepted plan.
    paths, unwritten = selection(dev, dev.latest_step(one.id))
    assert paths == [
        ".working-documents/project_design/document.md",
        ".working-documents/task-1-plan/document.md",
    ]
    assert unwritten == []

    # A Project Step sees every accepted plan, too.
    paths, _ = selection(dev, dev.latest_project_step(project_id))
    assert ".working-documents/task-1-plan/document.md" in paths
    assert two.position == 2


def labels(dev, step):
    with dev.tx() as db:
        tasks = list(db.scalars(select(TaskRow).order_by(TaskRow.position)))
        task = None if step.task_id is None else db.get_one(TaskRow, step.task_id)
        return [
            d.label for d in documents.select_for_step(db, step, tasks, task).documents
        ]


def test_a_design_step_gets_nothing_of_its_own_at_first(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    step = dev.latest_step(task.id)
    assert step.kind == "design"
    assert selection(dev, step) == (
        [".working-documents/project_design/document.md"],
        [],
    )


def test_a_design_step_gets_its_staged_design_to_revise(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    dev.answer(
        dev.open_note(kind="review", task_id=task.id).id, "request_changes", "More"
    )
    dev.drive()
    step = dev.latest_step(task.id)
    assert step.kind == "design"
    assert labels(dev, step) == [
        "Project design (accepted, v1)",
        "This Task's design under review (staged, v1)",
    ]


def project_design_step(dev, project_id):
    """Start a design Step of the Project, as the Agent Manager would."""
    with dev.tx() as db:
        projects.start_project_design(dev.manager, db, project_id, StepInput())
    dev.drive()
    return dev.latest_project_step(project_id)


def test_a_project_design_step_gets_its_staged_design_to_revise(dev):
    project_id = dev.project_designing("Add widgets\nBody", document="project_design")
    step = dev.latest_project_step(project_id)
    assert labels(dev, step) == ["Project design under review (staged, v1)"]
    dev.finish_step(step.id, task_plan_done())
    dev.drive()
    dev.answer(
        dev.open_note(kind="review", project_id=project_id).id,
        "request_changes",
        "More",
    )
    dev.drive()
    again = dev.latest_project_step(project_id)
    assert again.id != step.id
    assert labels(dev, again) == ["Project design under review (staged, v2)"]


def test_a_project_design_step_with_nothing_staged_gets_the_accepted_design(dev):
    project_id = dev.new_project()
    step = project_design_step(dev, project_id)
    assert labels(dev, step) == ["Project design (accepted, v1)"]


def test_a_project_design_step_with_nothing_gets_nothing(dev):
    step = dev.latest_project_step(dev.project_designing())
    assert selection(dev, step) == ([], [])


def test_a_project_plan_step_gets_the_accepted_design_only(dev):
    project_id = dev.project_at_design_gate("Add widgets\nBody", "project_design")
    # Staged, not yet accepted: a Project plan Step would see only the accepted one.
    with dev.tx() as db:
        plan = StepRow(
            id=10_000,
            app="development",
            project_id=project_id,
            task_id=None,
            kind="plan",
            state="pending",
            input={},
            result=None,
        )
        assert documents.select_for_step(db, plan, [], None).documents == []
    dev.answer(dev.open_note(kind="review", project_id=project_id).id, "approve")
    dev.drive()
    assert labels(dev, dev.latest_project_step(project_id)) == [
        "Project design (accepted, v2)"
    ]


def test_a_plan_step_gets_the_accepted_design(dev):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, task_plan_done())
    dev.drive()
    dev.answer(dev.open_note(kind="review", task_id=task.id).id, "approve")
    dev.drive()
    step = dev.latest_step(task.id)
    assert step.kind == "plan"
    assert labels(dev, step) == [
        "Project design (accepted, v1)",
        "This Task's design (accepted, v1)",
    ]


def test_a_plan_step_gets_its_staged_plan_to_revise(dev):
    task_id = dev.task_at_task_plan_gate()
    dev.answer(
        dev.open_note(kind="review", task_id=task_id).id, "request_changes", "More"
    )
    dev.drive()
    step = dev.latest_step(task_id)
    assert step.kind == "plan"
    assert labels(dev, step) == [
        "Project design (accepted, v1)",
        "This Task's plan under review (staged, v2)",
    ]


def test_later_steps_get_the_accepted_plan(dev):
    task_id = dev.task_executing()
    assert labels(dev, dev.latest_step(task_id)) == [
        "Project design (accepted, v1)",
        "This Task's plan (accepted, v2)",
    ]


def test_a_task_planned_before_documents_points_at_its_section(dev):
    task_id = dev.task_executing()
    project_id = dev.task(task_id).project_id
    # Its plan was accepted before documents existed.
    with dev.tx() as db, writing_as(db, "development"):
        for row in documents.versions(db, project_id):
            db.delete(row)
    store_design(dev, project_id)
    paths, unwritten = selection(dev, dev.latest_step(task_id))
    assert paths == [".working-documents/project_design/document.md"]
    assert unwritten == [
        (
            "- Task 1 (One) has no plan document: read its section, headed "
            "`## Task 1: One`, in the Project design"
        )
    ]


# Placing the copies


def test_place_copies_read_only_and_replaces_what_was_there(dev, tmp_path):
    project_id = dev.project_designing()
    store_design(dev, project_id, "FIRST")
    with dev.tx() as db:
        (row,) = documents.versions(db, project_id)
        doc = documents.WorkingDocument("d", row, "project_design")
    work = tmp_path / "work"
    work.mkdir()
    documents.place(work, [doc])
    copy = work / doc.relative
    assert copy.read_text() == "FIRST"
    assert not copy.stat().st_mode & stat.S_IWUSR
    documents.place(work, [doc])
    documents.place(work, [])
    assert not (work / ".working-documents").exists()


def test_a_plan_step_gets_a_document_dir_beside_its_outcome(dev, tmp_path):
    project_id = dev.project_with_tasks("One")
    step = dev.latest_step(dev.build_tasks(project_id)[0].id)
    outcome = tmp_path / "run" / "outcome.json"
    outcome.parent.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    runtime = dev.services.apps["development"].runtime
    with dev.tx() as db:
        spec = runtime.sessions.spec(db, step, work, outcome)
        other = runtime.sessions.spec(
            db, dev.latest_project_step(project_id), work, outcome
        )
    directory = Path(spec.env["ROBOT_DOCUMENT_DIR"])
    assert directory == outcome.parent / "document"
    assert directory.is_dir()
    assert "ROBOT_DOCUMENT_DIR" in spec.prompt
    assert "ROBOT_DOCUMENT_DIR" not in other.env


@pytest.mark.real_git
def test_the_copies_never_show_in_git_status(dev):
    project_id = dev.project_with_tasks("One")
    store_design(dev, project_id)
    step = dev.latest_step(dev.build_tasks(project_id)[0].id)
    runtime = dev.services.apps["development"].runtime
    path = runtime.sessions.prepare_workdir(dev.services, step.id)
    with dev.tx() as db:
        runtime.sessions.spec(db, dev.step(step.id), path, path / "outcome.json")
    assert (path / ".working-documents/project_design/document.md").is_file()
    status = subprocess.run(
        ["git", "-C", str(path), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert ".working-documents" not in status
    # A second preparation must not duplicate the exclude line.
    runtime.sessions.prepare_workdir(dev.services, step.id)
    exclude = subprocess.run(
        [
            "git",
            "-C",
            str(path),
            "rev-parse",
            "--path-format=absolute",
            "--git-path",
            "info/exclude",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert Path(exclude).read_text().count("/.working-documents/") == 1


# Import


def test_import_stores_each_bundle_once_and_skips_unknown_slugs(dev, tmp_path):
    project_id = dev.project_designing()
    slug = dev.dev_project(project_id).slug
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / f"{slug}.md").write_text("# Imported design\n")
    (bundle / "no-such-project.md").write_text("ignored")
    for _ in range(2):
        import_designs(dev.services, dev.manager, bundle)
    assert rows(dev, project_id) == [(None, "project_design", 1, "accepted", None)]
    with dev.tx() as db:
        (row,) = documents.versions(db, project_id)
        assert row.body == "# Imported design\n"
        assert len(db.query(DevDocumentRow).all()) == 1


def test_import_leaves_a_project_that_has_a_design(dev, tmp_path):
    project_id = dev.project_designing()
    store_design(dev, project_id, "OWN")
    slug = dev.dev_project(project_id).slug
    (tmp_path / f"{slug}.md").write_text("bundled")
    import_designs(dev.services, dev.manager, tmp_path)
    with dev.tx() as db:
        (row,) = documents.versions(db, project_id)
        assert row.body == "OWN"


def test_the_bundled_designs_are_the_three_projects_with_a_development_design():
    names = sorted(p.stem for p in IMPORTS_DIR.glob("*.md"))
    assert names == [
        "core-completion-sessions-sources-and-sta",
        "implementation-of-roadmap-item-https-git",
        "new-project-robot-small-fixes-dec",
    ]


def test_the_manifest_orders_design_before_plan_with_its_own_gate():
    manifest = yaml.safe_load((Path(__file__).parents[1] / "manifest.yaml").read_text())
    build = manifest["task_types"]["build"]
    assert build["steps"][:2] == ["design", "plan"]
    assert build["gates"] == {
        "design": "accept_task_design",
        "plan": "accept_task_plan",
    }
    assert manifest["policy_defaults"]["accept_task_design"] == "always_ask"
