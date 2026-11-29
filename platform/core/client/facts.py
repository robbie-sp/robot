from core.history import FactPayload


class CoreRestartFailed(FactPayload):
    """Updating Core's checkout for a restart failed; Core keeps running."""

    error: str
