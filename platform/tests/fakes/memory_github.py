"""An in-process `GitHubTool` with the `FakeGitHub` test API.

It fakes the `GitHubTool` interface above `GhCli`, for tests that only assert
Core's decisions about PR state; it spawns no `git` or `python`. `FakeGitHub`
and the `gh` script fake the `gh`/`git` programs, so they remain the only way
to test `GhCli` itself (subprocess, env, timeouts, clones, worktrees) and
anything needing real branches or merges. Tests switch with the `real_git`
marker; `test_memory_github.py` pins this fake to the same behaviour.
"""

from typing import TYPE_CHECKING, Any, Literal

from core.tools.github import (
    CHECK_OUTPUT_LIMIT,
    BranchChecks,
    BranchUpdate,
    GitHubError,
    MergeConflict,
    PrState,
    RemoteCheck,
    RemoteComment,
)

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
_CHECK_STATE: dict[str, Literal["pass", "fail"]] = {
    "success": "pass",
    "neutral": "pass",
    "skipped": "pass",
    "failure": "fail",
    "timed_out": "fail",
    "cancelled": "fail",
    "action_required": "fail",
    "stale": "fail",
    "startup_failure": "fail",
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
        self._next_check_id = 1
        self._refuse_next_merge: str | None = None
        self._tips: dict[str, str] = {}
        self._branch_checks: dict[tuple[str, str], list[RemoteCheck]] = {}
        self._running: set[tuple[str, str]] = set()
        self._conflicts: dict[str, list[str]] = {}
        self._update_error: str | None = None
        # The commits each branch holds, of those an update would merge.
        self._held: dict[str, set[str]] = {}
        # The commits a conflicting update of each branch was to bring, until merged.
        self._named: dict[str, set[str]] = {}
        # The branches that have replaced the branch they were built on.
        self._replaced: set[str] = set()
        # Each merge an update tried: repo, branch, onto and the PR replaced.
        self.merges: list[tuple[str, str, str, int | None]] = []
        self.updated_branches: list[tuple[str, int]] = []

    # The test's side

    def tool(self, runtime_dir: Path | None = None) -> MemoryGitHub:
        return self

    def create_repo(self, repo: str, files: dict[str, str]) -> None:
        self._repos[repo] = {"next_number": 1, "prs": {}}

    def open_pr(
        self,
        repo: str,
        branch: str,
        files: dict[str, str],
        *,
        draft: bool = True,
        base: str = "main",
    ) -> int:
        """Open a pull request from `branch` onto `base`, changing the paths of `files`.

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
            "base": base,
            "merged_by": None,
            "draft": draft,
            "comments": [],
            "checks": [],
            "mergeable": "mergeable",
            "behind": False,
            "closed_with_base": False,
            "force_pushed": False,
            "head_sha": f"sha-{number}-0",
            "files": [{"filename": name} for name in files],
        }
        if base != "main":
            self._held[branch] = {self._head(repo, base)}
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

    def add_check(  # noqa: PLR0913
        self,
        repo: str,
        number: int,
        name: str,
        conclusion: str | None = None,
        *,
        app: str = "github-actions",
        title: str = "",
        summary: str = "",
        text: str = "",
    ) -> int:
        """Add a check run; no `conclusion` leaves it in progress. Returns its id."""
        run_id = self._next_check_id
        self._next_check_id += 1
        pr = self.pr(repo, number)
        pr["checks"].append(
            {
                "id": run_id,
                "sha": pr["head_sha"],
                "name": name,
                "app": app,
                "status": "in_progress" if conclusion is None else "completed",
                "conclusion": conclusion,
                "title": title,
                "summary": summary,
                "text": text,
            }
        )
        return run_id

    def complete_check(
        self, repo: str, number: int, run_id: int, conclusion: str
    ) -> None:
        """Complete the in-progress check run `run_id` with `conclusion`."""
        (check,) = [c for c in self.pr(repo, number)["checks"] if c["id"] == run_id]
        check["status"] = "completed"
        check["conclusion"] = conclusion

    def set_behind(self, repo: str, number: int) -> None:
        """Make the base branch hold commits the PR's branch lacks."""
        self.pr(repo, number)["behind"] = True

    def set_mergeable(self, repo: str, number: int, mergeable: str) -> None:
        """Set what GitHub reports: `mergeable`, `conflicting` or `unknown`."""
        self.pr(repo, number)["mergeable"] = mergeable

    def set_head_sha(self, repo: str, number: int, sha: str) -> None:
        """Move the pull request's head commit, as a push does."""
        self.pr(repo, number)["head_sha"] = sha

    def merge_on_github(self, repo: str, number: int, by: str) -> None:
        pr = self.pr(repo, number)
        pr["state"] = "merged"
        pr["merged_by"] = by

    def close_on_github(self, repo: str, number: int) -> None:
        self.pr(repo, number)["state"] = "closed"

    def delete_branch(self, repo: str, branch: str, onto: str = "main") -> None:
        """Delete `branch`, closing the open PRs based on it and moving them to `onto`.

        GitHub does this to some of the pull requests based on a branch it deletes.
        """
        for pr in self._repos[repo]["prs"].values():
            if pr["base"] == branch and pr["state"] == "open":
                pr |= {"state": "closed", "closed_with_base": True, "base": onto}

    def report_rename(self, repo: str, number: int, old: str, new: str) -> None:
        self.pr(repo, number)["files"] = [{"filename": new, "previous_filename": old}]

    def refuse_next_merge(self, error: str) -> None:
        self._refuse_next_merge = error

    def set_branch_tip(self, branch: str, sha: str) -> None:
        """Set the tip of `branch` (default `tip-<branch>`)."""
        self._tips[branch] = sha

    def _tip(self, branch: str) -> str:
        return self._tips.get(branch, f"tip-{branch}")

    def set_branch_checks(
        self,
        repo: str,
        branch: str,
        checks: dict[str, str | None],
        *,
        running: bool = False,
    ) -> None:
        """Replace the checks of the branch's tip, each a name and its conclusion.

        So a second call is a rerun. No conclusion leaves a check running, and it
        or a cancelled one is pending. `running` says a run is still going though
        every check listed has ended, as while a job that `needs:` them waits.
        """
        runs = []
        for name, conclusion in checks.items():
            run_id = self._next_check_id
            self._next_check_id += 1
            state = (
                "pending"
                if conclusion in {None, "cancelled"}
                else _CHECK_STATE[conclusion]
            )
            runs.append(
                RemoteCheck(
                    run_id=run_id,
                    name=name,
                    app="github-actions",
                    state=state,
                    url=f"https://github.com/{repo}/actions/runs/{run_id}",
                    output="",
                )
            )
        key = repo, self._tip(branch)
        self._branch_checks[key] = runs
        if running or None in checks.values():
            self._running.add(key)
        else:
            self._running.discard(key)

    def set_merge_conflicts(self, branch: str, files: list[str]) -> None:
        """Make merges into `branch` conflict in `files` until set to `[]`."""
        self._conflicts[branch] = files

    def resolve_conflict(self, branch: str) -> None:
        """Merge the commit a conflicting update named, as a Session does."""
        self._held.setdefault(branch, set()).update(self._named.pop(branch))
        self._replaced.add(branch)
        self._conflicts.pop(branch, None)

    def refuse_next_update(self, error: str) -> None:
        self._update_error = error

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
            head_sha=pr["head_sha"],
            mergeable=pr["mergeable"],
            body=pr["body"],
        )

    def pr_files(self, repo: str, number: int) -> list[str]:
        paths: list[str] = []
        for file in self._get(repo, number)["files"]:
            paths.append(file["filename"])
            if "previous_filename" in file:
                paths.append(file["previous_filename"])
        return paths

    def pr_merge(
        self, repo: str, number: int, method: str, *, head_sha: str | None = None
    ) -> None:
        refusal, self._refuse_next_merge = self._refuse_next_merge, None
        if refusal is not None:
            raise GitHubError(refusal)
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"Pull request #{number} is already {pr['state']}"
            raise GitHubError(msg)
        if pr["behind"]:
            msg = "the head branch is not up to date with the base branch"
            raise GitHubError(msg)
        if head_sha not in {None, pr["head_sha"]}:
            msg = "Head branch was modified. Review and try the merge again."
            raise GitHubError(msg)
        pr["state"] = "merged"
        pr["merged_by"] = GH_USER
        self.delete_branch(repo, pr["head"], pr["base"])

    def pr_close(self, repo: str, number: int) -> None:
        pr = self._get(repo, number)
        if pr["state"] == "merged":
            msg = f"Pull request #{number} is already merged"
            raise GitHubError(msg)
        pr["state"] = "closed"

    def pr_reopen(self, repo: str, number: int) -> None:
        pr = self._get(repo, number)
        if pr["state"] == "merged" or pr["force_pushed"]:
            msg = "Could not open the pull request."
            raise GitHubError(msg)
        pr |= {"state": "open", "closed_with_base": False}

    def pr_closed_with_base(self, repo: str, number: int) -> bool:
        return self._get(repo, number)["closed_with_base"]

    def open_prs_onto(self, repo: str, branch: str) -> list[int]:
        return [
            number
            for number, pr in self._repos[repo]["prs"].items()
            if pr["base"] == branch and pr["state"] == "open"
        ]

    def pr_ready(self, repo: str, number: int) -> None:
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"Pull request #{number} is {pr['state']}"
            raise GitHubError(msg)
        pr["draft"] = False

    def pr_set_base(self, repo: str, number: int, base: str) -> None:
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"Pull request #{number} is {pr['state']}"
            raise GitHubError(msg)
        pr["base"] = base

    def pr_update_branch(self, repo: str, number: int) -> BranchUpdate:
        pr = self._get(repo, number)
        if pr["state"] != "open":
            msg = f"{repo}#{number} is {pr['state']}"
            raise GitHubError(msg)
        if not pr["behind"]:
            return BranchUpdate(updated=False)
        conflicts = self._conflicts.get(pr["head"], [])
        if conflicts:
            merge = self._head(repo, pr["base"])
            self._named[pr["head"]] = {merge}
            conflict = MergeConflict(
                onto=pr["base"], merge=merge, files=list(conflicts)
            )
            return BranchUpdate(updated=False, conflict=conflict)
        self.updated_branches.append((repo, number))
        pr["behind"] = False
        replaced = pr["head_sha"]
        pr["head_sha"] = f"{replaced}+up"
        return BranchUpdate(
            updated=True,
            head_sha=pr["head_sha"],
            replaced_sha=replaced,
        )

    def _head(self, repo: str, branch: str) -> str:
        if branch in self._tips:
            return self._tips[branch]
        for pr in self._repos[repo]["prs"].values():
            if pr["head"] == branch:
                return pr["head_sha"]
        return self._tip(branch)

    def update_branch(
        self, repo: str, branch: str, onto: str, replaced: int | None = None
    ) -> BranchUpdate:
        refusal, self._update_error = self._update_error, None
        if refusal is not None:
            raise GitHubError(refusal)
        tip = merge = self._head(repo, onto)
        if replaced is not None and branch not in self._replaced:
            merge = f"{merge}-for-{replaced}"
        held = self._held.setdefault(branch, set())
        if merge in held:
            return BranchUpdate(updated=False)
        self.merges.append((repo, branch, onto, replaced))
        if files := self._conflicts.get(branch, []):
            self._named[branch] = {merge, tip}
            conflict = MergeConflict(onto=onto, merge=merge, files=list(files))
            return BranchUpdate(updated=False, conflict=conflict)
        held.update({merge, tip})
        if replaced is not None:
            self._replaced.add(branch)
        for pr in self._repos[repo]["prs"].values():
            if pr["head"] == branch and pr["state"] != "merged":
                pr["head_sha"] = f"{pr['head_sha']}+{len(self.merges)}"
        return BranchUpdate(updated=True)

    def branch_holds(self, repo: str, branch: str, commit: str) -> bool:
        return commit in self._held.get(branch, set())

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

    def branch_checks(self, repo: str, branch: str) -> BranchChecks:
        key = repo, self._tip(branch)
        return BranchChecks(
            sha=self._tip(branch),
            checks=self._branch_checks.get(key, []),
            running=key in self._running,
        )

    def pr_checks(self, repo: str, number: int) -> list[RemoteCheck]:
        return self.commit_checks(repo, self._get(repo, number)["head_sha"])

    def commit_checks(self, repo: str, sha: str) -> list[RemoteCheck]:
        return [
            RemoteCheck(
                run_id=c["id"],
                name=c["name"],
                app=c["app"],
                state=_CHECK_STATE.get(c["conclusion"], "pending"),
                url=f"https://github.com/{repo}/actions/runs/{c['id']}",
                output="\n\n".join(
                    part for part in (c["title"], c["summary"], c["text"]) if part
                )[:CHECK_OUTPUT_LIMIT],
            )
            for pr in self._repos[repo]["prs"].values()
            for c in pr["checks"]
            if c["sha"] == sha
        ]
