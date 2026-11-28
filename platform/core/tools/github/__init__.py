"""tools.github: the GitHub Tool over `gh` and `git`, and the merge handler."""

from core.tools.github.facts import PrMerged, PrMergeFailed, PrMergeRequested
from core.tools.github.gh_cli import GhCli
from core.tools.github.register import MergeRequestMismatch, register, touches
from core.tools.github.tool import GitHubError, GitHubTool, PrState, RemoteComment

__all__ = [
    "GhCli",
    "GitHubError",
    "GitHubTool",
    "MergeRequestMismatch",
    "PrMergeFailed",
    "PrMergeRequested",
    "PrMerged",
    "PrState",
    "RemoteComment",
    "register",
    "touches",
]
