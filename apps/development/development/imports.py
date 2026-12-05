"""Designs of Projects that predate documents, bundled with Development.

`apps/development/imports/<slug>.md` is the design a Project kept in its
repository as `docs/projects/<slug>/design.md`. Each is stored as the Project's
accepted `project_design` v1 the first time its Project is seen without one.
"""

from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import select

from development import documents
from development.models import DevDocumentRow, DevProjectRow

if TYPE_CHECKING:
    from core.services import Services
    from development.manager.manager import Manager

IMPORTS_DIR = Path(__file__).resolve().parents[1] / "imports"


def import_designs(
    services: Services, manager: Manager, directory: Path = IMPORTS_DIR
) -> None:
    """Store each bundled design whose Project has no design yet.

    A slug with no Project is skipped, so the import is safe to run at every
    start; a Project that has a design, however it got it, is left alone.
    """
    if not directory.is_dir():
        return
    with services.transaction() as db:
        for bundled in sorted(directory.glob("*.md")):
            project_id = db.scalars(
                select(DevProjectRow.project_id).where(
                    DevProjectRow.slug == bundled.stem
                )
            ).first()
            if project_id is None:
                continue
            has_design = db.scalars(
                select(DevDocumentRow.id).where(
                    DevDocumentRow.project_id == project_id,
                    DevDocumentRow.kind == documents.PROJECT_DESIGN,
                )
            ).first()
            if has_design is None:
                documents.store(
                    db,
                    manager.artifacts,
                    principal=manager.name,
                    project_id=project_id,
                    kind=documents.PROJECT_DESIGN,
                    text=bundled.read_text(),
                    source="import",
                )
