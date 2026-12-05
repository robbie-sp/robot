import pytest
from triggers_support import MANAGER, OWNER, Ticker, fact_types, titles

from core.history import FactContext, FactRow
from core.policy import ScopeDenied
from core.registry import AppRow
from core.triggers.facts import (
    TriggerCreateRequested,
    TriggerFireRequested,
    TriggerRemoveRequested,
    TriggerUpdateRequested,
)
from core.triggers.handlers import TriggerDeniedError, TriggerInvalid
from core.triggers.models import TriggerRow
from core.triggers.spec import ScheduleSpec

CREATE = {"create_task": {"task_type": "chore", "title": "t", "description": "d"}}
REGISTRY = FactContext(principal="core:registry", app="ticker")


def spec(**fields):
    return TriggerCreateRequested.model_validate(
        {
            "app": "ticker",
            "spec": {"name": "mine", "kind": "on_request", "action": CREATE} | fields,
        }
    )


@pytest.fixture
def ticker(tmp_path):
    ticker = Ticker(tmp_path)
    yield ticker
    ticker.services.engine.dispose()


def created(ticker, db, request=None, ctx=OWNER):
    ticker.router.submit(db, request or spec(), ctx)
    return ticker.trigger(db, "mine")


def test_owner_creates_a_trigger_by_request(ticker):
    with ticker.services.transaction() as db:
        trigger = created(ticker, db)
        assert (trigger.origin, trigger.kind, trigger.next_fire_at) == (
            "request",
            "on_request",
            None,
        )
        created_by = db.get_one(FactRow, trigger.id)
        assert (created_by.type, created_by.principal) == (
            "TriggerCreateRequested",
            "owner",
        )


def test_schedule_created_by_request_first_fires_one_interval_later(ticker):
    with ticker.services.transaction() as db:
        request = TriggerCreateRequested(
            app="ticker",
            spec=ScheduleSpec.model_validate(
                {
                    "name": "mine",
                    "kind": "schedule",
                    "every_minutes": 10,
                    "action": CREATE,
                }
            ),
        )
        trigger = created(ticker, db, request)
        created_at = db.get_one(FactRow, trigger.id).at
        assert trigger.next_fire_at is not None
        assert (trigger.next_fire_at - created_at).total_seconds() == 600


@pytest.mark.parametrize(
    ("request_", "error"),
    [
        (
            spec(action={"create_task": CREATE["create_task"] | {"task_type": "no"}}),
            "Task type",
        ),
        (spec(name="on-demand"), "already has"),
        (
            TriggerCreateRequested.model_validate(
                {
                    "app": "elsewhere",
                    "spec": {"name": "x", "kind": "on_request", "action": CREATE},
                }
            ),
            "no app",
        ),
        (
            TriggerCreateRequested.model_validate(
                {
                    "app": "ticker",
                    "spec": {
                        "name": "x",
                        "kind": "event",
                        "fact": "Nope",
                        "action": CREATE,
                    },
                }
            ),
            "not a Fact type",
        ),
    ],
)
def test_invalid_create_is_denied_and_leaves_nothing(ticker, request_, error):
    with ticker.services.transaction() as db:
        before = len(fact_types(db))
        with pytest.raises(TriggerInvalid, match=error):
            ticker.router.submit(db, request_, OWNER)
        assert len(fact_types(db)) == before


def test_a_manager_creates_and_fires_only_for_its_own_app(ticker):
    other = FactContext(principal="manager:other", app="other")
    with ticker.services.transaction() as db:
        with pytest.raises(TriggerDeniedError):
            ticker.router.submit(db, spec(), other)
        trigger = created(ticker, db, ctx=MANAGER)
        with pytest.raises(TriggerDeniedError):
            ticker.router.submit(db, TriggerFireRequested(trigger_id=trigger.id), other)
        with pytest.raises(TriggerDeniedError):
            ticker.router.submit(
                db, TriggerRemoveRequested(trigger_id=trigger.id), other
            )
        ticker.router.submit(db, TriggerRemoveRequested(trigger_id=trigger.id), MANAGER)
        assert "TriggerRemoved" in fact_types(db)


def test_scope_denies_other_principals(ticker):
    session = FactContext(principal="session:1", app="ticker")
    with ticker.services.transaction() as db:
        with pytest.raises(ScopeDenied):
            ticker.router.submit(db, spec(), session)
        trigger = ticker.trigger(db, "on-demand")
        with pytest.raises(ScopeDenied):
            ticker.router.submit(
                db,
                TriggerUpdateRequested(
                    trigger_id=trigger.id,
                    spec=ScheduleSpec.model_validate(
                        {
                            "name": "on-demand",
                            "kind": "schedule",
                            "every_minutes": 1,
                            "action": CREATE,
                        }
                    ),
                ),
                OWNER,
            )


def test_a_manifest_trigger_is_not_removed_by_request(ticker):
    with ticker.services.transaction() as db:
        trigger = ticker.trigger(db, "on-demand")
        for ctx in (OWNER, MANAGER):
            with pytest.raises(TriggerDeniedError, match="manifest"):
                ticker.router.submit(
                    db, TriggerRemoveRequested(trigger_id=trigger.id), ctx
                )
        ticker.router.submit(
            db, TriggerRemoveRequested(trigger_id=trigger.id), REGISTRY
        )
        assert db.get(TriggerRow, trigger.id) is None


def test_fire_request_creates_the_task_with_params_in_the_title(ticker):
    with ticker.services.transaction() as db:
        trigger = ticker.trigger(db, "on-demand")
        ticker.router.submit(
            db,
            TriggerFireRequested(trigger_id=trigger.id, params={"what": "tea"}),
            OWNER,
        )
        assert titles(db) == ["Demand: tea"]
        assert "TriggerFired" in fact_types(db)
        assert ticker.trigger(db, "on-demand").last_fired_at is not None


def test_fire_request_with_a_missing_param_records_a_failure(ticker):
    with ticker.services.transaction() as db:
        trigger = ticker.trigger(db, "on-demand")
        ticker.router.submit(db, TriggerFireRequested(trigger_id=trigger.id), OWNER)
        assert titles(db) == []
        assert fact_types(db, "TriggerFired", "TriggerFailed") == ["TriggerFailed"]


@pytest.mark.parametrize("name", ["daily-review", "github-item"])
def test_fire_request_is_denied_unless_on_request(ticker, name):
    with ticker.services.transaction() as db:
        trigger = ticker.trigger(db, name)
        with pytest.raises(TriggerInvalid, match="not on_request"):
            ticker.router.submit(db, TriggerFireRequested(trigger_id=trigger.id), OWNER)


def test_fire_request_is_denied_for_a_paused_app(ticker):
    with ticker.services.transaction() as db:
        db.get_one(AppRow, "ticker").lifecycle = "paused"
        trigger = ticker.trigger(db, "on-demand")
        with pytest.raises(TriggerInvalid, match="not live"):
            ticker.router.submit(db, TriggerFireRequested(trigger_id=trigger.id), OWNER)
