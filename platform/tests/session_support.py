import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from core.history import FactRow, SubscriberRunner, payload_of
from core.work.sessions.app import (
    BaseOutcome,
    OutcomeInvalid,
    SessionSpec,
    WorkdirFailed,
)

if TYPE_CHECKING:
    from core.services import Services
    from core.work.sessions.runner import SessionRunner

FAKE_PI = Path(__file__).resolve().parent / "fakes" / "fake_pi.py"


class EchoApp:
    """A trivial SessionApp: prompts with the Step id, accepts any BaseOutcome.

    Each Step works in an empty directory; preparing it fails for `failing_steps`.
    Every Session runs `setup` first.
    """

    def __init__(self):
        self.failing_steps: set[int] = set()
        self.setup: list[str] = []

    def prepare_workdir(self, services, step_id):
        if step_id in self.failing_steps:
            msg = f"no workdir for step {step_id}"
            raise WorkdirFailed(msg)
        workdir = services.config.runtime_dir / "workdirs" / str(step_id)
        workdir.mkdir(parents=True, exist_ok=True)
        (workdir / "AGENTS.md").write_text("rules\n")
        return workdir

    def spec(self, db, step, workdir, outcome_path):
        return SessionSpec(
            prompt=f"work step {step.id}",
            system_prompt_files=[],
            cwd=workdir,
            env={"ECHO_APP": "1"},
            name=f"test/{step.kind}-{step.id}",
            setup=self.setup,
        )

    def parse_outcome(self, db, step, data):
        try:
            return BaseOutcome.model_validate(data)
        except ValidationError as exc:
            raise OutcomeInvalid(str(exc)) from exc


def subscriber_runner(services, *subscribers):
    """A SubscriberRunner over `subscribers`; with none it is always caught up."""
    return SubscriberRunner(services.engine, services.bus, subscribers)


def fake_session_env(tmp_path) -> dict[str, str]:
    """The `session_env` a Session running the fakes needs.

    The fake pi reads its scenario from `<tmp_path>/scenario.json`. `PATH` and
    the fake `gh`'s state are the test process's, where set.
    """
    carried = {
        name: value
        for name, value in os.environ.items()
        if name in ("PATH", "FAKE_GH_ROOT")
    }
    return {"FAKE_PI_SCENARIO": str(tmp_path / "scenario.json")} | carried


def write_scenario(path, scenario):
    """Write a fake pi scenario."""
    path.write_text(json.dumps(scenario))
    return path


def facts_of(db, *types):
    rows = db.scalars(
        select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
    )
    return [payload_of(row) for row in rows]


@dataclass
class RunnerEnv:
    services: Services
    runner: SessionRunner
    app: EchoApp
    tmp_path: Path
    monkeypatch: pytest.MonkeyPatch

    def scenario(self, scenario):
        return write_scenario(self.tmp_path / "scenario.json", scenario)

    async def run_until(self, predicate, within_s=20):
        """Run the runner until `predicate(db)` holds, then cancel it."""
        task = asyncio.create_task(self.runner.run())
        try:
            async with asyncio.timeout(within_s):
                while not task.done():
                    with self.services.transaction() as db:
                        if predicate(db):
                            return
                    await asyncio.sleep(0.05)
                await task
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task


def process_is_gone(pid):
    """Whether `pid` has exited; a zombie nobody has reaped yet counts as gone."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except FileNotFoundError, ProcessLookupError:
        # A process reaped between the open and the read raises ProcessLookupError.
        return True
    return stat.rsplit(")", 1)[1].split()[0] == "Z"
