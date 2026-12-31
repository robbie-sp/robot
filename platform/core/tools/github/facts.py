from pydantic import BaseModel, ConfigDict

from core.history import FactPayload
from core.route import Request


class CarriedApproval(BaseModel):
    """The owner's approval of an earlier merge Request, still owed its merge.

    It covers the commit `head_sha` alone: the approved branch as Core rebased it.
    """

    model_config = ConfigDict(frozen=True)

    request_id: int
    head_sha: str


class PrMergeRequested(Request):
    """Ask to merge a pull request, held at the gate its files call for.

    The route's validator sets the `touches_*` flags from the PR's files, and
    `approval` from the log, whatever the requester sent.
    """

    repo: str
    pr_number: int
    summary: str
    findings: list[str]
    touches_platform: bool = False
    touches_manifest: bool = False
    touches_core: bool = False
    approval: CarriedApproval | None = None

    def gate(self) -> str:
        """Return the gate this Request is held at."""
        pinned = self.touches_platform or self.touches_manifest
        return "merge_platform_pr" if pinned else "merge_pr"

    def approved_request_id(self) -> int | None:
        """Return the earlier merge Request whose approval covers this one."""
        return None if self.approval is None else self.approval.request_id


class PrMerged(FactPayload):
    """A pull request was merged; `touched_core` if its files changed Core."""

    repo: str
    pr_number: int
    touched_core: bool


class PrMergeAwaitingChecks(FactPayload):
    """A merge that passed its gate waits for the checks of the commit `head_sha`.

    The base had moved on, so Core rebased the branch onto it and pushed `head_sha`
    in place of `replaced_sha`.
    """

    repo: str
    pr_number: int
    head_sha: str
    replaced_sha: str


class MergeConflict(BaseModel):
    """The files that conflicted in a rebase from `old_base_sha` onto `onto`."""

    model_config = ConfigDict(frozen=True)

    onto: str
    old_base_sha: str
    files: list[str]


class PrMergeFailed(FactPayload):
    """Merging a pull request failed; `conflict` if its branch and base conflict."""

    repo: str
    pr_number: int
    error: str
    conflict: MergeConflict | None = None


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


class PrApprovalDropRequested(Request):
    """Give up the owner's approval a pull request's merge still holds: ungated.

    A Manager's way to have the owner asked again.
    """

    repo: str
    pr_number: int


class PrApprovalDropped(FactPayload):
    """The approval was given up: the PR's next merge is held at its gate."""

    repo: str
    pr_number: int
