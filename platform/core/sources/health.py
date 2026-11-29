from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime


@dataclass
class SweepHealth:
    """How the sweeps have gone since Core started; kept in memory only.

    An ok sweep sets `last_ok_at` and keeps the last error. `failing_since` is
    the first failed sweep since the last ok one, or None while sweeps are ok.
    """

    last_ok_at: datetime | None = None
    last_error: str | None = None
    last_error_at: datetime | None = None
    failing_since: datetime | None = None

    def record(self, errors: Sequence[str], at: datetime) -> None:
        """Record a sweep at `at`: ok when `errors` is empty, else failed with them."""
        if errors:
            self.last_error = "; ".join(errors)
            self.last_error_at = at
            if self.failing_since is None:
                self.failing_since = at
        else:
            self.last_ok_at = at
            self.failing_since = None
