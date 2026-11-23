from core.client.facts import CoreRestartFailed
from core.history import FactContext, append


def test_failed_core_restart_raises_an_info_note(dev):
    with dev.tx() as db:
        append(
            db,
            CoreRestartFailed(error="CalledProcessError: npm ci failed"),
            FactContext(principal="core:client"),
        )

    dev.drive()

    (note,) = dev.notes(kind="info")
    assert note.title == "Core restart failed"
    assert "npm ci failed" in note.body_md
    assert note.priority == "low"
    assert [r["id"] for r in note.responses] == ["acknowledge"]
