"""An in-process `GitHubTool` with the `FakeGitHub` test API.

It fakes the `GitHubTool` interface above `GhCli`, for tests that only assert
Core's decisions about PR state; it spawns no `git` or `python`. `FakeGitHub`
and the `gh` script fake the `gh`/`git` programs, so they remain the only way
to test `GhCli` itself (subprocess, env, timeouts, clones, worktrees) and
anything needing real branches or merges. Tests switch with the `real_git`
marker; `test_memory_github.py` pins this fake to the same behaviour.
"""

from typing import TYPE_CHECKING, Any

from core.tools.github import GitHubError, PrState, RemoteComment

if TYPE_CHECKING:
    from pathlib import Path

GH_USER = "robbie-sp"
COMMENT_KINDS = ("pr_comment", "review_comment", "review")
_EXTERNAL_ID = {
    "pr_comment": "issue-comment",
    "review_comment": "review-comment",
    "review": "review",
}
_ANCHOR = {
    "pr_comment": "issuecomment",
    "review_comment": "discussion_r",
    "review": "pullrequestreview",
}


class MemoryGitHub:
    """An in-process GitHub Tool: the `FakeGitHub` test API with no `git` or `gh`.

    For tests that assert Core's decisions about pull request state and never
    look at a clone, branch or merge result. The `gh` script and bare repos in
    `github_state.py` remain for tests that do.
    """

    def __init__(self) -> None:
        self._repos: dict[str, dict[str, Any]] = {}
        self._next_comment_id = 1
        self._refuse_next_merge: str | None = None

    # The test's side

    def tool(self, runtime_dir: Path | None = None) -> MemoryGitHub:
        return self

    def create_repo(self, repo: str, files: dict[str, str]) -> None:
        self._repos[repo] = {"next_number": 1, "prs": {}}

    def open_pr(
        self, repo: str, branch: str, files: dict[str, str], *, draft: bool = True
    ) -> int:
        """Open a pull request from `branch`, changing the paths of `files`.

        Draft by default, as execute opens one; `pr_ready` marks it ready.
        """
        repo_state = self._repos[repo]
        number = repo_state["next_number"]
        repo_state["next_number"] += 1
        repo_state["prs"][number] = {
            "number": number,
            "title": "T",
            "body": "B",
            "state": "open",
            "head": branch,
            "base": "main",
            "merged_by": None,
            "draft": draft,
            "comments": [],
            "files": [{"filename": name} for name in files],
        }
        return number

    def add_comment(  # noqa: PLR0913
        self,
        repo: str,
        number: int,
        author: str,
        body: str,
        kind: str = "pr_comment",
        *,
        path: str | None = None,
        line: int | None = None,
    ) -> None:
        if kind not in COMMENT_KINDS:
            msg = f"unknown comment kind {kind}"
            raise ValueError(msg)
        self.pr(repo, number)["comments"].append(
            {
                "id": self._next_comment_id,
                "kind": kind,
                "author": author,
                "body": body,
                "path": path,
                "line": line,
            }
        )
        self._next_comment_id += 1

    def merge_on_github(self, repo: str, number: int, by: str) -> None:
        pr = self.pr(repo, number)
        pr["state"] = "merged"
        pr["merged_by"] = by

    def close_on_github(self, repo: str, number: int) -> None:
        self.pr(repo, number)["state"] = "closed"

    def report_rename(self, repo: str, number: int, old: str, new: str) -> None:
        self.pr(repo, number)["files"] = [{"filename": new, "previous_filename": old}]

    def refuse_next_merge(self, error: str) -> None:
        self._refuse_next_merge = error

    def pr(self, repo: str, number: int) -> dict[str, Any]:
        return self._repos[repo]["prs"][number]

    # The GitHubTool interface

    def ensure_clone(self, repo: str) -> Path:
        msg = "MemoryGitHub has no clones: use FakeGitHub"
        raise NotImplementedError(msg)

    def fetch(self, repo: str) -> None:
        msg = "MemoryGitHub has no clones: use FakeGitHub"
        raise NotImplementedError(msg)

    def ensure_worktree(
        self, repo: str, path: Path, branch: str | None, base: str
    ) -> None:
        msg = "MemoryGitHub has no worktrees: use FakeGitHub"
        raise NotImplementedError(msg)

    def _get(self, repo: str, number: int) -> dict[str, Any]:
        prs = self._repos[repo]["prs"]
        if number not in prs:
            msg = f"gh pr view {number} -R {repo} failed (1): no pull requests found"
            raise GitHubError(msg)
        return prs[number]

    def _url(self, repo: str, number: int) -> str:
        return f"https://github.com/{repo}/pull/{number}"

    def pr_view(self, repo: str, number: int) -> PrState:
        pr = self._get(repo, number)
        return PrState(
            number=number,
            url=self._url(repo, number),
            state=pr["state"],
            head_ref=pr["head"],
            base_ref=pr["base"],
            merged_by=pr["merged_by"],
        )

    def pr_files(self, repo: str, number: int) -> list[str]:
        paths: list[str] = []
        for file in self._get(repo, number)["files"]:
            paths.append(file["filename"])
            if "previous_filename" in file:
                paths.append(file["previous_filename"])
        return paths

    def pr_merge(self, repo: str, number: int, method: str) -> None:
        refusal, self._refuse_next_merge = self._refuse_next_merge, None
        if refusal is not None:
            raise GitHubError(refusal)
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"Pull request #{number} is already {pr['state']}"
            raise GitHubError(msg)
        pr["state"] = "merged"
        pr["merged_by"] = GH_USER

    def pr_close(self, repo: str, number: int) -> None:
        pr = self._get(repo, number)
        if pr["state"] == "merged":
            msg = f"Pull request #{number} is already merged"
            raise GitHubError(msg)
        pr["state"] = "closed"

    def pr_ready(self, repo: str, number: int) -> None:
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"Pull request #{number} is {pr['state']}"
            raise GitHubError(msg)
        pr["draft"] = False

    def pr_comments(self, repo: str, number: int) -> list[RemoteComment]:
        return [
            RemoteComment(
                external_id=f"{_EXTERNAL_ID[c['kind']]}:{c['id']}",
                kind=c["kind"],
                author=c["author"],
                body=c["body"],
                url=f"{self._url(repo, number)}#{_ANCHOR[c['kind']]}-{c['id']}",
                path=c["path"] if c["kind"] == "review_comment" else None,
                line=c["line"] if c["kind"] == "review_comment" else None,
            )
            for c in self._get(repo, number)["comments"]
            if c["kind"] != "review" or c["body"]
        ]
