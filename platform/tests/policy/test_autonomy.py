import pytest
from sqlalchemy import select

from core.db import transaction
from core.policy import (
    AutonomyRow,
    Policy,
    PolicyRefused,
    ScopeDenied,
    level,
    seed,
    set_level,
)


def test_seed_inserts_missing_only(engine):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        row = db.execute(select(AutonomyRow)).scalar_one()
        row.level = "act_silently"
        seed(
            db,
            "development",
            {"merge_pr": "always_ask", "accept_task_plan": "always_ask"},
        )
        assert level(db, "development", "merge_pr") == "act_silently"
        assert level(db, "development", "accept_task_plan") == "always_ask"


def test_platform_gate_pinned(engine):
    with transaction(engine) as db:
        seed(db, "development", {"merge_platform_pr": "act_silently"})
        assert level(db, "development", "merge_platform_pr") == "always_ask"
        with pytest.raises(PolicyRefused):
            set_level(db, "development", "merge_platform_pr", "act_silently")
        set_level(db, "development", "merge_platform_pr", "always_ask")


def test_floor_without_verification_set(engine):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        with pytest.raises(PolicyRefused):
            set_level(db, "development", "merge_pr", "act_and_report")
        assert level(db, "development", "merge_pr") == "always_ask"


def test_levels_above_floor_are_allowed_with_a_verification_set(engine, monkeypatch):
    monkeypatch.setattr("core.policy.autonomy.has_verification_set", lambda *_: True)
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        set_level(db, "development", "merge_pr", "act_and_report")
        assert level(db, "development", "merge_pr") == "act_and_report"


def test_decide(engine):
    policy = Policy()
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        held = policy.decide(
            db, "manager:development", "development", "PrMergeRequested", "merge_pr"
        )
        assert (held.outcome, held.level) == ("hold", "always_ask")
        ungated = policy.decide(
            db, "manager:development", "development", "NoteClearRequested", None
        )
        assert (ungated.outcome, ungated.level) == ("allow", None)
        owner = policy.decide(
            db, "owner", "development", "TaskAbandonRequested", "merge_pr"
        )
        assert owner.outcome == "allow"
        with pytest.raises(ScopeDenied):
            policy.decide(db, "owner", "development", "NoteClearRequested", None)


def test_seed_clamps_defaults_above_the_floor(engine):
    """A manifest cannot seed a gate above always_ask without a verification set."""
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "act_silently"})
        assert level(db, "development", "merge_pr") == "always_ask"


def test_seed_keeps_defaults_with_a_verification_set(engine, monkeypatch):
    monkeypatch.setattr("core.policy.autonomy.has_verification_set", lambda *_: True)
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "act_and_report"})
        assert level(db, "development", "merge_pr") == "act_and_report"
