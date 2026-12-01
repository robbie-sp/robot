import re
from typing import TYPE_CHECKING

from development.outcomes import ExecuteOutcome, ValidateOutcome

if TYPE_CHECKING:
    from core.work import ProjectRow, StepRow, TaskRow
    from development.models import DevProjectRow, DevTaskRow
    from development.outcomes import Answer, Finding
    from development.steps import StepInput

# The Steps whose context carries the ledger: every Step that reviews or
# answers a review.
LEDGER_KINDS = ("validate", "execute", "review")
# The Steps that review, and so choose lenses and name a model per lens.
REVIEW_KINDS = ("validate", "review")
# The light review's lenses, as design §8 recommends. Security joins them when
# the change touches where outside input enters; `giving-review` says so.
LIGHT_LENSES = ("intent", "correctness", "tests")

# Named once and explained under the shape, so a kind's own lines stay readable.
FINDING_SHAPE = """\
FINDING is:

{"id": "<task>:<round>:<n>",   // yours to choose; a later round can cite it
 "lens": "intent" | "correctness" | "tests" | "security" | "architecture"
       | "quality" | "documents",
 "path": "...", "line": 12,    // line null only for a whole or missing file
 "problem": "what is wrong, in one sentence",
 "evidence": "what in the code shows it",
 "fix": "what would make it right"}"""

BASE_SHAPE = """\
{"status": "done" | "needs_input" | "failed",
 "summary": "one paragraph for the owner",
 "question": "...",   // needs_input only
 "error": "..."       // failed only
"""

KIND_SHAPES = {
    "project-plan": """\
 "plan_change": {                          // required when done
   "project": {"title": "...", "goal": "..."},   // optional
   "ops": [
     {"op": "create", "title": "...", "description": "...", "after": null},
     {"op": "edit", "task_id": 12, "title": "..." | null, "description": "..." | null},
     {"op": "move", "task_id": 14, "after": 11},
     {"op": "abandon", "task_id": 13, "reason": "..."}]}
""",
    "plan": """\
 "commit_sha": "...", "section_md": "..."   // both required when done
""",
    "execute": """\
 "pr_number": 123,  // required when done
 "answers": [{"to": "<a finding id>" | "comment:<an item id>",
              "disposition": "fixed" | "already_true" | "rejected" | "flagged",
              "evidence": "the commit or line, and the check's result"}],
                    // one per finding and comment in the input, and no others
 "flags": [{"what": "...", "why": "...", "suggestion": "...",
            "steer": false}]   // steer true asks the owner now, in a Note
""",
    "validate": """\
 "verdict": "pass" | "fail",   // required when done
 "findings": [FINDING],        // must be fixed before merge
 "deferred": [FINDING],        // observations for the Project review
 "dropped": [{"lens": "...", "path": "...", "claim": "...",
              "reason": "why you refuted it"}],
 "flags": [{"what": "...", "why": "...", "suggestion": "...",
            "steer": false}],  // steer true asks the owner now, in a Note
 "report": {"ran": ["command: result"], "read": ["what you read"],
            "lenses": ["which you ran"],
            "not_checked": ["a lens you skipped or a file unread, and why"],
            "risk": "blast radius, reversibility, migrations, hot paths"}
                               // report required when done
""",
}


def design_doc_dir(slug: str) -> str:
    """Return the repo-relative directory of a Project's working design documents."""
    return f"docs/projects/{slug}/"


def design_doc_path(dev_project: DevProjectRow) -> str:
    """Return the repo-relative path of the Project's working design document."""
    return f"{design_doc_dir(dev_project.slug)}design.md"


def section_heading(task: TaskRow) -> str:
    """Return the heading of a Task's section in the design document."""
    return f"## Task {task.position}: {task.title}"


def _section_of(design_doc: str, task: TaskRow) -> str | None:
    match = re.search(
        rf"^{re.escape(section_heading(task))}\n.*?(?=^## |\Z)",
        design_doc,
        flags=re.DOTALL | re.MULTILINE,
    )
    return None if match is None else match[0].rstrip()


def _task_list(tasks: list[TaskRow], task: TaskRow | None) -> str:
    return "\n".join(
        f"{t.position}. {t.title} ({t.state}, id {t.id})"
        + (" ← this Task" if task is not None and t.id == task.id else "")
        for t in tasks
    )


def _this_task(dev_project: DevProjectRow, task: TaskRow, dev_task: DevTaskRow) -> str:
    pr = "none yet" if dev_task.pr_number is None else f"#{dev_task.pr_number}"
    return "\n".join(
        [
            f"- title: {task.title}",
            f"- description: {task.description}",
            f"- type: {task.task_type}",
            f"- base branch: {dev_project.base_branch}",
            f"- branch: {dev_task.branch or 'not started'}",
            f"- PR: {pr}",
        ]
    )


def _design_doc(
    dev_project: DevProjectRow, task: TaskRow | None, design_doc: str
) -> str:
    lines = [f"- path: {design_doc_path(dev_project)}"]
    if task is not None:
        lines.append(f"- this Task's section heading: {section_heading(task)}")
        section = _section_of(design_doc, task)
        lines.append(
            f"\nThe section as it stands:\n\n```markdown\n{section}\n```"
            if section
            else "\nThe section has not been written yet."
        )
    return "\n".join(lines)


def _input(inp: StepInput) -> str:
    lines: list[str] = []
    if inp.feedback:
        lines.append(f"- feedback: {inp.feedback}")
    if inp.comments:
        lines.append("- comments:")
        lines.extend(
            f"  - [{c.item_id}] {c.author}"
            + (f" on {c.path}" + (f":{c.line}" if c.line else "") if c.path else "")
            + f" ({c.url}): {c.body}"
            for c in inp.comments
        )
    if inp.findings:
        lines.append("- findings:")
        lines.extend(
            f"  - [{f.id}] {f.as_line()}\n    evidence: {f.evidence}\n    fix: {f.fix}"
            for f in inp.findings
        )
    if inp.owner_text:
        lines.append(f"- owner_text: {inp.owner_text}")
    if inp.qa:
        lines.append("- qa:")
        lines.extend(f"  - Q: {qa.question}\n    A: {qa.answer}" for qa in inp.qa)
    if inp.merge_error:
        lines.append(f"- merge_error: {inp.merge_error}")
    if inp.guidance:
        lines.append(f"- guidance: {inp.guidance}")
    if inp.owner_asked:
        lines.append("- owner_asked: true")
    if inp.breakdown:
        lines.append("- breakdown: true")
    return "\n".join(lines)


def _answers(steps: list[StepRow]) -> dict[str, Answer]:
    """Every answer the Task's execute Steps gave, by the item it answers."""
    return {
        answer.to: answer
        for step in steps
        if step.kind == "execute" and step.result
        for answer in ExecuteOutcome.model_validate(step.result).answers
    }


def _ledger_finding(finding: Finding, answer: Answer | None) -> str:
    lines = [
        f"- [{finding.id}] {finding.as_line()}",
        f"  evidence: {finding.evidence}",
        f"  fix: {finding.fix}",
    ]
    if answer is not None:
        lines.append(f"  answered {answer.disposition}: {answer.evidence}")
    return "\n".join(lines)


def _round(step: StepRow, outcome: ValidateOutcome, answers: dict[str, Answer]) -> str:
    """Render one review round: its verdict, findings, deferred and dropped."""
    parts = [f"Round {step.kind} Step {step.id}: {outcome.verdict}"]
    parts.extend(
        _ledger_finding(finding, answers.get(finding.id))
        for finding in outcome.findings
    )
    parts.extend(
        f"- deferred: [{finding.id}] {finding.as_line()}"
        for finding in outcome.deferred
    )
    parts.extend(
        f"- dropped: {dropped.lens} · {dropped.path} claimed "
        f"{dropped.claim!r} — refuted: {dropped.reason}"
        for dropped in outcome.dropped
    )
    return "\n".join(parts)


def _ledger(steps: list[StepRow]) -> str:
    """Render the Task's earlier review rounds, in Step order, with their answers.

    It is not a store: it is what the Task's own validate and execute results
    already hold. A round whose findings a later round reads here must not
    raise them again without new evidence.
    """
    answers = _answers(steps)
    rounds = [
        _round(step, ValidateOutcome.model_validate(step.result), answers)
        for step in steps
        if step.kind in ("validate", "review") and step.result
    ]
    return "\n\n".join(rounds)


def _lenses(step: StepRow, lens_models: dict[str, str]) -> str:
    """Name the mode's lenses, and the model each lens subagent runs on."""
    light = step.kind == "validate"
    lines = [
        f"- mode: {'light' if light else 'deep'}",
        "- lenses: "
        + (
            ", ".join(LIGHT_LENSES) + ", plus security when the change touches "
            "where outside input enters"
            if light
            else "all seven"
        ),
    ]
    if lens_models:
        lines.append("- a lens subagent's model, where one is set:")
        lines.extend(
            f"  - {lens}: {model}" for lens, model in sorted(lens_models.items())
        )
    return "\n".join(lines)


def _contract(step: StepRow) -> str:
    kind = "project-plan" if step.task_id is None else step.kind
    shape = KIND_SHAPES[kind]
    legend = f"\n\n```\n{FINDING_SHAPE}\n```" if "FINDING" in shape else ""
    return (
        "When you finish, write one JSON object to the file named by "
        "`$ROBOT_OUTCOME_PATH` as your last act, shaped:\n\n```\n"
        + BASE_SHAPE
        + shape
        + "}\n```"
        + legend
    )


def render_context(  # noqa: PLR0913, PLR0917
    project: ProjectRow,
    dev_project: DevProjectRow,
    tasks: list[TaskRow],
    this_task: tuple[TaskRow, DevTaskRow] | None,
    step: StepRow,
    inp: StepInput,
    design_doc: str,
    earlier_steps: list[StepRow] | None = None,
    lens_models: dict[str, str] | None = None,
) -> str:
    """Render the app's part of a Session's context as headed markdown sections.

    `this_task` is the Step's Task and its Development row; None for a Project
    Step. `design_doc` is the document's current text, empty if it does not
    exist yet. `earlier_steps` are the Task's Steps before this one, in order,
    from which the review ledger is read. `lens_models` names the model each
    review lens runs on.
    """
    task = None if this_task is None else this_task[0]
    sections = [
        ("Project goal", project.goal),
        ("Tasks", _task_list(tasks, task)),
    ]
    if this_task is not None:
        sections.append(("This Task", _this_task(dev_project, *this_task)))
    sections.append(("Step", f"- kind: {step.kind}\n- id: {step.id}"))
    if step.kind in REVIEW_KINDS:
        sections.append(("Review", _lenses(step, lens_models or {})))
    sections.append(("Design doc", _design_doc(dev_project, task, design_doc)))
    if rendered := _input(inp):
        sections.append(("Input", rendered))
    if step.kind in LEDGER_KINDS and (ledger := _ledger(earlier_steps or [])):
        sections.append(("Review ledger", ledger))
    sections.append(("Outcome contract", _contract(step)))
    return "\n\n".join(f"## {title}\n{body}" for title, body in sections)
