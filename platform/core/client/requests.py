from typing import Literal

from core.route import Request


class CoreRestartRequested(Request):
    """The owner asks Core to pull its checkout and restart.

    `now` updates at once; `when_idle` stops starting Steps and updates once no
    Session runs.
    """

    mode: Literal["now", "when_idle"] = "now"
