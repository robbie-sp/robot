from core.history import FactPayload


class Request(FactPayload, abstract=True):
    """Base of every Request Fact; a subclass behind a gate overrides `gate`."""

    def gate(self) -> str | None:
        """Return the gate this Request is held at, or None when it names none."""
        return None


class RequestWithdrawRequested(Request):
    """The Manager withdraws a held Request; Core's route handles it."""

    request_id: int
    reason: str
