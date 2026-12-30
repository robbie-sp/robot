"""Reading a pull request into items, shared by the GitHub reader and the Manager."""

from typing import TYPE_CHECKING

from core.sources import RawItem

if TYPE_CHECKING:
    from core.tools.github import GitHubTool

APP = "development"


def read_pr(tool: GitHubTool, repo: str, number: int) -> list[RawItem]:
    """Return a pull request's comments, and its checks and state items.

    An open pull request also gives one item per completed check run and one
    for a merge conflict; a run still pending gives none, and nor does a
    mergeability GitHub has not yet worked out. A merged or closed one gives a
    state item instead, of its own kind when GitHub closed it with its base branch.

    GitHub authenticates every comment author, check app and merger, so those
    are verified. Who closed a pull request is not reported, so its item names
    no one and is unverified; so is a merge GitHub reports no merger for, and a
    conflict, which no one raises.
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
    if state.state == "open":
        items.extend(_check_items(tool, repo, number))
        if state.mergeable == "conflicting":
            items.append(
                RawItem(
                    external_id=f"{repo}#{number}:conflict:{state.head_sha}",
                    kind="pr_conflict",
                    originator="unknown",
                    verified=False,
                    body=f"Conflicts with {state.base_ref}.",
                    url=state.url,
                    path=None,
                    line=None,
                )
            )
    elif state.state == "merged":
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
        with_base = tool.pr_closed_with_base(repo, number)
        items.append(
            RawItem(
                external_id=(
                    f"{repo}#{number}:closed-with-base:{state.head_sha}"
                    if with_base
                    else f"{repo}#{number}:closed"
                ),
                kind="pr_closed_with_base" if with_base else "pr_closed",
                originator="unknown",
                verified=False,
                body=(
                    "Closed because its base branch was deleted."
                    if with_base
                    else "Closed without merging."
                ),
                url=state.url,
                path=None,
                line=None,
            )
        )
    return items


def _check_items(tool: GitHubTool, repo: str, number: int) -> list[RawItem]:
    """Return an item for each check run of the pull request that has concluded."""
    items = []
    for check in tool.pr_checks(repo, number):
        if check.state == "pending":
            continue
        passed = check.state == "pass"
        body = f"{check.name} {'passed' if passed else 'failed'}."
        if not passed and check.output:
            body = f"{body}\n\n{check.output}"
        items.append(
            RawItem(
                external_id=f"{repo}#{number}:check:{check.run_id}",
                kind="check_passed" if passed else "check_failed",
                originator=check.app,
                verified=True,
                body=body,
                url=check.url,
                path=None,
                line=None,
            )
        )
    return items
