import pytest

from core.policy import NOTE_CARRIED_REQUESTS, SCOPE, in_scope


def test_scope_has_every_request_type():
    assert len(SCOPE) == 33


def test_manager_wildcard_matches_any_manager():
    assert in_scope("manager:development", "NoteClearRequested")
    assert in_scope("manager:other", "NoteClearRequested")


def test_wildcard_does_not_match_owner_or_core():
    assert not in_scope("owner", "NoteClearRequested")
    assert not in_scope("core:sources", "NoteClearRequested")


def test_exact_principals():
    assert in_scope("owner", "CoreRestartRequested")
    assert not in_scope("manager:development", "CoreRestartRequested")
    assert in_scope("owner", "SubscriberSkipRequested")
    assert not in_scope("manager:development", "SubscriberSkipRequested")
    assert in_scope("core:sources", "SweepRequested")
    assert in_scope("session:development", "SweepRequested")
    assert not in_scope("core:work", "SweepRequested")
    assert in_scope("owner", "NoteRaiseRequested")
    assert in_scope("manager:development", "NoteRaiseRequested")


def test_only_managers_forward_notes():
    assert in_scope("manager:noticeboard", "NoteForwardRequested")
    assert not in_scope("owner", "NoteForwardRequested")


def test_manager_prefix_needs_the_colon():
    assert not in_scope("managerial", "NoteClearRequested")


def test_unknown_type_raises_key_error():
    with pytest.raises(KeyError):
        in_scope("owner", "NopeRequested")


def test_note_carried_requests_are_owner_scoped():
    assert all(in_scope("owner", t) for t in NOTE_CARRIED_REQUESTS)


def test_only_the_owner_revises_a_project():
    assert in_scope("owner", "ProjectRankRequested")
    assert not in_scope("manager:development", "ProjectRankRequested")
    assert in_scope("owner", "ProjectReviseRequested")
    assert not in_scope("manager:development", "ProjectReviseRequested")
