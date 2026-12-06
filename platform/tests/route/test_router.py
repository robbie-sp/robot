import pytest
from sqlalchemy import select
from work_support import seed_levels

from core.db import transaction
from core.history import FactContext, FactPayload, FactRow, append, ctx_of, payload_of
from core.policy import SCOPE, ScopeDenied, seed, seed_thresholds
from core.route import (
    Request,
    RequestAllowed,
    RequestHeld,
    RequestNotHeld,
    RequestRow,
    RequestWithdrawRequested,
    register_route,
    set_note,
)

MANAGER = FactContext(principal="manager:development", app="development")
OWNER = FactContext(principal="owner", app="development")


class PlainRequested(Request):
    pass


class GatedRequested(Request):
    def gate(self):
        return "merge_pr"


class UnscopedRequested(Request):
    pass


class PlainDone(FactPayload):
    pass


CALLS: list[Request] = []


def handle(db, row, request):
    CALLS.append(request)
    append(db, PlainDone(), ctx_of(row, "core:test", request_id=row.id))


@pytest.fixture(autouse=True)
def _scope(monkeypatch, router):
    CALLS.clear()
    monkeypatch.setitem(SCOPE, "PlainRequested", frozenset({"owner", "manager:*"}))
    monkeypatch.setitem(SCOPE, "GatedRequested", frozenset({"owner", "manager:*"}))
    router.register(PlainRequested, handle)
    router.register(GatedRequested, handle)


def fact_types(db):
    return list(db.scalars(select(FactRow.type).order_by(FactRow.id)))


def state_of(db, request_id):
    return db.get_one(RequestRow, request_id).state


def test_out_of_scope_raises_and_logs_nothing(engine, router):
    with transaction(engine) as db:
        with pytest.raises(ScopeDenied):
            router.submit(db, PlainRequested(), FactContext(principal="core:work"))
        assert fact_types(db) == []


def test_ungated_request_allowed_and_dispatched(engine, router):
    with transaction(engine) as db:
        assert router.submit(db, PlainRequested(), MANAGER) == "allowed"
        assert fact_types(db) == [
            "PlainRequested",
            "RequestAllowed",
            "PlainDone",
            "RequestDone",
        ]
        done = db.scalars(select(FactRow).where(FactRow.type == "RequestDone")).one()
        assert (done.principal, done.request_id) == ("core:route", 1)
        row = db.get_one(RequestRow, 1)
        assert (row.state, row.type, row.principal, row.gate) == (
            "done",
            "PlainRequested",
            "manager:development",
            None,
        )
    assert len(CALLS) == 1


def test_gated_always_ask_held(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        assert router.submit(db, GatedRequested(), MANAGER) == "held"
        assert fact_types(db) == ["GatedRequested", "RequestHeld"]
        assert state_of(db, 1) == "held"
        assert db.get_one(RequestRow, 1).gate == "merge_pr"
    assert CALLS == []


def test_owner_never_held(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        assert router.submit(db, GatedRequested(), OWNER) == "allowed"
        assert state_of(db, 1) == "done"


def test_approve_dispatches_once(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        router.submit(db, GatedRequested(), MANAGER)
        router.approve(db, 1)
        assert len(CALLS) == 1
        assert state_of(db, 1) == "done"
        assert fact_types(db) == [
            "GatedRequested",
            "RequestHeld",
            "RequestApproved",
            "PlainDone",
            "RequestDone",
        ]
        with pytest.raises(RequestNotHeld):
            router.approve(db, 1)
    assert len(CALLS) == 1


def test_decline_and_withdraw_require_held(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        router.submit(db, GatedRequested(), MANAGER)
        router.submit(db, GatedRequested(), MANAGER)
        router.decline(db, 1, "no", "not now")
        router.withdraw(db, 3, "changed my mind")
        assert state_of(db, 1) == "declined"
        assert state_of(db, 3) == "withdrawn"
        with pytest.raises(RequestNotHeld):
            router.decline(db, 1, "no", None)
        with pytest.raises(RequestNotHeld):
            router.withdraw(db, 3, "again")
        router.submit(db, PlainRequested(), MANAGER)
        plain_id = db.scalars(
            select(RequestRow.id).where(RequestRow.type == "PlainRequested")
        ).one()
        with pytest.raises(RequestNotHeld):
            router.approve(db, plain_id)
    assert [PlainRequested()] == CALLS


def test_act_and_report_allowed_with_level(engine, router):
    with transaction(engine) as db:
        seed_levels(db, "development", {"merge_pr": "act_and_report"})
        assert router.submit(db, GatedRequested(), MANAGER) == "allowed"
        allowed = db.scalars(
            select(FactRow).where(FactRow.type == "RequestAllowed")
        ).one()
        payload = RequestAllowed.model_validate(allowed.payload)
        assert (payload.gate, payload.level) == ("merge_pr", "act_and_report")
        assert allowed.request_id == 1


def test_handler_failure_propagates_and_rolls_back(engine, router):
    class BoomRequested(Request):
        pass

    def boom(db, row, request):
        raise RuntimeError

    SCOPE["BoomRequested"] = frozenset({"owner"})
    try:
        router.register(BoomRequested, boom)
        with pytest.raises(RuntimeError), transaction(engine) as db:
            router.submit(db, BoomRequested(), OWNER)
    finally:
        del SCOPE["BoomRequested"]
    with transaction(engine) as db:
        assert fact_types(db) == []


def test_duplicate_handler_raises(router):
    with pytest.raises(ValueError, match="duplicate"):
        router.register(PlainRequested, handle)


def test_unregistered_type_logs_nothing(engine, router):
    class OrphanRequested(Request):
        pass

    SCOPE["OrphanRequested"] = frozenset({"owner"})
    try:
        with transaction(engine) as db:
            with pytest.raises(KeyError):
                router.submit(db, OrphanRequested(), OWNER)
            assert fact_types(db) == []
    finally:
        del SCOPE["OrphanRequested"]


def test_assert_complete_lists_missing(router):
    with pytest.raises(ValueError, match="NoteRaiseRequested"):
        router.assert_complete()


def test_assert_complete_both_directions(router, monkeypatch):
    for request_type in set(SCOPE) - {"PlainRequested", "GatedRequested"}:
        monkeypatch.delitem(SCOPE, request_type)
    router.assert_complete()
    monkeypatch.setitem(SCOPE, "MissingRequested", frozenset({"owner"}))
    with pytest.raises(ValueError, match="without a handler: MissingRequested"):
        router.assert_complete()
    monkeypatch.delitem(SCOPE, "MissingRequested")
    router.register(UnscopedRequested, handle)
    with pytest.raises(ValueError, match="without a scope: UnscopedRequested"):
        router.assert_complete()


def test_withdraw_request_withdraws_held_request(engine, router):
    register_route(router)
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        router.submit(db, GatedRequested(), MANAGER)
        router.submit(
            db, RequestWithdrawRequested(request_id=1, reason="superseded"), MANAGER
        )
        assert state_of(db, 1) == "withdrawn"
        assert state_of(db, 3) == "done"
        assert fact_types(db) == [
            "GatedRequested",
            "RequestHeld",
            "RequestWithdrawRequested",
            "RequestAllowed",
            "RequestWithdrawn",
            "RequestDone",
        ]


def test_set_note_records_note(engine, router):
    with transaction(engine) as db:
        seed(db, "development", {"merge_pr": "always_ask"})
        router.submit(db, GatedRequested(), MANAGER)
        set_note(db, 1, 42)
        assert db.get_one(RequestRow, 1).note_id == 42


class ChosenGateRequested(Request):
    platform: bool

    def gate(self):
        return "merge_platform_pr" if self.platform else "merge_pr"


def test_validator_normalises_before_policy_decides(engine, router, monkeypatch):
    monkeypatch.setitem(SCOPE, "ChosenGateRequested", frozenset({"manager:*"}))
    seen = []

    def validate(db, request):
        seen.append(fact_types(db))
        return request.model_copy(update={"platform": True})

    router.register(ChosenGateRequested, handle, validate=validate)
    with transaction(engine) as db:
        seed_levels(
            db,
            "development",
            {"merge_pr": "act_silently", "merge_platform_pr": "always_ask"},
        )
        assert router.submit(db, ChosenGateRequested(platform=False), MANAGER) == (
            "held"
        )
        assert seen == [[]]
        assert db.get_one(RequestRow, 1).gate == "merge_platform_pr"
        assert payload_of(db.get_one(FactRow, 1)) == ChosenGateRequested(platform=True)


def test_validator_rejection_logs_nothing(engine, router, monkeypatch):
    monkeypatch.setitem(SCOPE, "ChosenGateRequested", frozenset({"manager:*"}))

    def validate(db, request):
        msg = "lies about its gate"
        raise ValueError(msg)

    router.register(ChosenGateRequested, handle, validate=validate)
    with transaction(engine) as db:
        with pytest.raises(ValueError, match="lies"):
            router.submit(db, ChosenGateRequested(platform=False), MANAGER)
        assert fact_types(db) == []
    assert CALLS == []


class TrustedRequested(Request):
    pass


def test_low_trust_without_a_gate_is_held_for_trust(engine, router, monkeypatch):
    monkeypatch.setitem(SCOPE, "TrustedRequested", frozenset({"session:*"}))
    router.register(TrustedRequested, handle)
    session = FactContext(principal="session:development", app="development")
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {})

        outcome = router.submit(db, TrustedRequested(source_trust="unknown"), session)

        assert outcome == "held"
        assert fact_types(db) == ["TrustedRequested", "RequestHeld"]
        held = payload_of(db.get_one(FactRow, 2))
        assert isinstance(held, RequestHeld)
        assert (held.gate, held.below_trust) == (None, True)
        assert state_of(db, 1) == "held"
        router.approve(db, 1)
        assert state_of(db, 1) == "done"
    assert len(CALLS) == 1


def test_declining_a_trust_hold_records_it(engine, router, monkeypatch):
    monkeypatch.setitem(SCOPE, "TrustedRequested", frozenset({"session:*"}))
    router.register(TrustedRequested, handle)
    session = FactContext(principal="session:development", app="development")
    with transaction(engine) as db:
        router.submit(db, TrustedRequested(source_trust="trusted"), session)
        router.decline(db, 1, "decline", None)
        assert state_of(db, 1) == "declined"
    assert CALLS == []


def test_trust_at_the_threshold_is_not_held(engine, router, monkeypatch):
    monkeypatch.setitem(SCOPE, "TrustedRequested", frozenset({"session:*"}))
    router.register(TrustedRequested, handle)
    session = FactContext(principal="session:development", app="development")
    with transaction(engine) as db:
        seed_thresholds(db, "development", "trusted", {})
        assert (
            router.submit(db, TrustedRequested(source_trust="trusted"), session)
            == "allowed"
        )


def test_old_held_fact_without_below_trust_loads():
    held = RequestHeld.model_validate({"request_id": 1, "gate": "merge_pr"})

    assert held.below_trust is False
