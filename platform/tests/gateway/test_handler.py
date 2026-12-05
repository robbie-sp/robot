import pytest
from gateway_support import MODEL
from sqlalchemy import select

from core.gateway import (
    GATEWAY_PRINCIPAL,
    ModelUsageRecordRequested,
    ModelUsed,
)
from core.history import FactContext, FactRow, payload_of
from core.policy import ScopeDenied
from core.work import SessionRow

CALL = {
    "session_id": 0,
    "model": MODEL,
    "input_tokens": 1_000_000,
    "output_tokens": 0,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
    "complete": True,
}


def submit(env, principal=GATEWAY_PRINCIPAL, **fields):
    request = ModelUsageRecordRequested.model_validate(
        CALL | {"session_id": env.session_id} | fields
    )
    with env.services.transaction() as db:
        env.services.router.submit(
            db, request, FactContext(principal=principal, app="development")
        )


def used(env):
    with env.services.transaction() as db:
        rows = db.scalars(select(FactRow).where(FactRow.type == "ModelUsed"))
        return [fact for row in rows if isinstance(fact := payload_of(row), ModelUsed)]


def totals(env):
    with env.services.transaction() as db:
        s = db.get_one(SessionRow, env.session_id)
        return s.model_calls, s.model_tokens, s.model_cost_usd


def test_a_request_appends_model_used_and_raises_the_totals(env):
    submit(env)
    (fact,) = used(env)
    assert isinstance(fact, ModelUsed)
    assert fact.cost_usd == pytest.approx(3.0)
    assert totals(env) == (1, 1_000_000, pytest.approx(3.0))


def test_two_calls_add(env):
    submit(env)
    submit(env, output_tokens=500)
    assert totals(env) == (2, 2_000_500, pytest.approx(6.0075))


def test_an_unpriced_model_leaves_the_cost_alone(env):
    submit(env)
    submit(env, model="unknown-model")
    assert [f.cost_usd for f in used(env)] == [pytest.approx(3.0), None]
    assert totals(env) == (2, 2_000_000, pytest.approx(3.0))


@pytest.mark.parametrize("principal", ["session:development", "owner", "core:broker"])
def test_no_one_else_may_record_usage(env, principal):
    with pytest.raises(ScopeDenied):
        submit(env, principal)
    assert not used(env)
