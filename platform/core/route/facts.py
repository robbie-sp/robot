from core.history import FactPayload


class RequestAllowed(FactPayload):
    """Policy let a Request go ahead: its gate's level did, or an approval.

    `approved_request_id` is the earlier Request whose approval by the owner covers
    this one; the level then did not decide.
    """

    request_id: int
    gate: str | None
    level: str | None
    approved_request_id: int | None = None


class RequestHeld(FactPayload):
    """Policy held a Request at its gate, or for trust, or both.

    `gate` is None when only trust held it; `below_trust` is False in old Facts.
    """

    request_id: int
    gate: str | None
    below_trust: bool = False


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
