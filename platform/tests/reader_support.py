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
