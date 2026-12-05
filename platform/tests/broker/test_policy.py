import pytest

from core.policy import SCOPE, in_scope, may_read_history


@pytest.mark.parametrize(
    "request_type",
    [
        "TaskCreateRequested",
        "DomainRequestPublishRequested",
        "DeliverableStageRequested",
    ],
)
def test_a_session_may_make_its_three_requests(request_type):
    assert in_scope("session:development", request_type)
    assert in_scope("session:anything", request_type)


@pytest.mark.parametrize(
    "request_type",
    [
        "NoteRaiseRequested",
        "PrMergeRequested",
        "TaskAbandonRequested",
        "StepStartRequested",
        "CoreRestartRequested",
    ],
)
def test_a_session_may_make_nothing_else(request_type):
    assert not in_scope("session:development", request_type)


def test_a_session_is_not_a_manager():
    assert not in_scope("session:manager", "NoteClearRequested")
    assert not in_scope("sessions:development", "TaskCreateRequested")


def test_scope_and_handlers_are_complete(core):
    core.services.router.assert_complete()
    assert "DeliverableStageRequested" in SCOPE


def test_history_read_scope():
    assert may_read_history("session:development", "development", "development")
    assert may_read_history("session:development", "development", None)
    assert not may_read_history("session:development", "development", "echo")
    assert not may_read_history("owner", "development", "development")
    assert not may_read_history("manager:development", "development", None)


def test_the_owner_may_create_a_task_and_an_unknown_principal_may_not():
    assert in_scope("owner", "TaskCreateRequested")
    assert in_scope("manager:development", "TaskCreateRequested")
    assert in_scope("core:scheduler", "TaskCreateRequested")
    assert not in_scope("stranger", "TaskCreateRequested")
