from dataclasses import dataclass
from typing import TYPE_CHECKING

from core.history import FactContext
from core.work.sessions.models import SessionRow
from core.work.steps.models import StepRow

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


@dataclass(frozen=True)
class BrokerSession:
    """Who is calling: a Session, read from its rows when its socket is opened.

    A Session never states any of this; it is the identity of the connection.
    """

    session_id: int
    app: str
    step_id: int
    task_id: int | None
    project_id: int | None

    @property
    def principal(self) -> str:
        """The principal Policy decides this Session's Requests for."""
        return f"session:{self.app}"

    def context(self) -> FactContext:
        """Return the context of a Fact this Session causes."""
        return FactContext(
            principal=self.principal,
            app=self.app,
            project_id=self.project_id,
            task_id=self.task_id,
            step_id=self.step_id,
        )


def load_session(db: Session, session_id: int) -> BrokerSession:
    """Load the Session's identity from its Session and Step rows."""
    session = db.get_one(SessionRow, session_id)
    step = db.get_one(StepRow, session.step_id)
    return BrokerSession(
        session_id=session_id,
        app=step.app,
        step_id=step.id,
        task_id=step.task_id,
        project_id=step.project_id,
    )
