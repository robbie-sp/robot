import pytest

from core.inbox import BareTaskNumber
from core.work.sessions.app import BaseOutcome


@pytest.mark.parametrize(
    ("field", "extra"),
    [
        ("summary", {}),
        ("question", {"status": "needs_input"}),
        ("error", {"status": "failed"}),
    ],
)
def test_a_bare_task_number_fails_the_outcome(field, extra):
    data = {"status": "done", "summary": "ok", "question": "q", "error": "e"}
    data = {**data, **extra, field: "Finished Task 4"}
    outcome = BaseOutcome.model_validate(data)
    with pytest.raises(BareTaskNumber, match=field):
        outcome.check_task_names()


def test_a_named_task_passes():
    outcome = BaseOutcome.model_validate(
        {"status": "done", "summary": "Finished Plan it (#4)"}
    )
    outcome.check_task_names()
