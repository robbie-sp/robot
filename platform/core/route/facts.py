from core.history import FactPayload


class RequestAllowed(FactPayload):
    """Policy let a Request go ahead, at the level that decided it."""

    request_id: int
    gate: str | None
    level: str | None


class RequestHeld(FactPayload):
    """Policy held a Request at its gate."""

    request_id: int
    gate: str


class RequestApproved(FactPayload):
    """The owner approved a held Request."""

    request_id: int


class RequestDeclined(FactPayload):
    """The owner declined a held Request."""

    request_id: int
    response: str
    text: str | None


class RequestWithdrawn(FactPayload):
    """A held Request was withdrawn."""

    request_id: int
    reason: str


class RequestDone(FactPayload):
    """A Request's handler returned successfully."""

    request_id: int
