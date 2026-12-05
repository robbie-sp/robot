from core.db import transaction
from core.policy import (
    OriginatorRow,
    TrustLevel,
    TrustThresholdRow,
    lowest,
    meets,
    seed_owner,
    seed_thresholds,
    threshold,
    trust_level,
)


def test_trust_owner_internal_unknown_otherwise(engine):
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        assert trust_level(db, "github", "robbie-sp", verified=True) == "internal"
        assert trust_level(db, "github", "stranger", verified=True) == "unknown"


def test_trust_unverified_is_unknown_even_when_listed(engine):
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        assert trust_level(db, "github", "robbie-sp", verified=False) == "unknown"


def test_trust_listed_originator_keeps_its_level(engine):
    with transaction(engine) as db:
        db.add(
            OriginatorRow(channel="github", originator="friend", trust_level="trusted")
        )
        db.flush()

        assert trust_level(db, "github", "friend", verified=True) == "trusted"
        assert trust_level(db, "other", "friend", verified=True) == "unknown"


def test_seed_owner_keeps_existing_level(engine):
    with transaction(engine) as db:
        db.add(
            OriginatorRow(
                channel="github", originator="robbie-sp", trust_level="trusted"
            )
        )
        db.flush()

        seed_owner(db, "robbie-sp")

        assert trust_level(db, "github", "robbie-sp", verified=True) == "trusted"


def test_meets_orders_internal_above_trusted_above_unknown():
    levels: list[TrustLevel] = ["internal", "trusted", "unknown"]
    for i, level_ in enumerate(levels):
        for j, threshold_ in enumerate(levels):
            assert meets(level_, threshold_) == (i <= j)


def test_thresholds_default_to_internal(engine):
    with transaction(engine) as db:
        assert threshold(db, "nobody") == "internal"
        assert threshold(db, "nobody", "review") == "internal"


def test_seed_thresholds_inserts_app_and_task_type_rows(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "mail", "trusted", {"review": "internal"})

        assert threshold(db, "mail") == "trusted"
        assert threshold(db, "mail", "review") == "internal"
        assert threshold(db, "mail", "other") == "trusted"


def test_seed_thresholds_leaves_existing_rows_alone(engine):
    with transaction(engine) as db:
        seed_thresholds(db, "mail", "internal", {})
        db.get_one(TrustThresholdRow, ("mail", "")).level = "unknown"

        seed_thresholds(db, "mail", "trusted", {"review": "trusted"})

        assert threshold(db, "mail") == "unknown"
        assert threshold(db, "mail", "review") == "trusted"


def test_lowest_returns_the_less_trusted_in_every_pairing():
    order: list[TrustLevel] = ["unknown", "trusted", "internal"]
    for i, a in enumerate(order):
        for j, b in enumerate(order):
            assert lowest(a, b) == order[min(i, j)]
