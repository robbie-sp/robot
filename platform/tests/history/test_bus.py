import asyncio

from core.history import Bus


async def test_bus_wait_does_not_miss_wake():
    b = Bus()
    g = b.generation
    b.wake()
    assert await asyncio.wait_for(b.wait(g), 1) > g


async def test_bus_wait_blocks_until_wake():
    b = Bus()
    waiter = asyncio.create_task(b.wait(b.generation))
    await asyncio.sleep(0)
    assert not waiter.done()
    b.wake()
    assert await asyncio.wait_for(waiter, 1) == 1


async def test_bus_wake_from_another_thread():
    b = Bus()
    waiter = asyncio.create_task(b.wait(b.generation))
    await asyncio.sleep(0)
    await asyncio.to_thread(b.wake)
    assert await asyncio.wait_for(waiter, 1) == 1
