import pytest

from core.db import transaction
from core.history import FactContext, FactRow
from core.policy import OriginatorRow, ScopeDenied, seed_owner, trust_level
from core.sources import OriginatorTrustRequested, register

OWNER = FactContext(principal="owner")


def trust(login="friend"):
    return OriginatorTrustRequested(channel="github", originator=login, level="trusted")


@pytest.fixture(autouse=True)
def _registered(router, services):
    register(router, [], services)


def test_a_new_sender_becomes_trusted_for_verified_items_only(engine, router):
    with transaction(engine) as db:
        router.submit(db, trust(), OWNER)

        assert trust_level(db, "github", "friend", verified=True) == "trusted"
        assert trust_level(db, "github", "friend", verified=False) == "unknown"
        facts = db.query(FactRow).filter_by(type="OriginatorTrusted").all()
        assert [f.payload["level"] for f in facts] == ["trusted"]


@pytest.mark.parametrize("principal", ["session:development", "manager:development"])
def test_only_the_owner_may_trust(engine, router, principal):
    with transaction(engine) as db, pytest.raises(ScopeDenied):
        router.submit(db, trust(), FactContext(principal=principal, app="development"))


def test_core_may_not_trust(engine, router):
    with transaction(engine) as db, pytest.raises(ScopeDenied):
        router.submit(db, trust(), FactContext(principal="core:sources"))


def test_an_internal_sender_is_not_lowered(engine, router):
    with transaction(engine) as db:
        seed_owner(db, "robbie-sp")

        router.submit(db, trust("robbie-sp"), OWNER)

        listed = db.get(OriginatorRow, ("github", "robbie-sp"))
        assert listed is not None
        assert listed.trust_level == "internal"
        assert not db.query(FactRow).filter_by(type="OriginatorTrusted").all()


def test_a_trusted_sender_is_a_no_op(engine, router):
    with transaction(engine) as db:
        router.submit(db, trust(), OWNER)
        router.submit(db, trust(), OWNER)

        assert len(db.query(FactRow).filter_by(type="OriginatorTrusted").all()) == 1


def test_the_level_cannot_be_internal():
    with pytest.raises(ValueError, match="trusted"):
        OriginatorTrustRequested.model_validate(
            {"channel": "github", "originator": "x", "level": "internal"}
        )
