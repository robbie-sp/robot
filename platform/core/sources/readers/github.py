from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.sources.facts import ItemKind
    from core.tools.github import GitHubTool


@dataclass(frozen=True)
class RawItem:
    """An item as the reader found it, with no trust level."""

    external_id: str
    kind: ItemKind
    originator: str
    verified: bool
    body: str
    url: str
    path: str | None
    line: int | None


@dataclass(frozen=True)
class PrRead:
    """The items one Task's open pull request held when it was read."""

    task_id: int
    project_id: int
    app: str
    items: list[RawItem]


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
