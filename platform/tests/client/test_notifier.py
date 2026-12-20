import asyncio

from core.history import FactContext
from core.inbox import NoteRaiseRequested, NoteResponse
from core.notifier import Notifier

MANAGER = FactContext(principal="manager:development", app="development")


class FakeSocket:
    def __init__(self, *, fail=False):
        self.fail = fail
        self.sent = asyncio.Queue()

    async def send_json(self, data):
        if self.fail:
            msg = "closed"
            raise RuntimeError(msg)
        self.sent.put_nowait(data)


def raise_note(core):
    with core.services.transaction() as db:
        core.services.router.submit(
            db,
            NoteRaiseRequested(
                kind="info",
                title="t",
                body_md="b",
                responses=[NoteResponse(id="ack", label="Ack")],
            ),
            MANAGER,
        )


async def test_notifier_broadcasts_only_new_facts(core):
    raise_note(core)  # before the notifier exists: never broadcast
    notifier = Notifier(core.services.engine, core.services.bus)
    socket = FakeSocket()
    notifier.connect(socket)
    task = asyncio.create_task(notifier.run())
    try:
        await asyncio.sleep(0)
        raise_note(core)
        messages = [await asyncio.wait_for(socket.sent.get(), 5) for _ in range(4)]
    finally:
        task.cancel()
    assert [m["fact_type"] for m in messages] == [
        "NoteRaiseRequested",
        "RequestAllowed",
        "NoteRaised",
        "RequestDone",
    ]
    assert messages[2]["note_id"] == messages[0]["fact_id"]
    assert messages[0]["note_id"] is None


async def test_notifier_drops_a_socket_that_fails(core):
    notifier = Notifier(core.services.engine, core.services.bus)
    broken, healthy = FakeSocket(fail=True), FakeSocket()
    notifier.connect(broken)
    notifier.connect(healthy)
    task = asyncio.create_task(notifier.run())
    try:
        await asyncio.sleep(0)
        raise_note(core)
        for _ in range(2):  # the second broadcast starts after the first dropped
            await asyncio.wait_for(healthy.sent.get(), 5)
    finally:
        task.cancel()
    assert notifier.connections == [healthy]


async def test_notifier_broadcasts_health(core):
    notifier = Notifier(core.services.engine, core.services.bus)
    socket = FakeSocket()
    notifier.connect(socket)

    await notifier.broadcast_health()

    assert socket.sent.get_nowait() == {"type": "health"}


async def test_a_stopped_subscriber_broadcasts_health(core, monkeypatch):
    def boom(_db, _fact):
        msg = "boom"
        raise RuntimeError(msg)

    manager = core.subscribers.subscribers[0]
    monkeypatch.setattr(manager, "handle", boom)
    raise_note(core)
    socket = FakeSocket()
    core.notifier.connect(socket)
    task = asyncio.create_task(core.notifier.run())
    messages = []
    try:
        await asyncio.sleep(0)
        await asyncio.to_thread(core.subscribers.catch_up_all)
        while {"type": "health"} not in messages:
            messages.append(await asyncio.wait_for(socket.sent.get(), 5))
    finally:
        task.cancel()
    assert manager.name in core.subscribers.stopped
