"""Reading a pull request into items, shared by the GitHub reader and the Manager."""

from typing import TYPE_CHECKING

from core.sources import RawItem

if TYPE_CHECKING:
    from core.tools.github import GitHubTool

APP = "development"


def read_pr(tool: GitHubTool, repo: str, number: int) -> list[RawItem]:
    """Return a pull request's comments, and a state item once merged or closed.

    GitHub authenticates every comment author and merger, so those are verified.
    Who closed a pull request is not reported, so its item names no one and is
    unverified; so is a merge GitHub reports no merger for.
    """
    items = [
        RawItem(
            external_id=comment.external_id,
            kind=comment.kind,
            originator=comment.author,
            verified=True,
            body=comment.body,
            url=comment.url,
            path=comment.path,
            line=comment.line,
        )
        for comment in tool.pr_comments(repo, number)
    ]
    state = tool.pr_view(repo, number)
    if state.state == "merged":
        merger = "unknown" if state.merged_by is None else state.merged_by
        items.append(
            RawItem(
                external_id=f"{repo}#{number}:merged",
                kind="pr_merged",
                originator=merger,
                verified=state.merged_by is not None,
                body=f"Merged by {merger}.",
                url=state.url,
                path=None,
                line=None,
            )
        )
    elif state.state == "closed":
        items.append(
            RawItem(
                external_id=f"{repo}#{number}:closed",
                kind="pr_closed",
                originator="unknown",
                verified=False,
                body="Closed without merging.",
                url=state.url,
                path=None,
                line=None,
            )
        )
    return items
