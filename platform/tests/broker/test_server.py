import asyncio
import contextlib
import stat

import pytest

from core.broker import Broker, BrokerClient, BrokerError


async def in_thread(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)


async def test_initialize_list_and_call(env):
    broker = Broker(env.services)
    path = await broker.open(env.session.session_id)
    try:
        with BrokerClient(str(path)) as client:
            init = await in_thread(client.request, "initialize")
            assert init["serverInfo"]["name"] == "robot-core-broker"
            tools = await in_thread(client.list_tools)
            assert {t["name"] for t in tools} == {
                "read_history",
                "publish_domain_request",
                "create_task",
                "stage_deliverable",
                "sweep",
            }
            data = await in_thread(
                client.call,
                "create_task",
                type="build",
                title="T",
                project_id=env.session.project_id,
            )
            assert "task_id" in data
    finally:
        await broker.close(env.session.session_id)


async def test_errors_keep_the_connection_usable(env):
    broker = Broker(env.services)
    path = await broker.open(env.session.session_id)
    try:
        with BrokerClient(str(path)) as client:
            reply = await in_thread(client.send_line, b"{not json")
            assert reply["error"]["code"] == -32700
            reply = await in_thread(
                client.send_line, b'{"jsonrpc":"2.0","id":1,"method":"x"}'
            )
            assert reply["error"]["code"] == -32601
            with pytest.raises(BrokerError, match="unknown Tool"):
                await in_thread(client.call, "nope")
            with pytest.raises(BrokerError, match="invalid arguments"):
                await in_thread(client.call, "create_task")
            assert await in_thread(client.call, "read_history")
    finally:
        await broker.close(env.session.session_id)


async def test_modes_and_close(env):
    broker = Broker(env.services)
    path = await broker.open(env.session.session_id)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    await broker.close(env.session.session_id)
    assert not path.exists()
    with pytest.raises(OSError, match=r"."):
        BrokerClient(str(path))


async def test_each_socket_is_its_own_identity(env):
    broker = Broker(env.services)
    first = await broker.open(env.session.session_id)
    second = await broker.open(env.other.session_id)
    try:
        with BrokerClient(str(first)) as one, BrokerClient(str(second)) as two:
            await in_thread(one.call, "publish_domain_request", need="a")
            await in_thread(two.call, "publish_domain_request", need="b")
    finally:
        await broker.close(env.session.session_id)
        await broker.close(env.other.session_id)
    rows = env.session_rows("DomainRequestPublishRequested")
    assert {(r.step_id, r.payload["need"]) for r in rows} == {
        (env.session.step_id, "a"),
        (env.other.step_id, "b"),
    }


async def test_overlong_line_is_refused_and_broker_keeps_serving(env):
    broker = Broker(env.services)
    path = await broker.open(env.session.session_id)
    try:
        client = BrokerClient(str(path))
        with contextlib.suppress(OSError, BrokerError):
            await in_thread(client.send_line, b"x" * (2 * 1024 * 1024))
        client.close()
        with BrokerClient(str(path)) as again:
            assert await in_thread(again.call, "read_history")
    finally:
        await broker.close(env.session.session_id)


def test_stale_sockets_are_removed_at_start(env):
    directory = env.services.config.runtime_dir / "broker"
    directory.mkdir(exist_ok=True)
    (directory / "99.sock").write_text("")
    Broker(env.services)
    assert not (directory / "99.sock").exists()
