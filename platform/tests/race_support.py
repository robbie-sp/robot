"""Makes a read-then-write race deterministic.

An `Interloper` wraps a read a path makes before its first write. The first
time that read runs, the Interloper tries one write on a second connection that
does not wait for the lock: it lands now or never. Where the path took the write
lock before its check, the write cannot land; where it did not, it lands and the
check is stale. As PR 80's `ReadsTwice` does for subscribers.
"""

from contextlib import suppress
from functools import wraps

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError


class Interloper:
    def __init__(self, engine):
        with engine.begin() as conn:
            conn.execute(text("create table if not exists race_probe (a int)"))
        self._engine = create_engine(engine.url, connect_args={"timeout": 0})
        self.landed: bool | None = None

    def reset(self):
        """Forget an earlier try, so the next read tries again."""
        self.landed = None

    def try_write(self):
        """Try one write, once; set `landed` to whether it got in."""
        if self.landed is not None:
            return
        self.landed = False
        with suppress(OperationalError), self._engine.begin() as conn:
            conn.execute(text("insert into race_probe values (1)"))
            self.landed = True

    def wrap(self, fn):
        """Return `fn` that first tries the write, on its first call."""

        @wraps(fn)
        def wrapper(*args, **kwargs):
            self.try_write()
            return fn(*args, **kwargs)

        return wrapper

    def dispose(self):
        self._engine.dispose()
