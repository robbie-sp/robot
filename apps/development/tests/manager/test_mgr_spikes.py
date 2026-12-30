import pytest
from manager_support import asking, needs_input, spike_outcome, spikes_of

from core.inbox import NoteRow
from core.work import StepRow
from development.outcomes import DocumentOutcome
from development.steps import SpikeAsk, SpikeResult, StepInput

QUESTIONS = ["Does A hold?", "Does B hold?"]


def test_a_planning_step_asking_for_a_spike_starts_one(dev):
    task, design = asking(dev, QUESTIONS[0])

    (spike,) = spikes_of(dev, task)
    assert spike.state == "pending"
    assert StepInput.from_json(spike.input).spike == SpikeAsk(
        question=QUESTIONS[0], asked_by=design.id
    )
    task_now = dev.task(task.id)
    assert (task_now.state, task_now.blocked_on) == ("active", None)
    with dev.tx() as db:
        assert (
            db.query(NoteRow).filter_by(task_id=task.id, kind="question").count() == 0
        )


def test_a_finished_spike_reruns_the_asker_with_its_result(dev):
    task, _design = asking(dev, QUESTIONS[0])
    (spike,) = spikes_of(dev, task)

    dev.finish_step(spike.id, spike_outcome("A holds"))
    dev.drive()

    rerun = dev.latest_step(task.id)
    assert (rerun.kind, rerun.state) == ("design", "pending")
    assert StepInput.from_json(rerun.input).spike_results == [
        SpikeResult(
            question=QUESTIONS[0],
            answered=True,
            conclusion="A holds",
            evidence=["ran it: A holds"],
        )
    ]


def test_two_spikes_run_in_turn_and_only_the_last_reruns_the_asker(dev):
    task, design = asking(dev, *QUESTIONS)
    (first,) = spikes_of(dev, task)

    dev.finish_step(first.id, spike_outcome("A holds"))
    dev.drive()

    second = dev.latest_step(task.id)
    assert second.kind == "spike"
    assert StepInput.from_json(second.input).spike == SpikeAsk(
        question=QUESTIONS[1], asked_by=design.id
    )

    dev.finish_step(second.id, spike_outcome("B holds"))
    dev.drive()

    rerun = dev.latest_step(task.id)
    assert rerun.kind == "design"
    results = StepInput.from_json(rerun.input).spike_results
    assert [r.question for r in results] == QUESTIONS
    assert [r.conclusion for r in results] == ["A holds", "B holds"]


def test_a_spike_that_names_no_asker_is_refused(dev):
    task, _design = asking(dev, QUESTIONS[0])
    (spike,) = spikes_of(dev, task)
    dev.finish_step(spike.id, spike_outcome("A holds"))
    with dev.tx() as db:
        row = db.get_one(StepRow, spike.id)
        row.input = StepInput(spike=SpikeAsk(question="q", asked_by=9999)).to_json()
        with pytest.raises(ValueError, match="no asking Step"):
            dev.manager.judge(db, row, row.result)


def test_a_rerun_asker_re_asking_an_answered_question_goes_to_the_owner(dev):
    task, _design = asking(dev, QUESTIONS[0])
    (spike,) = spikes_of(dev, task)
    dev.finish_step(spike.id, spike_outcome("A holds"))
    dev.drive()
    rerun = dev.latest_step(task.id)

    dev.finish_step(
        rerun.id,
        needs_input("Which?", DocumentOutcome).model_copy(
            update={"spikes": [QUESTIONS[0]]}
        ),
    )
    dev.drive()

    assert len(spikes_of(dev, task)) == 1
    assert dev.task(task.id).blocked_on == "owner"
