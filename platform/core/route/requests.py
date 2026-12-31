from core.history import FactPayload
from core.policy import TrustLevel  # noqa: TC001


class Request(FactPayload, abstract=True):
    """Base of every Request Fact; a subclass behind a gate overrides `gate`.

    `source_trust` is the lowest trust among the items the Session behind the
    Request read; the broker sets it, and None means no Session read behind it.
    """

    source_trust: TrustLevel | None = None

    def gate(self) -> str | None:
        """Return the gate this Request is held at, or None when it names none."""
        return None

    def approved_request_id(self) -> int | None:
        """Return the earlier Request whose approval covers this one, or None.

        Only what Core's own validator derived may answer it.
        """
        return None

    def reaction_task_type(self) -> str | None:
        """Return the Task type whose trust threshold applies, or None for the app's."""
        return None


class RequestWithdrawRequested(Request):
    """The Manager withdraws a held Request; Core's route handles it."""

    request_id: int
    reason: str
