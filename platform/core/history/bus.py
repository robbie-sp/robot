import asyncio
import threading


def _resolve(future: asyncio.Future[int], generation: int) -> None:
    if not future.done():
        future.set_result(generation)


class Bus:
    """Wakes waiters after a commit; a generation counter means wakes are never lost.

    `wake` may be called from any thread; `wait` is awaited on an event loop.
    """

    def __init__(self) -> None:
        self.generation = 0
        self._lock = threading.Lock()
        self._waiters: list[asyncio.Future[int]] = []

    def wake(self) -> None:
        """Advance the generation and release every waiter."""
        with self._lock:
            self.generation += 1
            generation = self.generation
            waiters, self._waiters = self._waiters, []
        for future in waiters:
            future.get_loop().call_soon_threadsafe(_resolve, future, generation)

    async def wait(self, after: int) -> int:
        """Return the generation once it is greater than `after`."""
        with self._lock:
            if self.generation > after:
                return self.generation
            future = asyncio.get_running_loop().create_future()
            self._waiters.append(future)
        return await future
