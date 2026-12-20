from typing import TYPE_CHECKING

from core.inbox.handlers import (
    clear,
    make_answer_handler,
    make_forward_handler,
    make_raise_handler,
)
from core.inbox.notes import (
    NoteAnswerRequested,
    NoteClearRequested,
    NoteForwardRequested,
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
    noteable_project_app: Callable[[Session, int], str | None],
) -> None:
    """Register the inbox's handlers: raise, answer, clear and forward a Note.

    `noteable_project_app` names the app of an active or done Project, or None.
    """
    router.register(
        NoteRaiseRequested, make_raise_handler(apps, front_door, noteable_project_app)
    )
    router.register(NoteAnswerRequested, make_answer_handler(router))
    router.register(NoteClearRequested, clear)
    router.register(NoteForwardRequested, make_forward_handler(apps))
