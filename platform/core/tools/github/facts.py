from core.history import FactPayload
from core.route import Request


class PrMergeRequested(Request):
    """Ask to merge a Task's pull request, held at the gate for its repo."""

    task_id: int
    repo: str
    pr_number: int
    touches_platform: bool
    touches_core: bool
    summary: str
    findings: list[str]

    def gate(self) -> str:
        """Return the gate this Request is held at."""
        return "merge_platform_pr" if self.touches_platform else "merge_pr"


class PrMerged(FactPayload):
    """A Task's pull request was merged."""

    task_id: int
    pr_number: int


class PrMergeFailed(FactPayload):
    """Merging a Task's pull request failed."""

    task_id: int
    pr_number: int
    error: str
