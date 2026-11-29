import logging
from typing import TYPE_CHECKING

from sqlalchemy import select

from core.history import FactContext, append
from core.sources.facts import ChannelBatch, ItemArrived
from core.sources.models import ItemRow
from core.sources.trust import trust_level

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from sqlalchemy.orm import Session

    from core.registry import InstalledApp
    from core.services import Services
    from core.sources.readers import Reader

logger = logging.getLogger(__name__)

SOURCES_PRINCIPAL = "core:sources"
SELF_ECHO_MARKER = "<!-- robot-agent -->"


def installed_readers(apps: Mapping[str, InstalledApp]) -> list[Reader]:
    """Every installed app's readers."""
    return [
        reader for installed in apps.values() for reader in installed.runtime.readers
    ]


def read_all(
    db: Session, readers: Sequence[Reader], services: Services
) -> tuple[list[ChannelBatch], list[str]]:
    """Read every reader; return the batches read and the errors of failed reads.

    A reader that raises is logged and counted as one error, named by its
    channel, and the others still run. A failed read is retried at the next
    sweep.
    """
    reads: list[ChannelBatch] = []
    errors: list[str] = []
    for reader in readers:
        try:
            result = reader.read(db, services)
        except Exception as exc:
            logger.exception("reader %r failed; next sweep retries", reader)
            errors.append(f"{reader.channel}: {exc}")
            continue
        reads.extend((reader.channel, batch) for batch in result.batches)
        errors.extend(result.errors)
    return reads, errors


def record_items(db: Session, reads: list[ChannelBatch]) -> int:
    """Record each item read that is not yet known; return how many were new.

    Core assigns each item's trust level. An item containing the self-echo
    marker is stored already handled.
    """
    arrived = 0
    for channel, batch in reads:
        ctx = FactContext(
            principal=SOURCES_PRINCIPAL,
            app=batch.app,
            project_id=batch.project_id,
            task_id=batch.task_id,
        )
        for raw in batch.items:
            known = db.scalars(
                select(ItemRow.id).where(ItemRow.external_id == raw.external_id)
            ).first()
            if known is not None:
                continue
            append(
                db,
                ItemArrived(
                    channel=channel,
                    kind=raw.kind,
                    external_id=raw.external_id,
                    project_id=batch.project_id,
                    task_id=batch.task_id,
                    originator=raw.originator,
                    verified=raw.verified,
                    trust_level=trust_level(
                        db, channel, raw.originator, verified=raw.verified
                    ),
                    body=raw.body,
                    url=raw.url,
                    path=raw.path,
                    line=raw.line,
                    handled=SELF_ECHO_MARKER in raw.body,
                ),
                ctx,
            )
            arrived += 1
    return arrived


def sweep(db: Session, readers: Sequence[Reader], services: Services) -> int:
    """Read every reader and record each new item; return how many."""
    reads, _errors = read_all(db, readers, services)
    return record_items(db, reads)
