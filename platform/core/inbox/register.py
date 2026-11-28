from typing import TYPE_CHECKING

from core.inbox.handlers import clear, make_answer_handler, make_raise_handler
from core.inbox.notes import (
    NoteAnswerRequested,
    NoteClearRequested,
    NoteRaiseRequested,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp
    from core.route import Router


def register(
    router: Router,
    apps: Mapping[str, InstalledApp],
    front_door: str,
    project_is_active: Callable[[Session, int], bool],
) -> None:
    """Register the inbox's handlers: raise, answer and clear a Note."""
    router.register(
        NoteRaiseRequested, make_raise_handler(apps, front_door, project_is_active)
    )
    router.register(NoteAnswerRequested, make_answer_handler(router))
    router.register(NoteClearRequested, clear)
