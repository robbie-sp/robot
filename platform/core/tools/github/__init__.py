"""tools.github: the GitHub Tool over `gh` and `git`; merging and closing PRs."""

from core.tools.github.facts import (
    PrClosed,
    PrCloseFailed,
    PrCloseRequested,
    PrMerged,
    PrMergeFailed,
    PrMergeRequested,
)
from core.tools.github.gh_cli import GhCli
from core.tools.github.register import register, touches
from core.tools.github.tool import GitHubError, GitHubTool, PrState, RemoteComment

__all__ = [
    "GhCli",
    "GitHubError",
    "GitHubTool",
    "PrCloseFailed",
    "PrCloseRequested",
    "PrClosed",
    "PrMergeFailed",
    "PrMergeRequested",
    "PrMerged",
    "PrState",
    "RemoteComment",
    "register",
    "touches",
]
