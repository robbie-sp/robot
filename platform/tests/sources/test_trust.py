from core.db import transaction
from core.sources import OriginatorRow, seed_owner, trust_level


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
