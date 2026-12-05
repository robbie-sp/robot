"""Working documents: a Project's design and its Tasks' plans, as versions.

`index` holds the versions in Development's State, `select` chooses what a Step
may read, and `worktree` places those into the Step's worktree. A plan Step
writes `document.md` to its Session's output; the version takes its text from
the done outcome, so the database holds it.
"""

from development.documents.index import (
    DOCUMENT_DIR_NAME,
    DOCUMENT_FILE,
    PROJECT_DESIGN,
    TASK_PLAN,
    DocumentStored,
    latest,
    next_version,
    step_document_path,
    store,
    supersede,
    versions,
)
from development.documents.select import Selection, section_heading, select_for_step
from development.documents.worktree import (
    WORKING_DOCUMENTS_DIR,
    WorkingDocument,
    exclude_working_documents,
    place,
)

__all__ = [
    "DOCUMENT_DIR_NAME",
    "DOCUMENT_FILE",
    "PROJECT_DESIGN",
    "TASK_PLAN",
    "WORKING_DOCUMENTS_DIR",
    "DocumentStored",
    "Selection",
    "WorkingDocument",
    "exclude_working_documents",
    "latest",
    "next_version",
    "place",
    "section_heading",
    "select_for_step",
    "step_document_path",
    "store",
    "supersede",
    "versions",
]
