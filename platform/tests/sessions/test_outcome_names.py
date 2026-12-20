import pytest
from pydantic import ValidationError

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
    with pytest.raises(ValidationError, match=field):
        BaseOutcome.model_validate(data)


def test_a_named_task_passes():
    outcome = BaseOutcome.model_validate(
        {"status": "done", "summary": "Finished Plan it (#4)"}
    )
    assert outcome.summary == "Finished Plan it (#4)"
