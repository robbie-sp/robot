from pathlib import Path

import pytest
from fixture_seq import SeqManager
from sqlalchemy import select

from core.config import Config
from core.history import FactContext, FactRow, SubscriberRunner, append
from core.wiring import build_services
from core.work import (
    Advance,
    AdvanceInvalid,
    ProjectAbandoned,
    ProjectCreateRequested,
    ProjectRow,
    Rerun,
    Sequencer,
    Settled,
    StepAccepted,
    StepDone,
    StepFailed,
    StepInterrupted,
    StepKindInvalid,
    StepRow,
    StepStartRequested,
    TaskAbandoned,
    TaskCreateRequested,
    TaskRow,
)

SEQ_APPS = Path(__file__).resolve().parents[1] / "fixture_seq_apps"
SEQ = FactContext(principal="manager:seq", app="seq")
WORKER = FactContext(principal="core:work", app="seq")
DONE = {"status": "done", "summary": "finished"}


class Chain:
    """A seq Task of type chain with its Sequencer driven by hand."""

    def __init__(self, tmp_path):
        self.services = build_services(
            Config(runtime_dir=tmp_path / "runtime", apps_dir=SEQ_APPS)
        )
        self.manager = SeqManager()
        self.manager.script = []
        self.sequencer = Sequencer(self.services, {"seq": self.manager})
        self.runner = SubscriberRunner(
            self.services.engine, self.services.bus, [self.sequencer]
        )
        with self.services.transaction() as db:
            router = self.services.router
            router.submit(
                db,
                ProjectCreateRequested(
                    title="P", goal="g", subject={}, owner_note_id=None
                ),
                SEQ,
            )
            self.project_id = db.scalars(select(ProjectRow.id)).one()
            ctx = SEQ.model_copy(update={"project_id": self.project_id})
            router.submit(
                db,
                TaskCreateRequested(
                    project_id=self.project_id,
                    task_type="chain",
                    title="T",
                    description="t.",
                ),
                ctx,
            )
            self.task_id = db.scalars(select(TaskRow.id)).one()
        self.start("a")
        self.drive()

    def start(self, kind):
        with self.services.transaction() as db:
            self.services.router.submit(
                db,
                StepStartRequested(
                    kind=kind,
                    project_id=self.project_id,
                    task_id=self.task_id,
                    input={},
                ),
                SEQ,
            )

    def drive(self):
        self.runner.catch_up(self.sequencer)

    def finish(self, payload=None):
        """End the latest Step with `payload` (done by default); run the sequencer."""
        with self.services.transaction() as db:
            step_id = self.kinds_ids(db)[-1][0]
            append(
                db,
                payload or StepDone(step_id=step_id, result=DONE),
                WORKER.model_copy(
                    update={
                        "project_id": self.project_id,
                        "task_id": self.task_id,
                        "step_id": step_id,
                    }
                ),
            )
        self.drive()

    def done(self, result=None):
        with self.services.transaction() as db:
            step_id = self.kinds_ids(db)[-1][0]
        self.finish(StepDone(step_id=step_id, result=result or DONE))

    def kinds_ids(self, db):
        rows = db.execute(select(StepRow.id, StepRow.kind).order_by(StepRow.id)).all()
        return [(row.id, row.kind) for row in rows]

    def kinds(self):
        with self.services.transaction() as db:
            return [kind for _, kind in self.kinds_ids(db)]

    def request_types(self):
        with self.services.transaction() as db:
            return [
                (row.type, row.principal)
                for row in db.scalars(select(FactRow).order_by(FactRow.id))
                if row.type in ("StepStartRequested", "StepAcceptRequested")
            ]


@pytest.fixture
def chain(tmp_path):
    chain = Chain(tmp_path)
    yield chain
    chain.services.engine.dispose()


def test_advance_without_gate_starts_next_step(chain):
    chain.manager.script = [Advance({"x": 1})]
    chain.done()
    assert chain.kinds() == ["a", "b"]
    with chain.services.transaction() as db:
        assert db.scalars(select(StepRow).where(StepRow.kind == "b")).one().input == {
            "x": 1
        }
    assert chain.request_types()[-1] == ("StepStartRequested", "core:sequencer")


def test_gated_step_requests_accept_and_stops(chain):
    chain.manager.script = [Advance(), Advance()]
    chain.done()
    chain.done()
    assert chain.kinds() == ["a", "b"]
    assert chain.request_types()[-1] == ("StepAcceptRequested", "core:sequencer")


def test_accepted_gate_starts_next_with_input_for(chain):
    chain.manager.script = [Advance(), Advance()]
    chain.done()
    chain.done()
    with chain.services.transaction() as db:
        step_id = chain.kinds_ids(db)[-1][0]
    chain.finish(StepAccepted(step_id=step_id))
    assert chain.kinds() == ["a", "b", "c"]
    with chain.services.transaction() as db:
        assert db.scalars(select(StepRow).where(StepRow.kind == "c")).one().input == {
            "from": "input_for",
            "kind": "c",
        }


def test_rerun_starts_named_step(chain):
    chain.manager.script = [Rerun("a", {"again": True})]
    chain.done()
    assert chain.kinds() == ["a", "a"]


def test_settled_starts_nothing(chain):
    chain.manager.script = [Settled()]
    chain.done()
    assert chain.kinds() == ["a"]


def test_advance_past_last_step_is_rejected(chain):
    chain.manager.script = [Advance(), Advance(), Advance()]
    chain.done()
    chain.done()
    with chain.services.transaction() as db:
        step_id = chain.kinds_ids(db)[-1][0]
    chain.finish(StepAccepted(step_id=step_id))
    with pytest.raises(AdvanceInvalid):
        chain.done()


def test_rerun_to_undeclared_kind_fails(chain):
    chain.manager.script = [Rerun("zzz")]
    with pytest.raises(StepKindInvalid):
        chain.done()


@pytest.mark.parametrize(
    "result",
    [
        {"status": "needs_input", "summary": "s", "question": "q?"},
        {"status": "failed", "summary": "s", "error": "boom"},
    ],
)
def test_not_done_outcomes_are_not_sequenced(chain, result):
    chain.manager.script = [Advance()]
    chain.done(result)
    assert chain.kinds() == ["a"]
    assert len(chain.manager.script) == 1


def test_failed_and_interrupted_steps_are_not_sequenced(chain):
    chain.manager.script = [Advance()]
    with chain.services.transaction() as db:
        step_id = chain.kinds_ids(db)[-1][0]
    chain.finish(StepFailed(step_id=step_id, error="boom"))
    chain.finish(StepInterrupted(step_id=step_id))
    assert chain.kinds() == ["a"]
    assert len(chain.manager.script) == 1


def test_done_step_of_closed_task_is_ignored(chain):
    chain.manager.script = [Advance()]
    chain.finish(TaskAbandoned(task_id=chain.task_id, reason="r", by="owner"))
    chain.done()
    assert chain.kinds() == ["a"]
    assert len(chain.manager.script) == 1


def test_done_step_of_inactive_project_is_ignored(chain):
    chain.manager.script = [Advance()]
    chain.finish(ProjectAbandoned(project_id=chain.project_id, reason="r"))
    chain.done()
    assert chain.kinds() == ["a"]
    assert len(chain.manager.script) == 1
