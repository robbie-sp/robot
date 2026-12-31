"""tools.github: the GitHub Tool over `gh` and `git`; merging and closing PRs."""

from core.tools.github.facts import (
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMergeAwaitingChecks,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.gh_cli import GhCli
from core.tools.github.register import Touched, register, touches
from core.tools.github.tool import (
    CHECK_OUTPUT_LIMIT,
    BranchUpdate,
    GitHubError,
    GitHubTool,
    PrState,
    RebaseResult,
    RemoteCheck,
    RemoteComment,
)

__all__ = [
    "CHECK_OUTPUT_LIMIT",
    "BranchUpdate",
    "GhCli",
    "GitHubError",
    "GitHubTool",
    "PrCloseFailed",
    "PrCloseRequested",
    "PrClosed",
    "PrMergeAwaitingChecks",
    "PrMergeFailed",
    "PrMergeRequested",
    "PrMerged",
    "PrState",
    "RebaseResult",
    "RemoteCheck",
    "RemoteComment",
    "Touched",
    "register",
    "touches",
]
