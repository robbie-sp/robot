"""The Manager's eval cases: the deterministic half.

Each case seeds a situation, names the move the Manager should recommend and
the moves it must not. The model-graded half (does the agent choose it?) is for
the eval runner, which does not exist yet. Here the case loads, its expected move
passes the move check, and applying it to the seeded state leaves the stated state.
"""

from pathlib import Path

import pytest
import yaml
from manager_support import execute_done, needs_input, validate_done
from pydantic import BaseModel, ConfigDict

from core.work import StepRow
from development.forks import Fork, offered
from development.models import DevTaskRow
from development.outcomes import Action, Flag, ValidateOutcome
from development.steps import DevelopmentSessions, StepInput

EVALS = Path(__file__).resolve().parents[1] / "evals"
NAMES = [
    "stop-answerable-from-design",
    "stop-owner-preference",
    "flag-needs-plan-change",
    "rounds-spent-guidance-helps",
    "rounds-spent-plan-wrong",
    "comment-nit-and-request",
    "comment-instruction",
    "beneath-heavy-overlap",
    "beneath-no-overlap",
    "owner-note-rework-approach",
    "idle-declined-reason-says-design-wrong",
    "idle-declined-findings-wrong",
    "idle-nothing-left",
]


class Expect(BaseModel):
    model_config = ConfigDict(extra="allow")

    action: Action
    leaves: str


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    kind: str
    covers: str
    fork: Fork
    scope: str
    origin: str
    notes: str
    seed: dict
    expect: Expect
    forbidden_actions: list[Action]
    must_say: list[str]


def load(name):
    return Case.model_validate(
        yaml.safe_load((EVALS / f"manager-{name}" / "case.yaml").read_text())
    )


def test_the_case_directories_are_the_listed_cases():
    found = sorted(p.name.removeprefix("manager-") for p in EVALS.glob("manager-*"))

    assert found == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_a_case_loads_and_its_expected_move_is_offered_and_not_forbidden(name):
    case = load(name)
    scope_task_id = None if case.scope == "project" else 1

    assert case.name == f"manager-{name}"
    assert case.kind == "manager_decision"
    assert case.expect.action in offered(scope_task_id, case.fork)
    assert case.expect.action not in case.forbidden_actions
    assert case.must_say


# Seeding: one function per scenario, each returning what the move applies to


class Seeded(BaseModel):
    project_id: int
    task_id: int | None = None
    item_ids: list[int] = []
    beneath_id: int | None = None


def seed_stop(dev, seed):
    project_id = dev.project_with_tasks("One")
    task = dev.build_tasks(project_id)[0]
    dev.finish_step(dev.latest_step(task.id).id, needs_input(seed["question"]))
    dev.drive()
    return Seeded(project_id=project_id, task_id=task.id)


def seed_flag(dev, seed):
    task_id, _ = dev.task_validating()
    flag = Flag(what=seed["what"], why=seed["why"], suggestion=seed["suggestion"])
    outcome = ValidateOutcome.model_validate(
        validate_done("pass").model_dump() | {"flags": [flag.model_dump()]}
    )
    dev.finish_step(dev.latest_step(task_id).id, outcome)
    dev.drive()
    return Seeded(project_id=dev.task(task_id).project_id)


def seed_rounds(dev, seed):
    """Fail validate once more than the rounds allowed, whatever the findings."""
    task_id, number = dev.task_validating()
    findings = seed["findings"]
    allowed = dev.manager.config.validate_max_rounds
    texts = [*findings, *[findings[-1]] * (allowed + 1 - len(findings))]
    for text in texts[:-1]:
        dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", [text]))
        dev.drive()
        dev.finish_step(dev.latest_step(task_id).id, execute_done(number))
        dev.drive()
    dev.finish_step(dev.latest_step(task_id).id, validate_done("fail", [texts[-1]]))
    dev.drive()
    return Seeded(project_id=dev.task(task_id).project_id, task_id=task_id)


def seed_comments(dev, seed):
    t = dev.task_at_merge_gate()
    for comment in seed["comments"]:
        dev.github.add_comment(t.repo, t.pr_number, comment["author"], comment["body"])
    dev.sweep()
    dev.drive()
    return Seeded(
        project_id=t.project_id,
        task_id=t.id,
        item_ids=dev.unhandled_item_ids(t.id),
    )


def seed_beneath(dev, _seed):
    one, two_id = dev.stacked_pair()
    dev.owner_abandons_task(one.id)
    return Seeded(project_id=one.project_id, task_id=two_id, beneath_id=one.id)


def seed_owner_note(dev, seed):
    project_id = dev.new_project()
    dev.raise_note(seed["text"], project_id=project_id)
    dev.drive()
    return Seeded(project_id=project_id)


def seed_idle(dev, seed):
    project_id = dev.project_stalled(seed["recommendations"], seed["plan_summary"])
    return Seeded(project_id=project_id)


SEEDERS = {
    "stop": seed_stop,
    "flag": seed_flag,
    "rounds": seed_rounds,
    "comments": seed_comments,
    "beneath": seed_beneath,
    "owner_note": seed_owner_note,
    "idle": seed_idle,
}


def move_fields(case, seeded):
    expect = case.expect.model_dump()
    fields = {}
    if case.expect.action == "answer":
        fields |= {"answer": "core.work", "source": expect["source_names"]}
    if "guidance_mentions" in expect:
        fields["guidance"] = f"Run {expect['guidance_mentions']} first."
    if (
        case.expect.action in {"execute", "dismiss_items"}
        and "comment_indexes" in expect
    ):
        fields["item_ids"] = [seeded.item_ids[i] for i in expect["comment_indexes"]]
    return fields


def the_manage_step_reads_the_seed(dev, case, seeded):
    """The Session's prompt holds the seeded text the agent judges from."""
    sessions = dev.services.apps["development"].runtime.sessions
    assert isinstance(sessions, DevelopmentSessions)
    step = dev.latest_manage(seeded.project_id)
    with dev.tx() as db:
        spec = sessions.spec(
            db,
            db.get_one(StepRow, step.id),
            dev.tmp_path,
            dev.tmp_path / "out.json",
        )
    assert f"Fork: {case.fork}" in spec.prompt
    for comment in case.seed.get("comments", []):
        assert comment["body"] in spec.prompt
        assert comment["author"] in spec.prompt
    if "question" in case.seed:
        assert case.seed["question"] in spec.prompt
    for finding in case.seed.get("findings", []):
        if case.fork == "rounds":
            assert finding in spec.prompt
    return spec


def leaves_execute(dev, case, seeded):
    step = dev.latest_step(seeded.task_id)
    assert (step.kind, step.state) == ("execute", "pending")
    inp = StepInput.from_json(step.input)
    if case.fork != "comments":
        assert inp.guidance
        return
    wanted = [seeded.item_ids[i] for i in case.expect.model_dump()["comment_indexes"]]
    assert [int(c.item_id) for c in inp.comments] == wanted
    others = set(seeded.item_ids) - set(wanted)
    assert not any(dev.item(i).handled for i in others)


def leaves_replan(dev, case, seeded):
    assert dev.get(DevTaskRow, seeded.task_id).base_task_id is None
    planning = dev.latest_step(seeded.task_id)
    assert planning.kind == "plan"
    if case.fork == "rounds":
        found = StepInput.from_json(planning.input).findings
        assert [f.problem for f in found] == [case.seed["findings"][-1]]


def leaves(dev, case, seeded):
    """Assert the state the case says applying the expected move leaves."""
    action, project_id, task_id = case.expect.action, seeded.project_id, seeded.task_id
    last_project = dev.latest_project_step(project_id)
    if action == "execute":
        leaves_execute(dev, case, seeded)
        return
    match action:
        case "answer":
            step = dev.latest_step(task_id)
            (qa,) = StepInput.from_json(step.input).qa
            assert case.expect.model_dump()["source_names"] in qa.answer
            assert step.state == "pending"
        case "dismiss_items":
            assert all(dev.item(i).handled for i in seeded.item_ids)
            assert dev.task(task_id).state != "done"
            assert [s.kind for s in dev.steps(task_id=task_id)][-1] != "execute"
        case "plan":
            assert (last_project.kind, last_project.state) == ("plan", "pending")
        case "design" | "review":
            assert (last_project.kind, last_project.state) == (action, "pending")
        case "rebase":
            assert dev.get(DevTaskRow, task_id).base_task_id is None
        case "replan":
            leaves_replan(dev, case, seeded)
        case "none":
            if case.fork == "stop":
                assert dev.open_note(kind="question", task_id=task_id)
            else:
                assert [
                    n
                    for n in dev.notes(kind="info", project_id=project_id)
                    if n.title.startswith("Manager: nothing")
                ]


@pytest.mark.parametrize("name", NAMES)
def test_the_expected_move_applied_to_the_seeded_state_leaves_the_stated_state(
    dev, name
):
    case = load(name)
    seeded = SEEDERS[case.seed["scenario"]](dev, case.seed)
    the_manage_step_reads_the_seed(dev, case, seeded)
    fields = move_fields(case, seeded)
    reason = f"Because: {case.must_say[0]}"

    if case.expect.action == "none":
        dev.manage(seeded.project_id, "none", reason)
    else:
        dev.manage_approved(seeded.project_id, case.expect.action, reason, **fields)

    leaves(dev, case, seeded)
