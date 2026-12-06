import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import JsonValue, ValidationError

from core.broker.facts import ToolCalled
from core.broker.tools import TOOLS, ToolEnv, ToolError
from core.history import append
from core.policy import ScopeDenied

if TYPE_CHECKING:
    from core.broker.session import BrokerSession
    from core.services import Services

logger = logging.getLogger(__name__)


class UnknownToolError(Exception):
    """The Session named a Tool the broker does not offer."""


@dataclass(frozen=True)
class ToolResult:
    """What a Tool call returns to the Session: data, or an error message."""

    is_error: bool
    data: dict[str, Any]


def _record(
    services: Services,
    session: BrokerSession,
    tool: str,
    outcome: str,
    detail: str,
) -> None:
    """Record a failed call in its own transaction, after the effect rolled back."""
    try:
        with services.transaction() as db:
            append(
                db,
                ToolCalled.model_validate(
                    {
                        "tool": tool,
                        "outcome": outcome,
                        "detail": detail,
                        "session_id": session.session_id,
                    }
                ),
                session.context(),
            )
    except Exception:
        logger.exception("recording ToolCalled(%s) for %s failed", outcome, tool)


def dispatch(
    services: Services, session: BrokerSession, tool_name: str, arguments: JsonValue
) -> ToolResult:
    """Run one Tool call as `session` and record it.

    Order: unknown Tool, argument validation, then the Tool in one transaction
    that also records `ToolCalled(ok)`. A denial or error rolls that back and is
    recorded in a second transaction. Only an unknown Tool raises.
    """
    tool = TOOLS.get(tool_name)
    if tool is None:
        _record(services, session, tool_name, "error", "unknown Tool")
        msg = f"unknown Tool {tool_name!r}"
        raise UnknownToolError(msg)
    try:
        args = tool.args.model_validate(arguments if arguments is not None else {})
    except ValidationError as exc:
        detail = f"invalid arguments: {exc}"
        _record(services, session, tool_name, "error", detail)
        return ToolResult(is_error=True, data={"error": detail})
    try:
        with services.transaction(immediate=tool.immediate) as db:
            data = tool.run(ToolEnv(services, db, session), args)
            append(
                db,
                ToolCalled(
                    tool=tool_name,
                    outcome="ok",
                    detail="held" if data.get("held") else None,
                    session_id=session.session_id,
                ),
                session.context(),
            )
    except ScopeDenied as exc:
        _record(services, session, tool_name, "denied", str(exc))
        return ToolResult(is_error=True, data={"error": f"denied: {exc}"})
    except ToolError as exc:
        _record(services, session, tool_name, "error", str(exc))
        return ToolResult(is_error=True, data={"error": str(exc)})
    except Exception as exc:
        logger.exception("Tool %s raised for Session %s", tool_name, session.session_id)
        detail = f"{type(exc).__name__}: {exc}"
        _record(services, session, tool_name, "error", detail)
        return ToolResult(is_error=True, data={"error": detail})
    return ToolResult(is_error=False, data=data)
