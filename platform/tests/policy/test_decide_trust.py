import pytest

from core.db import transaction
from core.policy import Policy, seed, seed_thresholds
from core.route import Request
from core.work import TaskCreateRequested

SESSION = "session:development"


def decide(db, *, source_trust, gate=None, task_type=None, principal=SESSION):
    return Policy().decide(
        db,
        principal,
        "development",
        "TaskCreateRequested",
        gate,
        source_trust=source_trust,
        task_type=task_type,
    )


def test_below_the_threshold_holds_for_trust_alone(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {})

        decision = decide(db, source_trust="unknown")

        assert (decision.outcome, decision.level, decision.below_trust) == (
            "hold",
            None,
            True,
        )


@pytest.mark.parametrize("source_trust", ["trusted", "internal"])
def test_at_or_above_the_threshold_allows(engine, source_trust):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {})

        decision = decide(db, source_trust=source_trust)

        assert (decision.outcome, decision.below_trust) == ("allow", False)


def test_no_source_trust_is_never_held(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "internal", {})

        assert decide(db, source_trust=None).outcome == "allow"


@pytest.mark.parametrize(
    ("source_trust", "outcome"), [(None, "allow"), ("unknown", "hold")]
)
def test_an_approval_passes_the_gate_but_not_a_hold_for_trust(
    engine, source_trust, outcome
):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})

        decision = Policy().decide(
            db,
            "manager:development",
            "development",
            "PrMergeRequested",
            "merge_pr",
            source_trust=source_trust,
            approved=True,
        )

        assert (decision.outcome, decision.level) == (outcome, "always_ask")


def test_default_threshold_is_internal(engine):
    with transaction(engine) as db:
        assert decide(db, source_trust="trusted").outcome == "hold"


def test_the_owner_is_never_held_for_trust(engine):
    with transaction(engine) as db:
        assert decide(db, source_trust="unknown", principal="owner").outcome == "allow"


def test_task_type_threshold_overrides_the_app(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {"chore": "unknown"})

        assert decide(db, source_trust="unknown", task_type="chore").outcome == "allow"
        assert decide(db, source_trust="unknown", task_type="build").outcome == "hold"


def test_gate_at_always_ask_holds_without_trust_flag(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "unknown", {})
        seed(db, "development", {"merge_pr": "always_ask"})

        decision = decide(db, source_trust="internal", gate="merge_pr")

        assert (decision.outcome, decision.level, decision.below_trust) == (
            "hold",
            "always_ask",
            False,
        )


def test_gate_and_trust_together_are_one_hold(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {})
        seed(db, "development", {"merge_pr": "always_ask"})

        decision = decide(db, source_trust="unknown", gate="merge_pr")

        assert (decision.outcome, decision.below_trust) == ("hold", True)


def test_a_task_create_names_its_type_for_the_threshold():
    request = TaskCreateRequested(
        project_id=None, task_type="chore", title="t", description="d"
    )

    assert request.reaction_task_type() == "chore"
    assert Request().reaction_task_type() is None
