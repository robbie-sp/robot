from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from sqlalchemy import select

from core.broker.facts import DeliverableStageRequested, DomainRequestPublishRequested
from core.broker.session import BrokerSession  # noqa: TC001
from core.broker.trust import level_of, note_read, session_trust
from core.history import FactRow
from core.inbox.names import BareTaskNumber, reject_bare_task_number
from core.policy import may_read_history
from core.sources import installed_readers, run_sweep
from core.work.projects.models import ProjectRow
from core.work.tasks.facts import TaskCreateRequested

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from sqlalchemy.orm import Session

    from core.policy import TrustLevel
    from core.route import Request
    from core.services import Services

MAX_HISTORY_FACTS = 200
TASK_NAMES = (
    " Text that names a Task by number alone, such as `Task 2`, is refused: "
    "write `Title (#id)`."
)


class ToolError(Exception):
    """The call is well formed but cannot be done; the Session is told why."""


@dataclass(frozen=True)
class ToolEnv:
    """What a Tool runs with: Core's services, the open transaction and the caller."""

    services: Services
    db: Session
    session: BrokerSession


class _Args(BaseModel):
    """Arguments of a Tool; an unknown name, such as `app`, is refused."""

    model_config = ConfigDict(extra="forbid")


class ReadHistoryArgs(_Args):
    """Arguments of `read_history`."""

    after_id: int = Field(default=0, ge=0)
    types: list[str] | None = None
    limit: int = Field(default=50, ge=1)


class PublishDomainRequestArgs(_Args):
    """Arguments of `publish_domain_request`."""

    need: str
    content: dict[str, JsonValue] = {}


class CreateTaskArgs(_Args):
    """Arguments of `create_task`; the app is the Session's own."""

    type: str
    title: str
    description: str = ""
    project_id: int | None = None


class StageDeliverableArgs(_Args):
    """Arguments of `stage_deliverable`."""

    kind: str
    title: str
    body: str
    gate: str


class SweepArgs(_Args):
    """Arguments of `sweep`: none; the sweep is of the Session's own app."""


@dataclass(frozen=True)
class Tool:
    """A Tool the broker offers: its name, arguments and what it does."""

    name: str
    description: str
    args: type[_Args]
    run: Callable[[ToolEnv, Any], dict[str, JsonValue]]
    # False for a Tool that reads GitHub before it writes: no lock across the read.
    immediate: bool = True

    def listing(self) -> dict[str, JsonValue]:
        """Return the MCP description of this Tool."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.args.model_json_schema(),
        }


def _fact_json(row: FactRow) -> dict[str, JsonValue]:
    return {
        "id": row.id,
        "type": row.type,
        "at": row.at.isoformat(),
        "principal": row.principal,
        "app": row.app,
        "project_id": row.project_id,
        "task_id": row.task_id,
        "step_id": row.step_id,
        "request_id": row.request_id,
        "payload": row.payload,
    }


def read_history(env: ToolEnv, args: ReadHistoryArgs) -> dict[str, JsonValue]:
    """Return Facts after `after_id`: this Session's app's and Core's own."""
    query = (
        select(FactRow)
        .where(
            FactRow.id > args.after_id,
            (FactRow.app.is_(None)) | (FactRow.app == env.session.app),
        )
        .order_by(FactRow.id)
        .limit(min(args.limit, MAX_HISTORY_FACTS))
    )
    if args.types is not None:
        query = query.where(FactRow.type.in_(args.types))
    rows = [
        row
        for row in env.db.scalars(query)
        if may_read_history(env.session.principal, env.session.app, row.app)
    ]
    for row in rows:
        if row.type == "ItemArrived":
            level = level_of(row.payload.get("trust_level"))
            note_read(env.db, env.session, row.id, level)
    return {"facts": [_fact_json(row) for row in rows]}


def _stamp(env: ToolEnv) -> TrustLevel:
    """Return the Session's trust now; only the broker sets it on a Request."""
    return session_trust(env.db, env.session.session_id)


def _texts(value: JsonValue) -> Iterator[str]:
    """Yield every text in `value`, the keys of its objects included."""
    match value:
        case str():
            yield value
        case dict():
            for key, item in value.items():
                yield key
                yield from _texts(item)
        case list():
            for item in value:
                yield from _texts(item)


def _submit(env: ToolEnv, request: Request) -> bool:
    """Submit as the Session on the ordinary route; return whether it was held.

    A text that names a Task by number alone is refused, so the Session can write
    it again: a Note may quote it to the owner, and no Note names a Task that way.
    """
    try:
        for field, value in request.model_dump(mode="json").items():
            for text in _texts(value):
                reject_bare_task_number(text, field)
    except BareTaskNumber as error:
        raise ToolError(str(error)) from error
    outcome = env.services.router.submit(env.db, request, env.session.context())
    return outcome == "held"


def _latest(env: ToolEnv, fact_type: str) -> int:
    """Return the id of the newest Fact of `fact_type` this Session's Step caused."""
    return (
        env.db.scalars(
            select(FactRow.id)
            .where(
                FactRow.type == fact_type,
                FactRow.principal == env.session.principal,
                FactRow.step_id == env.session.step_id,
            )
            .order_by(FactRow.id.desc())
        ).first()
        or 0
    )


def _outcome(held: bool, request_id: int) -> dict[str, JsonValue]:  # noqa: FBT001
    if held:
        return {"held": True, "request_id": request_id}
    return {"request_id": request_id}


def publish_domain_request(
    env: ToolEnv, args: PublishDomainRequestArgs
) -> dict[str, JsonValue]:
    """Publish a domain request."""
    held = _submit(
        env,
        DomainRequestPublishRequested(
            need=args.need,
            content=args.content,
            source_trust=_stamp(env),
        ),
    )
    request_id = _latest(env, "DomainRequestPublishRequested")
    return (
        {"held": True, "request_id": request_id} if held else {"request_id": request_id}
    )


def create_task(env: ToolEnv, args: CreateTaskArgs) -> dict[str, JsonValue]:
    """Create a Task of the Session's own app."""
    if args.project_id is not None:
        project = env.db.get(ProjectRow, args.project_id)
        if project is None or project.app != env.session.app:
            msg = f"project {args.project_id} is not a Project of {env.session.app}"
            raise ToolError(msg)
    held = _submit(
        env,
        TaskCreateRequested(
            project_id=args.project_id,
            task_type=args.type,
            title=args.title,
            description=args.description,
            source_trust=_stamp(env),
        ),
    )
    request_id = _latest(env, "TaskCreateRequested")
    if held:
        return {"held": True, "request_id": request_id}
    task_id = env.db.scalars(
        select(FactRow.id).where(
            FactRow.type == "TaskCreated", FactRow.request_id == request_id
        )
    ).one()
    return {"task_id": task_id, "request_id": request_id}


def stage_deliverable(env: ToolEnv, args: StageDeliverableArgs) -> dict[str, JsonValue]:
    """Stage a Deliverable at one of the Session's app's gates."""
    gates = env.services.apps[env.session.app].manifest.gates
    if args.gate not in gates:
        msg = f"{env.session.app} has no gate {args.gate!r}; its gates are {gates}"
        raise ToolError(msg)
    held = _submit(
        env,
        DeliverableStageRequested(
            kind=args.kind,
            title=args.title,
            body=args.body,
            gate_name=args.gate,
            source_trust=_stamp(env),
        ),
    )
    request_id = _latest(env, "DeliverableStageRequested")
    return (
        {"held": True, "request_id": request_id} if held else {"request_id": request_id}
    )


def sweep(env: ToolEnv, args: SweepArgs) -> dict[str, JsonValue]:  # noqa: ARG001
    """Sweep the Session's own app's Sources; return counts and a cursor, no items."""
    app = env.session.app
    if not installed_readers(env.services.apps, app):
        msg = f"{app} has no readers to sweep"
        raise ToolError(msg)
    interval = timedelta(seconds=env.services.config.session_sweep_seconds)
    last = env.db.scalars(
        select(FactRow.at)
        .where(FactRow.type == "SweepRequested", FactRow.app == app)
        .order_by(FactRow.id.desc())
    ).first()
    if last is not None and datetime.now(UTC) - last < interval:
        return {"skipped": f"{app} was swept less than {interval.seconds}s ago"}
    result = run_sweep(env.db, env.services, env.session.context(), app)
    return {
        "new_items": result.new_items,
        "after_id": result.after_id,
        "errors": list(result.errors),
    }


TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (
        Tool(
            "read_history",
            "Read Facts from History after an id: your app's and Core's own.",
            ReadHistoryArgs,
            read_history,
        ),
        Tool(
            "publish_domain_request",
            "Publish a need, in the domain's own terms, for an app to answer."
            + TASK_NAMES,
            PublishDomainRequestArgs,
            publish_domain_request,
        ),
        Tool(
            "create_task",
            "Create a Task of one of your app's task types." + TASK_NAMES,
            CreateTaskArgs,
            create_task,
        ),
        Tool(
            "stage_deliverable",
            "Stage a Deliverable for the owner at one of your app's gates."
            + TASK_NAMES,
            StageDeliverableArgs,
            stage_deliverable,
        ),
        Tool(
            "sweep",
            "Check your app's Sources for new items; read them with read_history.",
            SweepArgs,
            sweep,
            immediate=False,
        ),
    )
}
