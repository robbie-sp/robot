import hashlib
import importlib
from typing import TYPE_CHECKING

import yaml

from core import policy
from core.registry.manifest import Manifest
from core.registry.models import AppRow

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session

MANIFEST_FILE = "manifest.yaml"


def load_manifests(apps_dir: Path) -> list[Manifest]:
    """Load and validate `<apps_dir>/<app>/manifest.yaml`, ordered by path."""
    return [
        Manifest.model_validate(yaml.safe_load(path.read_text()))
        for path in sorted(apps_dir.glob(f"*/{MANIFEST_FILE}"))
    ]


def install(db: Session, manifest: Manifest) -> None:
    """Record the app, or update its hash; seed what has no row yet.

    Policy is seeded per gate and trust thresholds per app and Task type. Rows
    already seeded keep their level, so a gate or Task type added to the
    manifest later gets its row and the owner's settings stay.
    """
    manifest_hash = hashlib.sha256(
        manifest.model_dump_json().encode(),
    ).hexdigest()
    app = db.get(AppRow, manifest.name)
    if app is None:
        db.add(
            AppRow(name=manifest.name, lifecycle="live", manifest_hash=manifest_hash)
        )
    else:
        app.manifest_hash = manifest_hash
    policy.seed(db, manifest.name, manifest.policy_defaults)
    policy.seed_thresholds(
        db,
        manifest.name,
        manifest.trust_threshold,
        {
            name: spec.trust_threshold
            for name, spec in manifest.task_types.items()
            if spec.trust_threshold is not None
        },
    )
    db.flush()


def import_object(path: str) -> object:
    """Import `module:Name` and return the named object."""
    module_name, _, name = path.partition(":")
    return getattr(importlib.import_module(module_name), name)
