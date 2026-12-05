"""Readers for testing Core's sweep without any channel behind them."""

from core.sources import ItemBatch, RawItem, ReadResult


def raw(external_id, body="hi", originator="alice", **fields):
    """A comment-like item, verified unless `fields` says otherwise."""
    return RawItem(
        external_id=external_id,
        kind=fields.get("kind", "comment"),
        originator=originator,
        verified=fields.get("verified", True),
        body=body,
        url=fields.get("url", f"https://example.test/{external_id}"),
        path=fields.get("path"),
        line=fields.get("line"),
    )


class StubReader:
    """A reader returning the same batches each time, due while `is_due`."""

    def __init__(self, batches, *, channel="github", is_due=True):
        self.channel = channel
        self.batches = batches
        self.is_due = is_due
        self.reads = 0

    def due(self, db):
        return self.is_due

    def read(self, db, services):
        self.reads += 1
        return ReadResult(batches=self.batches, errors=[])


class RaisingReader:
    """A reader whose channel is down."""

    channel = "github"

    def due(self, db):
        return True

    def read(self, db, services):
        msg = "channel down"
        raise RuntimeError(msg)


def batch(*items, app="stub", project_id=5, task_id=6):
    return ItemBatch(app=app, project_id=project_id, task_id=task_id, items=list(items))


def assert_meets_reader_contract(reader, db, services):
    """Read once and assert the result meets the Sources reader contract.

    Every item has an originator and an id, ids are unique within the read, and
    an item carries no trust level (that is Sources' to assign).
    """
    assert reader.channel
    result = reader.read(db, services)
    assert isinstance(result, ReadResult)
    items = [item for b in result.batches for item in b.items]
    assert all(isinstance(item, RawItem) for item in items)
    assert all(item.originator and item.external_id for item in items)
    assert all(not hasattr(item, "trust_level") for item in items)
    ids = [item.external_id for item in items]
    assert len(ids) == len(set(ids))
    return result
