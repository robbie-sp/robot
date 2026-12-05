import json
import logging

import httpx
import pytest
from gateway_support import MODEL, stream_events
from sqlalchemy import select

from core.gateway import ModelUsed
from core.gateway.server import MAX_BODY_BYTES
from core.history import FactRow, payload_of
from core.work import SessionRow

BODY = {"model": MODEL, "messages": [{"role": "user", "content": "hi"}]}


def facts(env):
    with env.services.transaction() as db:
        rows = db.scalars(select(FactRow).where(FactRow.type == "ModelUsed"))
        return [fact for row in rows if isinstance(fact := payload_of(row), ModelUsed)]


async def call(env, token, **kwargs):
    headers = {} if token is None else {"x-api-key": token}
    async with env.client() as client:
        return await client.post(
            "/v1/messages", json=BODY, headers=headers | kwargs.pop("headers", {})
        )


def test_tokens_are_unique_and_long(env):
    tokens = {env.gateway.issue(env.session_id) for _ in range(20)}
    assert len(tokens) == 20
    assert all(len(token) >= 43 for token in tokens)  # 32 bytes, base64


def test_unknown_and_revoked_tokens_look_up_as_none(env):
    first = env.gateway.issue(env.session_id)
    second = env.gateway.issue(env.session_id)
    assert env.gateway.lookup(first) == env.gateway.lookup(second) == env.session_id
    assert env.gateway.lookup("never-issued") is None
    assert env.gateway.lookup(None) is None
    env.gateway.revoke(env.session_id)
    assert env.gateway.lookup(first) is None
    assert env.gateway.lookup(second) is None


async def test_a_good_token_streams_the_providers_bytes_and_records(env):
    token = env.gateway.issue(env.session_id)
    response = await call(env, token)
    assert response.status_code == 200
    assert response.text == stream_events()
    (headers, body) = env.provider.received[0]
    assert headers["x-api-key"] == "sk-real-secret"
    assert token not in json.dumps(headers)
    assert json.loads(body) == BODY
    (fact,) = facts(env)
    assert isinstance(fact, ModelUsed)
    assert (fact.session_id, fact.model, fact.complete) == (env.session_id, MODEL, True)
    assert (fact.input_tokens, fact.output_tokens) == (100, 40)
    assert fact.cost_usd is not None
    with env.services.transaction() as db:
        session = db.get_one(SessionRow, env.session_id)
        assert (session.model_calls, session.model_tokens) == (1, 155)


async def test_the_provider_is_asked_for_an_uncompressed_reply(env):
    env.provider.mode = "gzip"
    response = await call(env, env.gateway.issue(env.session_id))
    assert response.text == stream_events()
    assert "content-encoding" not in response.headers
    assert env.provider.received[0][0]["accept-encoding"] == "identity"
    (fact,) = facts(env)
    assert (fact.input_tokens, fact.output_tokens) == (100, 40)


async def test_a_bearer_token_works_too(env):
    token = env.gateway.issue(env.session_id)
    async with env.client() as client:
        response = await client.post(
            "/v1/messages", json=BODY, headers={"authorization": f"Bearer {token}"}
        )
    assert response.status_code == 200


async def test_a_json_reply_is_recorded(env):
    env.provider.mode = "json"
    response = await call(env, env.gateway.issue(env.session_id))
    assert response.json()["model"] == MODEL
    (fact,) = facts(env)
    assert (fact.input_tokens, fact.output_tokens) == (7, 3)


async def test_a_bad_token_is_refused_before_anything_is_forwarded(env):
    revoked = env.gateway.issue(env.session_id)
    env.gateway.revoke(env.session_id)
    for token in (None, "wrong", revoked):
        response = await call(env, token)
        assert response.status_code == 401
        assert response.json()["type"] == "error"
    assert env.provider.received == []
    assert facts(env) == []


@pytest.mark.parametrize("status", [429, 500])
async def test_a_provider_error_passes_through_without_a_fact(env, status):
    env.provider.mode = "status"
    env.provider.status = status
    response = await call(env, env.gateway.issue(env.session_id))
    assert response.status_code == status
    assert response.json() == {"error": "no"}
    assert facts(env) == []


async def test_an_unreachable_provider_is_a_502(env):
    class Down(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            msg = "down"
            raise httpx.ConnectError(msg)

    env.gateway._transport = Down()
    response = await call(env, env.gateway.issue(env.session_id))
    assert response.status_code == 502
    assert facts(env) == []


async def test_a_stream_the_provider_cuts_is_recorded_incomplete(env):
    env.provider.mode = "cut"
    await call(env, env.gateway.issue(env.session_id))
    (fact,) = facts(env)
    assert fact.complete is False
    assert fact.input_tokens == 100


async def test_a_client_that_disconnects_midway_leaves_a_partial_record(env):
    env.gateway.issue(env.session_id)
    start, middle, *_ = stream_events().split("\n\n")

    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield (start + "\n\n").encode()
            yield (middle + "\n\n").encode()
            msg = "the rest is never read"
            raise AssertionError(msg)

    env.gateway._transport = httpx.MockTransport(
        lambda _request: httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=Chunks()
        )
    )
    response = await env.gateway._forward(
        env.session_id, json.dumps(BODY).encode(), {"x-api-key": "sk-real-secret"}
    )
    stream = response.body_iterator
    assert b"message_start" in await anext(stream)
    await anext(stream)
    await stream.aclose()
    (fact,) = facts(env)
    assert fact.complete is False
    assert fact.input_tokens == 100


async def test_a_missing_credential_is_a_503_and_the_key_is_nowhere(
    env, credential, caplog
):
    credential.write_text("")
    with caplog.at_level(logging.DEBUG):
        response = await call(env, env.gateway.issue(env.session_id))
    assert response.status_code == 503
    assert env.provider.received == []
    credential.unlink()
    response = await call(env, env.gateway.issue(env.session_id))
    assert response.status_code == 503
    assert "sk-real-secret" not in response.text + caplog.text


async def test_the_key_is_read_at_each_call(env, credential):
    token = env.gateway.issue(env.session_id)
    await call(env, token)
    credential.write_text("sk-rotated\n")
    await call(env, token)
    assert [h["x-api-key"] for h, _ in env.provider.received] == [
        "sk-real-secret",
        "sk-rotated",
    ]


async def test_a_recording_failure_is_logged_and_the_reply_is_unharmed(env, caplog):
    def broken(*_):
        msg = "boom"
        raise RuntimeError(msg)

    env.gateway._submit = broken
    with caplog.at_level(logging.ERROR):
        response = await call(env, env.gateway.issue(env.session_id))
    assert response.text == stream_events()
    assert "recording model usage" in caplog.text


async def test_a_body_over_the_limit_is_a_413(env):
    token = env.gateway.issue(env.session_id)
    async with env.client() as client:
        response = await client.post(
            "/v1/messages",
            content=b"x" * (MAX_BODY_BYTES + 1),
            headers={"x-api-key": token},
        )
    assert response.status_code == 413
    assert env.provider.received == []


async def test_a_session_cannot_name_another(env):
    token = env.gateway.issue(env.session_id)
    await call(env, token, headers={"x-session-id": "99999"})
    (fact,) = facts(env)
    assert fact.session_id == env.session_id
