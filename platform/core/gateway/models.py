from typing import TYPE_CHECKING

from core.gateway.facts import ModelUsed
from core.history import FactRow, register_projector
from core.work.sessions.models import SessionRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _model_used(db: Session, _row: FactRow, payload: ModelUsed) -> None:
    session = db.get_one(SessionRow, payload.session_id)
    session.model_calls += 1
    session.model_tokens += (
        payload.input_tokens
        + payload.output_tokens
        + payload.cache_read_tokens
        + payload.cache_write_tokens
    )
    if payload.cost_usd is not None:
        session.model_cost_usd += payload.cost_usd


register_projector(ModelUsed, _model_used)
