from typing import Literal

from pydantic import JsonValue  # noqa: TC002

from core.history import FactPayload
from core.policy import TrustLevel  # noqa: TC001
from core.route import Request


class DomainRequestPublishRequested(Request):
    """A Session publishes a domain request: a need, in the domain's own terms."""

    need: str
    content: dict[str, JsonValue]


class DomainRequestPublished(FactPayload):
    """A domain request was recorded; apps answering it come later."""

    need: str
    content: dict[str, JsonValue]


class DeliverableStageRequested(Request):
    """A Session stages a Deliverable at one of its app's gates."""

    kind: str
    title: str
    body: str
    gate_name: str

    def gate(self) -> str:
        """Return the gate; the Request is held there like any gated Request."""
        return self.gate_name


class DeliverableStaged(FactPayload):
    """A Deliverable was staged; its body is the file at `artifact_path`."""

    kind: str
    title: str
    gate: str
    artifact_path: str


class ToolCalled(FactPayload):
    """A Session called a broker Tool; `detail` says why it was denied or failed."""

    tool: str
    outcome: Literal["ok", "denied", "error"]
    detail: str | None
    session_id: int


class SessionTrustLowered(FactPayload):
    """A Session read an item less trusted than anything it had read before."""

    session_id: int
    level: TrustLevel
    previous: TrustLevel
    item_id: int
