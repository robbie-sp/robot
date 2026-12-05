from core.history import FactPayload
from core.route import Request


class ModelUsageRecordRequested(Request):
    """The gateway asks to record what one model call of a Session used."""

    session_id: int
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    complete: bool


class ModelUsed(FactPayload):
    """One model call of a Session; `cost_usd` is None when the model has no price."""

    session_id: int
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None
    complete: bool
