from datetime import UTC

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from core.db import transaction
from core.history import (
    FACT_TYPES,
    FactContext,
    FactPayload,
    FactRow,
    append,
    ctx_of,
    facts_after,
    payload_of,
    projector,
    register_projector,
)

SEEN: list[tuple[int, int]] = []


class LogThing(FactPayload):
    n: int


class LogOtherThing(FactPayload):
    n: int


class LogAbstractBase(FactPayload, abstract=True):
    n: int


class LogConcreteFromAbstract(LogAbstractBase):
    pass


register_projector(LogThing, lambda db, row, p: SEEN.append((row.id, p.n)))


@projector(LogThing)
def second_projector(db, row, p):
    SEEN.append((row.id, -p.n))


def test_append_assigns_id_and_runs_projectors_in_order(engine):
    SEEN.clear()
    with transaction(engine) as db:
        row = append(db, LogThing(n=3), FactContext(principal="owner"))
    assert [(row.id, 3), (row.id, -3)] == SEEN
    assert row.type == "LogThing"


def test_type_without_projector_is_fine(engine):
    with transaction(engine) as db:
        row = append(db, LogOtherThing(n=1), FactContext(principal="owner"))
    assert row.id == 1


def test_row_roundtrip_is_utc_and_typed(engine):
    ctx = FactContext(
        principal="core:work", app="development", project_id=1, task_id=2, step_id=3
    )
    with transaction(engine) as db:
        append(db, LogOtherThing(n=7), ctx)
    with transaction(engine) as db:
        (row,) = facts_after(db, 0)
        assert row.at.tzinfo == UTC
        assert payload_of(row) == LogOtherThing(n=7)
        assert (row.principal, row.app, row.project_id, row.task_id, row.step_id) == (
            "core:work",
            "development",
            1,
            2,
            3,
        )


def test_facts_after_orders_and_limits(engine):
    with transaction(engine) as db:
        rows = [
            append(db, LogOtherThing(n=i), FactContext(principal="owner"))
            for i in range(3)
        ]
    with transaction(engine) as db:
        assert [r.id for r in facts_after(db, rows[0].id)] == [rows[1].id, rows[2].id]
        assert len(facts_after(db, 0, limit=2)) == 2


def test_ctx_of_copies_scope_and_sets_principal_and_request(engine):
    row = FactRow(
        app="development",
        project_id=1,
        task_id=2,
        step_id=3,
        request_id=9,
        principal="owner",
    )
    ctx = ctx_of(row, "core:route", request_id=4)
    assert ctx == FactContext(
        principal="core:route",
        app="development",
        project_id=1,
        task_id=2,
        step_id=3,
        request_id=4,
    )
    assert ctx_of(row, "core:route").request_id is None


def test_facts_are_append_only(engine):
    with transaction(engine) as db:
        append(db, LogOtherThing(n=1), FactContext(principal="owner"))
    with pytest.raises(DatabaseError, match="append-only"), transaction(engine) as db:
        db.execute(text("update facts set principal = 'x'"))
    with pytest.raises(DatabaseError, match="append-only"), transaction(engine) as db:
        db.execute(text("delete from facts"))


def test_duplicate_fact_type_name_rejected():
    with pytest.raises(ValueError, match="LogThing"):
        type("LogThing", (FactPayload,), {"__annotations__": {}})


def test_payload_is_frozen():
    with pytest.raises(ValueError, match="frozen"):
        LogThing(n=1).n = 2  # pyrefly: ignore[read-only]


def test_abstract_subclass_is_not_registered_but_its_children_are():
    assert "LogAbstractBase" not in FACT_TYPES
    assert FACT_TYPES["LogConcreteFromAbstract"] is LogConcreteFromAbstract


class OwnedThing(FactPayload):
    n: int


def _foreign_core_write(db, row, payload):
    db.execute(text("UPDATE facts SET type = type WHERE id = :i"), {"i": row.id})


def _foreign_append(db, row, payload):
    append(db, LogOtherThing(n=1), FactContext(principal="x"))


_foreign_core_write.__module__ = "pkg_other.projectors"
_foreign_append.__module__ = "pkg_other.projectors"


class ForeignWrite(FactPayload):
    n: int


class ForeignAppend(FactPayload):
    n: int


register_projector(ForeignWrite, _foreign_core_write)
register_projector(ForeignAppend, _foreign_append)


@pytest.mark.parametrize("payload", [ForeignWrite(n=1), ForeignAppend(n=1)])
def test_an_app_projector_cannot_write_core_tables_or_append(engine, payload):
    with (
        pytest.raises(DatabaseError, match="not authorized"),
        transaction(engine) as db,
    ):
        append(db, payload, FactContext(principal="x"))
    with transaction(engine) as db:
        assert facts_after(db, 0) == []


def test_a_core_projector_still_writes_core_tables(engine):
    register_projector(OwnedThing, _core_write)
    with transaction(engine) as db:
        append(db, OwnedThing(n=1), FactContext(principal="x"))
    with transaction(engine) as db:
        assert [f.type for f in facts_after(db, 0)] == ["OwnedThing", "LogOtherThing"]


def _core_write(db, row, payload):
    append(db, LogOtherThing(n=1), FactContext(principal="x"))


_core_write.__module__ = "core.fixture_projectors"
