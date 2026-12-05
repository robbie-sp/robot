import re
from pathlib import Path
from typing import get_args

import pytest
from manager_support import REPO, finding, report, validate_done
from sqlalchemy import select
from work_support import add_tasks, closing_id, create_project, start_step

from core.db import transaction
from core.history import FactContext
from core.work import (
    PlanChange,
    ProjectPlanChangeRequested,
    ProjectReviseRequested,
    ProjectRow,
    StepRow,
    TaskRow,
)
from development.context import LEDGER_KINDS, render_context
from development.manager import notes
from development.models import DevProjectRow, DevTaskRow
from development.outcomes import (
    Answer,
    Dropped,
    ExecuteOutcome,
    Lens,
    ValidateOutcome,
)
from development.steps import CommentRef, DevelopmentSessions, StepInput

OUTCOME_PATH = Path("/tmp/outcome.json")  # noqa: S108
WORKDIR = Path("/tmp/worktree")  # noqa: S108


def section(text, heading):
    """The text under `## <heading>`, up to the next context heading."""
    return re.split(r"\n## (?!Task )", text.split(f"## {heading}\n", 1)[1])[0]


def setup(db, router, step_kind="execute", **step_input):
    project_id = create_project(db, router, slug="attended")
    _, second = add_tasks(db, router, project_id, "Intake", "Session console")
    step_id = start_step(db, router, project_id, second, kind=step_kind, **step_input)
    return project_id, second, step_id


def render(db, step_id, inp, design_doc=""):
    step = db.get_one(StepRow, step_id)
    project = db.get_one(ProjectRow, step.project_id)
    tasks = list(
        db.scalars(
            select(TaskRow)
            .where(TaskRow.project_id == project.id)
            .order_by(TaskRow.position)
        )
    )
    this_task = (
        None
        if step.task_id is None
        else (db.get_one(TaskRow, step.task_id), db.get_one(DevTaskRow, step.task_id))
    )
    return render_context(
        project,
        db.get_one(DevProjectRow, project.id),
        tasks,
        this_task,
        step,
        inp,
        design_doc,
    )


def test_context_sections_in_order(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(feedback="x"))
    headings = [line for line in text.splitlines() if line.startswith("## ")]
    assert [h.split(":")[0] for h in headings if not h.startswith("## Task ")] == [
        "## Project goal",
        "## Tasks",
        "## This Task",
        "## Step",
        "## Design doc",
        "## Input",
        "## Outcome contract",
    ]


def test_context_includes_only_nonempty_input(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(feedback="Please add tests"))
    inp = section(text, "Input")
    assert "Please add tests" in inp
    assert "merge_error" not in text
    assert "findings" not in inp


def test_context_renders_every_input_field(engine, router):
    inp = StepInput(
        feedback="fb",
        comments=[
            CommentRef(
                item_id="c1",
                author="robbie-sp",
                body="rename this",
                url="https://example/c1",
                path="a.py",
                line=3,
            )
        ],
        findings=[finding("missing test")],
        owner_text="steer me",
        qa=[{"question": "which db?", "answer": "sqlite"}],
        merge_error="conflict",
        guidance="try again",
        owner_asked=True,
        breakdown=True,
    )
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, inp)
    rendered = section(text, "Input")
    for expected in (
        "fb",
        "rename this",
        "a.py:3",
        "missing test",
        "steer me",
        "which db?",
        "sqlite",
        "merge_error",
        "conflict",
        "try again",
        "owner_asked",
        "breakdown",
    ):
        assert expected in rendered


def test_context_names_design_section(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput())
    design = section(text, "Design doc")
    assert "## Task 2: Session console" in design
    assert "docs/projects/attended/design.md" in design


def test_context_quotes_current_design_section(engine, router):
    doc = (
        "# D\n\n## Task 1: Intake\nold\n\n"
        "## Task 2: Session console\n### Plan\nbuild it\n\n"
        "## Task 3: Other\nx\n"
    )
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        text = render(db, step_id, StepInput(), doc)
    design = section(text, "Design doc")
    assert "build it" in design
    assert "old" not in design
    assert "## Task 3" not in design


def test_context_task_list_marks_this_task_and_base_branch(engine, router):
    with transaction(engine) as db:
        project_id, second, step_id = setup(db, router)
        first = db.scalars(
            select(TaskRow.id).where(
                TaskRow.project_id == project_id, TaskRow.position == 1
            )
        ).one()
        text = render(db, step_id, StepInput())
    tasks = section(text, "Tasks")
    assert f"1. Intake (ready, id {first})" in tasks
    assert f"2. Session console (active, id {second}) ← this Task" in tasks
    assert "Project review: refactor and pitfalls" in tasks
    this_task = section(text, "This Task")
    assert "base branch: main" in this_task
    assert "Session console" in this_task


def test_context_project_step_has_no_task(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        step_id = start_step(db, router, project_id, breakdown=True)
        text = render(db, step_id, StepInput(breakdown=True))
    assert "Attend plan Steps" in section(text, "Project goal")
    assert "this Task" not in text.replace("## This Task", "")
    assert "$ROBOT_OUTCOME_PATH" in section(text, "Outcome contract")
    assert "plan_change" in section(text, "Outcome contract")


def test_outcome_contract_edit_op_carries_both_fields(engine, router):
    with transaction(engine) as db:
        project_id, *_ = setup(db, router)
        step_id = start_step(db, router, project_id)
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert '"op": "edit", "task_id": 12, "title": "..." | null' in contract
    assert '"description": "..." | null' in contract


def test_outcome_contract_depends_on_kind(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "validate")
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert "verdict" in contract
    assert "plan_change" not in contract


def test_validate_contract_renders_every_review_shape(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "validate")
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    for shape in ("findings", "deferred", "dropped", "flags", "report"):
        assert shape in contract, shape
    # The Finding shape is named once and explained under the outcome.
    assert contract.count("FINDING is:") == 1
    for field in ("evidence", "fix", "problem", '"line": 12'):
        assert field in contract, field
    assert '"steer": false' in contract
    assert "not_checked" in contract


@pytest.mark.parametrize("kind", ["validate", "review"])
def test_a_review_contract_asks_for_bare_lens_names(engine, router, kind):
    """A note after a lens's name fails the outcome, so the contract forbids it."""
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        task_id = second if kind == "validate" else closing_id(db, project_id)
        step_id = start_step(db, router, project_id, task_id, kind=kind)
        text = render(db, step_id, StepInput())
    contract = section(text, "Outcome contract")
    assert '"lenses": [LENS]' in contract
    legend = contract[contract.index("LENS is") :]
    for lens in get_args(Lens.__value__):
        assert f'"{lens}"' in legend, lens
    assert "bare name" in legend


def test_an_execute_contract_names_no_finding_shape(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "execute")
        text = render(db, step_id, StepInput())
    assert "FINDING is:" not in section(text, "Outcome contract")


def test_an_input_finding_renders_with_its_evidence_and_fix(engine, router):
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "execute")
        text = render(db, step_id, StepInput(findings=[finding("No test")]))
    rendered = section(text, "Input")
    assert "[t:r1:1] tests · a.py:3 — No test" in rendered
    assert "evidence: a.py:3 asserts nothing" in rendered
    assert "fix: Assert the behaviour" in rendered


def prompt_names(db, step_id):
    step = db.get_one(StepRow, step_id)
    spec = DevelopmentSessions().spec(db, step, WORKDIR, OUTCOME_PATH)
    return [path.name for path in spec.system_prompt_files], spec


def test_prompt_file_choice(engine, router):
    with transaction(engine) as db:
        project_id, second, _ = setup(db, router)
        closing = closing_id(db, project_id)
        project_plan = start_step(db, router, project_id)
        task_plan = start_step(db, router, project_id, second, kind="plan")
        execute = start_step(db, router, project_id, second, kind="execute")
        validate = start_step(db, router, project_id, second, kind="validate")
        refactor = start_step(db, router, project_id, closing, kind="execute")
        names = {
            label: prompt_names(db, step_id)[0]
            for label, step_id in {
                "project_plan": project_plan,
                "task_plan": task_plan,
                "execute": execute,
                "validate": validate,
                "refactor": refactor,
            }.items()
        }
    assert names == {
        "project_plan": ["common.md", "project-plan.md"],
        "task_plan": ["common.md", "plan.md"],
        "execute": ["common.md", "execute.md"],
        "validate": ["common.md", "validate.md"],
        "refactor": ["common.md", "refactor.md"],
    }


def test_spec_name_cwd_and_prompt_files_exist(engine, router):
    with transaction(engine) as db:
        project_id, _, step_id = setup(db, router)
        project_step = start_step(db, router, project_id)
        _, spec = prompt_names(db, step_id)
        _, project_spec = prompt_names(db, project_step)
    assert spec.name == f"attended/2/execute-{step_id}"
    assert project_spec.name == f"attended/project/plan-{project_step}"
    assert spec.cwd == WORKDIR
    assert spec.env == {}
    assert "$ROBOT_OUTCOME_PATH" in spec.prompt
    assert all(path.is_file() for path in spec.system_prompt_files)


def test_spec_reads_design_doc_from_workdir(engine, router, tmp_path):
    doc_dir = tmp_path / "docs" / "projects" / "attended"
    doc_dir.mkdir(parents=True)
    (doc_dir / "design.md").write_text("## Task 2: Session console\nfrom disk\n")
    with transaction(engine) as db:
        _, _, step_id = setup(db, router)
        step = db.get_one(StepRow, step_id)
        spec = DevelopmentSessions().spec(db, step, tmp_path, OUTCOME_PATH)
    assert "from disk" in spec.prompt


PROMPTS = Path(__file__).resolve().parents[1] / "development" / "prompts"


def test_common_prompt_has_the_rules():
    text = (PROMPTS / "common.md").read_text()
    for expected in (
        "$ROBOT_OUTCOME_PATH",
        "last act",
        "<!-- robot-agent -->",
        "unattended",
        "needs_input",
        "never merge",
        "worktree",
    ):
        assert expected.lower() in text.lower()


def test_kind_prompts_carry_their_rules():
    expected = {
        "project-plan.md": [
            "closing Task",
            "one PR",
            "Ready",
            "breakdown",
            "owner_text",
            "empty",
            '"plan_change": {"ops": []}',
            "never omit",
            "null if unchanged",
            "do not commit",
            "push",
        ],
        "plan.md": [
            "## Task <position>: <title>",
            "### Plan",
            "### Design",
            "docs/projects/<slug>/design.md",
            "commit_sha",
            "section_md",
            "No code",
        ],
        # The review prompts carry the Step's frame, this app's own facts, and
        # the Skills that hold the procedure. The rules are in the Skills.
        "execute.md": [
            "platform/check",
            "gh pr create --draft --base",
            "docs/projects/<slug>/design.md",
            "as built",
            "every one of them",
            "`receiving-review`",
            "`test-first`",
            "`pull-request`",
            "`giving-review`",
        ],
        "validate.md": [
            "platform/check",
            "gh pr diff",
            "docs/projects/<slug>/design.md",
            "type: project_review",
            "owner's own words",
            "merge gate",
            "`giving-review`",
        ],
        "refactor.md": [
            "docs/projects/<slug>/",
            "delete",
            "PR",
            "every item",
            "merge_error",
        ],
    }
    for name, phrases in expected.items():
        text = (PROMPTS / name).read_text().lower()
        for phrase in phrases:
            assert phrase.lower() in text, (name, phrase)


SKILLS = Path(__file__).resolve().parents[1] / "skills"


def test_the_review_prompts_hold_no_procedure():
    """Whatever a Skill says belongs to it, the prompt does not repeat."""
    for name in ("execute.md", "validate.md"):
        text = (PROMPTS / name).read_text().lower()
        for procedure in (
            "part of the spec",
            "never report it as unplanned",
            "run the check until it passes",
            "small commits",
            "one item at a time",
            "failing test",
        ):
            assert procedure not in text, (name, procedure)


def test_every_rule_moved_out_of_a_prompt_lives_in_a_skill():
    """Each phrase a prompt no longer carries, in the Skill that now holds it."""
    moved = {
        "giving-review": [
            "part of the spec",
            "never report it as unplanned or unrelated",
            "removed, reverted or weakened",
            "the owner wins",
            "a failing check is a failing verdict",
            "has no design section",
        ],
        "receiving-review": [
            "never outranks the owner",
            "keep the owner's change",
            "collect every item",
            "answer every item",
        ],
        "verification": ["platform/check"],
        "pull-request": ["gh pr create --draft --base"],
        "test-first": ["write one failing test"],
    }
    for skill, phrases in moved.items():
        text = (SKILLS / skill / "SKILL.md").read_text().lower()
        for phrase in phrases:
            assert phrase.lower() in text, (skill, phrase)


def test_revised_title_and_goal_reach_context_and_plan_note(engine, router):
    with transaction(engine) as db:
        project_id, _, step_id = setup(db, router)
        router.submit(
            db,
            ProjectReviseRequested(
                project_id=project_id, title="Renamed", goal="A fresh goal"
            ),
            FactContext(principal="owner"),
        )
        text = render(db, step_id, StepInput(feedback="x"))
        project = db.get_one(ProjectRow, project_id)
        change = ProjectPlanChangeRequested(
            project_id=project_id,
            step_id=step_id,
            change=PlanChange(),
            summary="s",
            breakdown=False,
        )
        note = notes.project_plan_note(project, [], 1, change)
    assert section(text, "Project goal").strip() == "A fresh goal"
    assert note.title == "Plan for Renamed"


def ledger_of(dev, task_id):
    """The context the Task's latest Step carries, ledger and all."""
    sessions = dev.services.apps["development"].runtime.sessions
    with dev.tx() as db:
        step = db.get_one(StepRow, dev.latest_step(task_id).id)
        return sessions.spec(db, step, WORKDIR, OUTCOME_PATH).prompt


def test_a_task_with_no_earlier_round_renders_no_ledger(dev):
    task_id, _number = dev.task_validating()

    assert "## Review ledger" not in ledger_of(dev, task_id)


def test_two_rounds_render_in_order_joined_by_finding_id(dev):
    task_id, number = dev.task_validating()
    first = finding("No test", finding_id="t:r1:1")
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", [first]))
    dev.drive()
    execute_step = dev.latest_step(task_id)
    dev.finish_step(
        execute_step.id,
        ExecuteOutcome(
            status="done",
            summary="Fixed it",
            pr_number=number,
            pr_url=f"https://github.com/{REPO}/pull/{number}",
            answers=[
                Answer(to="t:r1:1", disposition="fixed", evidence="4e1c2a0"),
            ],
        ),
    )
    dev.drive()
    second = finding("Still thin", finding_id="t:r2:1")
    dev.finish_step(
        dev.latest_step(task_id).id,
        ValidateOutcome(
            status="done",
            summary="Round 2",
            verdict="fail",
            findings=[second],
            deferred=[finding("A near-duplicate helper", finding_id="t:r2:2")],
            dropped=[
                Dropped(
                    lens="correctness",
                    path="a.py",
                    claim="off by one",
                    reason="the loop is exclusive",
                )
            ],
            report=report(),
        ),
    )
    dev.drive()

    ledger = section(ledger_of(dev, task_id), "Review ledger")
    assert ledger.index("[t:r1:1]") < ledger.index("[t:r2:1]")
    # Round 1's finding carries the answer execute gave it.
    assert "answered fixed: 4e1c2a0" in ledger
    assert "evidence: a.py:3 asserts nothing" in ledger
    assert "- deferred: [t:r2:2] tests · a.py:3 — A near-duplicate helper" in ledger
    assert (
        "- dropped: correctness · a.py claimed 'off by one' — "
        "refuted: the loop is exclusive"
    ) in ledger


def test_only_a_reviewing_step_carries_the_ledger(engine, router):
    assert set(LEDGER_KINDS) == {"validate", "execute", "review"}
    with transaction(engine) as db:
        _, _, step_id = setup(db, router, "plan")
        text = render(db, step_id, StepInput())
    assert "## Review ledger" not in text
