from core.broker import SessionTrustLowered
from core.broker.trust import note_read, session_trust


def level(env, session):
    with env.services.transaction() as db:
        return session_trust(db, session.session_id)


def note(env, session, item, lvl):
    with env.services.transaction() as db:
        note_read(db, session, item, lvl)


def test_never_lowered_is_internal(env):
    assert level(env, env.session) == "internal"


def test_levels_fall_and_never_rise(env):
    note(env, env.session, 1, "trusted")
    assert level(env, env.session) == "trusted"
    note(env, env.session, 2, "unknown")
    assert level(env, env.session) == "unknown"
    note(env, env.session, 3, "trusted")
    note(env, env.session, 4, "internal")
    assert level(env, env.session) == "unknown"
    lowered = env.facts("SessionTrustLowered")
    assert lowered == [
        SessionTrustLowered(
            session_id=env.session.session_id,
            level="trusted",
            previous="internal",
            item_id=1,
        ),
        SessionTrustLowered(
            session_id=env.session.session_id,
            level="unknown",
            previous="trusted",
            item_id=2,
        ),
    ]


def test_same_item_twice_and_internal_append_once_or_not_at_all(env):
    note(env, env.session, 1, "internal")
    note(env, env.session, 2, "unknown")
    note(env, env.session, 2, "unknown")
    assert len(env.facts("SessionTrustLowered")) == 1


def test_sessions_are_independent(env):
    note(env, env.session, 1, "unknown")
    assert level(env, env.other) == "internal"


def test_level_is_read_back_from_facts_alone(env):
    note(env, env.session, 1, "trusted")
    with env.services.transaction() as db:
        assert session_trust(db, env.session.session_id) == "trusted"
