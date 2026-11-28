from core.history import FactPayload
from core.route import Request


class PrMergeRequested(Request):
    """Ask to merge a pull request, held at the gate its files call for.

    The route's validator sets both `touches_*` flags from the PR's files,
    whatever the requester sent.
    """

    repo: str
    pr_number: int
    summary: str
    findings: list[str]
    touches_platform: bool = False
    touches_core: bool = False

    def gate(self) -> str:
        """Return the gate this Request is held at."""
        return "merge_platform_pr" if self.touches_platform else "merge_pr"


class PrMerged(FactPayload):
    """A pull request was merged; `touched_core` if its files changed Core."""

    repo: str
    pr_number: int
    touched_core: bool


class PrMergeFailed(FactPayload):
    """Merging a pull request failed."""

    repo: str
    pr_number: int
    error: str


class PrCloseRequested(Request):
    """Close a pull request: an ungated Tool call."""

    repo: str
    pr_number: int


class PrClosed(FactPayload):
    """A pull request was closed without merging."""

    repo: str
    pr_number: int


class PrCloseFailed(FactPayload):
    """Closing a pull request failed."""

    repo: str
    pr_number: int
    error: str
