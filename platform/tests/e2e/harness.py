"""Real Core against the fake GitHub and fake pi, driven through its HTTP API.

`CoreUnderTest` runs what `run_core` runs except the server and the notifier:
the subscribers, the Session runner, the sweep schedule and the Scheduler.
Tests command Core only through `api` (and GitHub through the fake), and observe
State through `wait_for` and `read`. The scenario builders write fake pi entries
(see `fakes/fake_pi.py`).
"""

import asyncio
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, Any, Self

import httpx
from session_support import FAKE_PI, fake_session_env
from sqlalchemy import select

from core.client.schemas import NoteOut
from core.config import Config
from core.db import transaction
from core.history import FactRow
from core.inbox import NoteRow
from core.wiring import build_core
from core.work import ProjectRow, StepRow, TaskRow
from development import steps

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from fakes.github_state import FakeGitHub
    from sqlalchemy.orm import Session

    from core.wiring import Core

REPO = "robbie-sp/demo"
BASE_URL = "http://127.0.0.1:8765"
POLL_S = 0.05
TIMEOUT_S = 60


def e2e_config(tmp_path: Path, github: FakeGitHub) -> Config:
    """Core's configuration for the end-to-end tests: one repo, which is Core's."""
    return Config(
        runtime_dir=tmp_path / "runtime",
        apps={"development": {"repos": [REPO]}},
        core_repo=REPO,
        pi_command=[sys.executable, str(FAKE_PI)],
        session_env=fake_session_env(tmp_path),
        gh_bin=str(github.bin_dir / "gh"),
        git_remote_template=github.remote_template,
        session_timeout_minutes=1,
        checkout_dir=tmp_path / "checkout",
    )


def missing_extensions() -> list[Path]:
    """Return the pi extensions Development's Steps name that are not installed.

    The end-to-end tests run Development's real Steps, whose Session profile
    fails on a missing extension; `platform/setup` installs them.
    """
    names = {name for names in steps.STEP_EXTENSIONS.values() for name in names}
    paths = sorted(steps.EXTENSIONS_DIR / name for name in names)
    return [path for path in paths if not path.exists()]


class CoreUnderTest:
    """An async context manager running Core on `config` for one test.

    Entering builds Core, recovers interrupted Sessions, catches the subscribers
    up and starts the loops; leaving cancels them and waits for their threads,
    as a process exit would stop them. A later instance on the same `config`
    is Core restarted.
    """

    def __init__(self, config: Config, github: FakeGitHub) -> None:
        self.config = config
        self.github = github

    async def __aenter__(self) -> Self:
        self.core: Core = build_core(self.config)
        self._executor = ThreadPoolExecutor()
        asyncio.get_running_loop().set_default_executor(self._executor)
        await asyncio.to_thread(self._recover)
        await asyncio.to_thread(self.core.subscribers.catch_up_all)
        self._loops = [
            asyncio.create_task(loop)
            for loop in (
                self.core.subscribers.run(),
                self.core.sessions.run(),
                self.core.sweeps.run(),
                self.core.triggers.run(),
            )
        ]
        self.api = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.core.app), base_url=BASE_URL
        )
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.api.aclose()
        for loop in self._loops:
            loop.cancel()
        await asyncio.gather(*self._loops, return_exceptions=True)
        self._executor.shutdown(wait=True)
        self.core.services.engine.dispose()

    def _recover(self) -> None:
        with self.core.services.transaction() as db:
            self.core.sessions.recover(db)

    def _check_running(self) -> None:
        """Fail at once if a subscriber stopped or a loop ended."""
        if self.core.subscribers.stopped:
            msg = f"subscribers stopped: {self.core.subscribers.stopped}"
            raise AssertionError(msg)
        for loop in self._loops:
            if loop.done():
                msg = f"a Core loop ended: {loop!r}"
                raise AssertionError(msg) from loop.exception()

    async def read[T](self, query: Callable[..., T], *args: object) -> T:
        """Return `query(db, *args)`, read in a transaction of its own."""
        self._check_running()
        with transaction(self.core.services.engine) as db:
            return query(db, *args)

    async def wait_for(
        self,
        pred: Callable[[Session], bool],
        timeout: float = TIMEOUT_S,  # noqa: ASYNC109 (each wait has its own deadline)
    ) -> None:
        """Wait until `pred(db)` holds; fail with a summary of State if it doesn't."""
        try:
            async with asyncio.timeout(timeout):
                while True:
                    if await self.read(pred):
                        return
                    await asyncio.sleep(POLL_S)
        except TimeoutError:
            summary = await self.read(_summary)
            msg = f"timed out waiting for {pred!r}\n{summary}"
            raise AssertionError(msg) from None

    async def open_note(
        self,
        kind: str | None = None,
        title_contains: str | None = None,
        timeout: float = TIMEOUT_S,  # noqa: ASYNC109 (each wait has its own deadline)
        task_title: str | None = None,
    ) -> NoteOut:
        """Wait for the one open Note of `kind`, titled so, about the Task titled so."""
        try:
            async with asyncio.timeout(timeout):
                while True:
                    self._check_running()
                    response = await self.api.get("/api/notes")
                    response.raise_for_status()
                    matches = [
                        note
                        for note in map(NoteOut.model_validate, response.json())
                        if (kind is None or note.kind == kind)
                        and (title_contains is None or title_contains in note.title)
                        and (task_title is None or note.task_title == task_title)
                    ]
                    if len(matches) > 1:
                        titles = [note.title for note in matches]
                        msg = f"several open Notes match: {titles}"
                        raise AssertionError(msg)
                    if matches:
                        return matches[0]
                    await asyncio.sleep(POLL_S)
        except TimeoutError:
            summary = await self.read(_summary)
            msg = f"no open {kind or ''} Note titled *{title_contains}*\n{summary}"
            raise AssertionError(msg) from None

    async def answer(
        self, note_id: int, response: str, text: str | None = None
    ) -> NoteOut:
        """Answer a Note as the owner."""
        answered = await self.api.post(
            f"/api/notes/{note_id}/answer", json={"response": response, "text": text}
        )
        answered.raise_for_status()
        return NoteOut.model_validate(answered.json())

    async def pr_number(self, title: str) -> int:
        """The number of the PR the client shows on the Task titled `title`."""
        response = await self.api.get("/api/tasks")
        response.raise_for_status()
        (shown,) = [t for t in response.json() if t["title"] == title]
        (pr,) = [d for d in shown["details"] if d["label"] == "PR"]
        return int(pr["value"].removeprefix("#"))

    async def sweep(self) -> None:
        """Check GitHub now, as the owner can from the client."""
        swept = await self.api.post("/api/sources/github/sweep")
        swept.raise_for_status()


def _summary(db: Session) -> str:
    """Describe State and the end of the log, for a failed wait."""
    tasks = db.scalars(select(TaskRow).order_by(TaskRow.position))
    steps = db.scalars(select(StepRow).order_by(StepRow.id))
    notes = db.scalars(select(NoteRow).where(NoteRow.state == "open"))
    facts = db.scalars(select(FactRow).order_by(FactRow.id.desc()).limit(30))
    return "\n".join(
        [
            "tasks: " + ", ".join(f"{t.title} [{t.state}]" for t in tasks),
            "steps: "
            + ", ".join(f"{s.id}:{s.kind}@{s.task_id} [{s.state}]" for s in steps),
            "open notes: " + ", ".join(f"{n.title} [{n.kind}]" for n in notes),
            "last facts: " + ", ".join(f.type for f in reversed(list(facts))),
        ]
    )


def project(db: Session) -> ProjectRow:
    """The test's one Project."""
    return db.scalars(select(ProjectRow)).one()


def task(db: Session, title: str) -> TaskRow:
    """The Task titled `title`."""
    return db.scalars(select(TaskRow).where(TaskRow.title == title)).one()


def note(db: Session, note_id: int) -> NoteRow:
    """The Note with id `note_id`."""
    return db.get_one(NoteRow, note_id)


def task_steps(db: Session, title: str) -> list[StepRow]:
    """The Steps of the Task titled `title`, oldest first."""
    return list(
        db.scalars(
            select(StepRow)
            .where(StepRow.task_id == task(db, title).id)
            .order_by(StepRow.id)
        )
    )


def project_steps(db: Session) -> list[StepRow]:
    """The Project Steps (Steps of no Task), oldest first."""
    return list(
        db.scalars(
            select(StepRow).where(StepRow.task_id.is_(None)).order_by(StepRow.id)
        )
    )


def file_on_main(github: FakeGitHub, path: str) -> str | None:
    """Return `path` on the fake remote's `main`, or None if it isn't there."""
    shown = subprocess.run(
        [
            "git",
            "--git-dir",
            str(github.root / "remotes" / f"{REPO}.git"),
            "show",
            f"main:{path}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return shown.stdout if shown.returncode == 0 else None


# Scenario builders: one fake pi entry each.


def breakdown(*titles: str) -> dict[str, Any]:
    """A Project plan Step proposing a breakdown into build Tasks, in order."""
    ops = [
        {
            "op": "create",
            "title": title,
            "description": f"Do {title}.",
            "after": None if index == 0 else f"new:{index - 1}",
        }
        for index, title in enumerate(titles)
    ]
    return {
        "outcome": {
            "status": "done",
            "summary": "A breakdown.",
            "plan_change": {"ops": ops},
        }
    }


def no_change() -> dict[str, Any]:
    """A Project plan Step proposing no change."""
    return {
        "outcome": {
            "status": "done",
            "summary": "Nothing to change.",
            "plan_change": {"ops": []},
        }
    }


def revision(title: str, goal: str) -> dict[str, Any]:
    """A Project plan Step revising the Project's title and goal."""
    return {
        "outcome": {
            "status": "done",
            "summary": "A revised title and goal.",
            "plan_change": {"project": {"title": title, "goal": goal}, "ops": []},
        }
    }


def task_plan(document: str) -> dict[str, Any]:
    """A Task plan Step writing its document to its Session's document directory."""
    return {
        "document": document,
        "outcome": {"status": "done", "summary": "A plan."},
    }


def project_design(document: str) -> dict[str, Any]:
    """A Project design Step writing its document to its document directory."""
    return task_plan(document) | {
        "outcome": {"status": "done", "summary": "A Project design."}
    }


def execute(path: str, content: str, *, open_pr: bool = False) -> dict[str, Any]:
    """An execute Step writing `path`, pushing it and (first time) opening the PR.

    It answers every finding and comment its prompt lists, as a done execute
    outcome must.
    """
    return {
        "edits": {path: content},
        "commit": True,
        "push": True,
        "open_pr": open_pr,
        "outcome": {
            "status": "done",
            "summary": f"Wrote {path}.",
            "pr_number": "$PR",
            "answers": "$ANSWERS",
        },
    }


def finding(problem: str, *, number: int = 1) -> dict[str, Any]:
    """A finding with every field a validate outcome requires of one."""
    return {
        "id": f"t:r1:{number}",
        "lens": "tests",
        "path": "src/one.py",
        "line": 1,
        "problem": problem,
        "evidence": "src/one.py:1 is asserted nowhere",
        "fix": "Add the test",
    }


def review(recommendations: list[str] | None = None) -> dict[str, Any]:
    """A Project review Step: a verdict, and a recommendation per entry."""
    return {
        "outcome": {
            "status": "done",
            "summary": "Reviewed the whole Project.",
            "verdict": "fail" if recommendations else "pass",
            "observations": ["The Project follows its design."],
            "recommendations": [
                {
                    "id": f"1:{number}",
                    "kind": "change",
                    "problem": problem,
                    "evidence": "src/two.py and src/one.py",
                    "fix": "Share one helper",
                }
                for number, problem in enumerate(recommendations or [], start=1)
            ],
            "report": {
                "ran": ["check: exit 0", "check deep: 1 finding"],
                "read": ["every file the Project changed"],
                "lenses": [
                    "intent",
                    "correctness",
                    "tests",
                    "security",
                    "architecture",
                    "quality",
                    "documents",
                ],
                "not_checked": [],
                "risk": "Low.",
            },
            "check": {
                "command": "platform/check",
                "exit_code": 0,
                "summary": "9 passed",
            },
        }
    }


def validate(
    verdict: str,
    findings: list[str] | None = None,
    deferred: list[str] | None = None,
) -> dict[str, Any]:
    """A validate Step with `verdict`, and a finding per entry of each list."""
    return {
        "outcome": {
            "status": "done",
            "summary": f"Validation: {verdict}.",
            "verdict": verdict,
            "findings": [
                finding(problem, number=i)
                for i, problem in enumerate(findings or [], start=1)
            ],
            "deferred": [
                finding(problem, number=i) | {"lens": "quality"}
                for i, problem in enumerate(deferred or [], start=1)
            ],
            "check": {
                "command": "platform/check",
                "exit_code": 0,
                "summary": "9 passed",
            },
            "report": {
                "ran": ["check: exit 0"],
                "read": ["the diff"],
                "lenses": ["tests"],
                "not_checked": [],
                "risk": "Low.",
            },
        }
    }


def needs_input(question: str) -> dict[str, Any]:
    """A Step that ends asking the owner `question`."""
    return {
        "outcome": {
            "status": "needs_input",
            "summary": "A question.",
            "question": question,
        }
    }


def manage(action: str, reason: str, **fields: Any) -> dict[str, Any]:
    """A Manager Step that recommends `action`; `item_ids` may be `"$ITEMS"`."""
    return {
        "outcome": {
            "status": "done",
            "summary": f"Recommend {action}.",
            "move": {"action": action, "reason": reason, **fields},
        }
    }


def crash() -> dict[str, Any]:
    """A Session whose pi exits before settling."""
    return {"behaviour": "crash"}


def bad_json() -> dict[str, Any]:
    """A Session that writes an outcome that is not JSON."""
    return {"behaviour": "bad_json"}


def hang() -> dict[str, Any]:
    """A Session that never settles."""
    return {"behaviour": "hang"}
