from datetime import UTC, datetime

from core.history import FactRow


def add_item(env, level="unknown", app="development", **payload):
    """Append an ItemArrived-typed row; a payload key set to None is left out."""
    body = {
        "channel": "github",
        "kind": "comment",
        "external_id": "1",
        "project_id": None,
        "task_id": None,
        "originator": "x",
        "verified": True,
        "trust_level": level,
        "body": "b",
        "url": "u",
    }
    body.update(payload)
    body = {k: v for k, v in body.items() if v is not None}
    with env.services.transaction() as db:
        row = FactRow(
            type="ItemArrived",
            at=datetime.now(UTC),
            principal="source:github",
            app=app,
            payload=body,
        )
        db.add(row)
        db.flush()
        return row.id
