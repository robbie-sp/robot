"""tools.github: the GitHub Tool over `gh` and `git`; merging and closing PRs."""

from core.tools.github.facts import (
    PrApprovalDropped,
    PrApprovalDropRequested,
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMergeAwaitingChecks,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.gh_cli import GhCli
from core.tools.github.register import Touched, approved_head, register, touches
from core.tools.github.tool import (
    CHECK_OUTPUT_LIMIT,
    BranchChecks,
    BranchUpdate,
    GitHubError,
    GitHubTool,
    MergeConflict,
    PrState,
    RemoteCheck,
    RemoteComment,
)

__all__ = [
    "CHECK_OUTPUT_LIMIT",
    "BranchChecks",
    "BranchUpdate",
    "GhCli",
    "GitHubError",
    "GitHubTool",
    "MergeConflict",
    "PrApprovalDropRequested",
    "PrApprovalDropped",
    "PrCloseFailed",
    "PrCloseRequested",
    "PrClosed",
    "PrMergeAwaitingChecks",
    "PrMergeFailed",
    "PrMergeRequested",
    "PrMerged",
    "PrState",
    "RemoteCheck",
    "RemoteComment",
    "Touched",
    "approved_head",
    "register",
    "touches",
]
