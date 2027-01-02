import contextlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast
from urllib.parse import quote

from core.tools.github.tool import (
    CHECK_OUTPUT_LIMIT,
    BranchChecks,
    BranchUpdate,
    GitHubError,
    PrState,
    RebaseResult,
    RemoteCheck,
    RemoteComment,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

NO_PROMPTS_ENV = {"GIT_TERMINAL_PROMPT": "0", "GH_PROMPT_DISABLED": "1"}
TERMINATE_GRACE_S = 5
TRACKING = "refs/remotes/origin/"
# GitHub records a branch's deletion and the closing it causes in the same second.
CLOSED_WITH_BASE_WITHIN = timedelta(seconds=30)


def _completed(command: list[str], timeout_s: int) -> subprocess.CompletedProcess[str]:
    """Run `command` with prompts disabled; a run past `timeout_s` is an error.

    The command runs in its own process group, so a timeout stops it and
    everything it spawned (git's helpers, and the lock files they hold).
    """
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=os.environ | NO_PROMPTS_ENV,
        start_new_session=True,
    ) as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout_s)
        except subprocess.TimeoutExpired as timed_out:
            _stop_group(process)
            msg = f"{' '.join(command)} timed out after {timeout_s}s"
            raise GitHubError(msg) from timed_out
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def _stop_group(process: subprocess.Popen[str]) -> None:
    """SIGTERM `process`'s group, give it a grace period, then SIGKILL it."""
    os.killpg(process.pid, signal.SIGTERM)
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(timeout=TERMINATE_GRACE_S)
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.communicate()


def _run(command: list[str], timeout_s: int) -> str:
    result = _completed(command, timeout_s)
    if result.returncode != 0:
        msg = f"{' '.join(command)} failed ({result.returncode}): {result.stderr}"
        raise GitHubError(msg)
    return result.stdout


def _json_documents(output: str) -> list[Any]:
    """Parse the back-to-back JSON documents `gh api --paginate` prints."""
    decoder = json.JSONDecoder()
    documents: list[Any] = []
    index = 0
    while index < len(output):
        if output[index].isspace():
            index += 1
            continue
        document, index = decoder.raw_decode(output, index)
        documents.append(document)
    return documents


_FAILED_CONCLUSIONS = frozenset(
    {
        "failure",
        "timed_out",
        "cancelled",
        "action_required",
        "stale",
        "startup_failure",
    }
)
_PASSED_CONCLUSIONS = frozenset({"success", "neutral", "skipped"})


def _remote_check(run: dict[str, Any]) -> RemoteCheck:
    """Map one check-runs API entry to a `RemoteCheck`."""
    conclusion = run["conclusion"] if run["status"] == "completed" else None
    if conclusion in _FAILED_CONCLUSIONS:
        state: Literal["pass", "fail", "pending"] = "fail"
    elif conclusion in _PASSED_CONCLUSIONS:
        state = "pass"
    else:
        state = "pending"
    output = run.get("output") or {}
    text = "\n\n".join(
        part
        for part in (output.get("title"), output.get("summary"), output.get("text"))
        if part
    )
    return RemoteCheck(
        run_id=run["id"],
        name=run["name"],
        app=(run.get("app") or {}).get("slug") or "unknown",
        state=state,
        url=run["html_url"],
        output=text[:CHECK_OUTPUT_LIMIT],
    )


def _without_replaced_suites(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop the check suites that were cancelled and replaced on the same commit.

    Two events close together start a workflow twice and one run cancels the
    other. A suite with a cancelled run is replaced when one other suite of its
    app holds, uncancelled, every check name in it. While that other suite is
    still running, holding every cancelled name is enough, as GitHub creates a
    job that `needs:` others only once they finish. All the replaced suite's runs
    go, including a job that failed only because the others were cancelled.
    """

    def suite(run: dict[str, Any]) -> tuple[str | None, int | None]:
        app = (run.get("app") or {}).get("slug")
        return app, (run.get("check_suite") or {}).get("id")

    names: dict[tuple[str | None, int | None], set[str]] = {}
    cancelled: dict[tuple[str | None, int | None], set[str]] = {}
    uncancelled: dict[tuple[str | None, int | None], set[str]] = {}
    for run in runs:
        names.setdefault(suite(run), set()).add(run["name"])
        by_end = cancelled if run["conclusion"] == "cancelled" else uncancelled
        by_end.setdefault(suite(run), set()).add(run["name"])
    running = {suite(run) for run in runs if run["status"] != "completed"}
    replaced = {
        old
        for old, stopped in cancelled.items()
        if any(
            new != old
            and new[0] == old[0]
            and (stopped if new in running else names[old]) <= ran
            for new, ran in uncancelled.items()
        )
    }
    return [run for run in runs if suite(run) not in replaced]


class GhCli:
    """The GitHub Tool over the `gh` and `git` executables."""

    def __init__(  # noqa: PLR0913
        self,
        runtime_dir: Path,
        gh_bin: str,
        remote_template: str,
        git_name: str,
        git_email: str,
        *,
        gh_timeout_s: int,
        git_timeout_s: int,
    ) -> None:
        self._repos_dir = runtime_dir / "repos"
        self._gh_bin = gh_bin
        self._remote_template = remote_template
        self._git_name = git_name
        self._git_email = git_email
        self._gh_timeout_s = gh_timeout_s
        self._git_timeout_s = git_timeout_s

    def ensure_clone(self, repo: str) -> Path:
        """Clone `repo` if it is not cloned yet; return the clone's path."""
        clone = self._repos_dir / repo
        if not clone.exists():
            clone.parent.mkdir(parents=True, exist_ok=True)
            partial = clone.with_name(f"{clone.name}.partial")
            shutil.rmtree(partial, ignore_errors=True)
            _run(
                [
                    "git",
                    "clone",
                    self._remote_template.format(repo=repo),
                    str(partial),
                ],
                self._git_timeout_s,
            )
            self._git(partial, "config", "user.name", self._git_name)
            self._git(partial, "config", "user.email", self._git_email)
            partial.rename(clone)
        return clone

    def fetch(self, repo: str) -> None:
        """Bring `repo`'s clone level with origin's branches, pruning deleted ones.

        `git fetch` rewrites each remote-tracking ref only if it still holds the
        value it read, so two fetches of one clone at once fail with "incorrect
        old value provided". Instead the objects are fetched by commit id, which
        writes no ref, and each ref that differs is then set outright: whoever
        writes last wins, and both write what origin said.
        """
        clone = self.ensure_clone(repo)
        remote = self._remote_branches(clone)
        missing = sorted(
            sha for sha in set(remote.values()) if not self._has_commit(clone, sha)
        )
        if missing:
            self._git(clone, "fetch", "--no-write-fetch-head", "origin", *missing)
        local = self._tracking_refs(clone)
        for branch, sha in remote.items():
            if local.get(branch) != sha:
                self._git(clone, "update-ref", f"{TRACKING}{branch}", sha)
        for branch in local.keys() - remote.keys():
            self._git(clone, "update-ref", "-d", f"{TRACKING}{branch}")

    def _remote_branches(self, clone: Path) -> dict[str, str]:
        """Return origin's branches, by name, with their tip commit ids."""
        lines = self._git(clone, "ls-remote", "--heads", "origin").splitlines()
        return {
            ref.removeprefix("refs/heads/"): sha
            for sha, ref in (line.split("\t") for line in lines)
        }

    def _tracking_refs(self, clone: Path) -> dict[str, str]:
        """Return the clone's remote-tracking branches, by name, with their ids."""
        lines = self._git(
            clone,
            "for-each-ref",
            "--format=%(objectname) %(refname)",
            "refs/remotes/origin",
        ).splitlines()
        refs = (line.split(" ", 1) for line in lines)
        return {
            ref.removeprefix(TRACKING): sha
            for sha, ref in refs
            if ref != f"{TRACKING}HEAD"
        }

    def _has_commit(self, clone: Path, sha: str) -> bool:
        result = _completed(
            ["git", "-C", str(clone), "cat-file", "-e", f"{sha}^{{commit}}"],
            self._git_timeout_s,
        )
        return result.returncode == 0

    def ensure_worktree(
        self, repo: str, path: Path, branch: str | None, start: str
    ) -> None:
        """Make `path` a worktree of `repo` on `branch`, or detached at `start`.

        `start` is a commit id or a ref such as `origin/main`; a branch that exists
        nowhere yet is created there.
        """
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        self._git(clone, "worktree", "prune")
        if branch is None:
            if path.exists():
                self._git(path, "checkout", "--force", "--detach", start)
            else:
                self._git(clone, "worktree", "add", "--detach", str(path), start)
            return
        if path.exists():
            self._checkout_branch(path, clone, branch, start)
        else:
            self._add_branch_worktree(path, clone, branch, start)

    def pr_view(self, repo: str, number: int) -> PrState:
        """Return pull request `number` of `repo`."""
        view = self._gh_json(
            "pr",
            "view",
            str(number),
            "-R",
            repo,
            "--json",
            "number,url,state,headRefName,baseRefName,mergedBy,headRefOid,mergeable,body",
        )
        merged_by = view["mergedBy"]
        return PrState(
            number=view["number"],
            url=view["url"],
            state=cast("Literal['open', 'merged', 'closed']", view["state"].lower()),
            head_ref=view["headRefName"],
            base_ref=view["baseRefName"],
            merged_by=None if merged_by is None else merged_by["login"],
            head_sha=view["headRefOid"],
            mergeable=cast(
                "Literal['mergeable', 'conflicting', 'unknown']",
                view["mergeable"].lower(),
            ),
            body=view["body"] or "",
        )

    def pr_files(self, repo: str, number: int) -> list[str]:
        """Return every path pull request `number` changes, across all pages.

        A renamed file gives both its new and its previous path. Not
        `gh pr view --json files`, which stops at 100 files.
        """
        paths: list[str] = []
        for file in self._api_list(f"repos/{repo}/pulls/{number}/files"):
            paths.append(file["filename"])
            if "previous_filename" in file:
                paths.append(file["previous_filename"])
        return paths

    def pr_merge(
        self, repo: str, number: int, method: str, *, head_sha: str | None = None
    ) -> None:
        """Merge pull request `number` by `method` and delete its branch."""
        match = [] if head_sha is None else ["--match-head-commit", head_sha]
        self._gh(
            "pr",
            "merge",
            str(number),
            "-R",
            repo,
            f"--{method}",
            "--delete-branch",
            *match,
        )

    def open_prs_onto(self, repo: str, branch: str) -> list[int]:
        """Return the numbers of the open pull requests of `repo` based on `branch`."""
        endpoint = f"repos/{repo}/pulls?state=open&base={quote(branch, safe='')}"
        return [pr["number"] for pr in self._api_list(endpoint)]

    def pr_close(self, repo: str, number: int) -> None:
        """Close pull request `number` of `repo`."""
        self._gh("pr", "close", str(number), "-R", repo)

    def pr_closed_with_base(self, repo: str, number: int) -> bool:
        """Return whether deleting its base branch is what closed a pull request.

        GitHub gives no cause for a closing, so it is read from the timeline: the
        last `closed` comes with a `base_ref_deleted`.
        """
        at: dict[str, list[datetime]] = {"closed": [], "base_ref_deleted": []}
        for entry in self._api_list(f"repos/{repo}/issues/{number}/timeline"):
            if entry["event"] in at:
                at[entry["event"]].append(datetime.fromisoformat(entry["created_at"]))
        return any(
            abs(max(at["closed"]) - deleted) <= CLOSED_WITH_BASE_WITHIN
            for deleted in at["base_ref_deleted"]
        )

    def pr_reopen(self, repo: str, number: int) -> None:
        """Reopen closed pull request `number` of `repo`."""
        self._gh("pr", "reopen", str(number), "-R", repo)

    def pr_ready(self, repo: str, number: int) -> None:
        """Mark draft pull request `number` of `repo` ready for review."""
        self._gh("pr", "ready", str(number), "-R", repo)

    def pr_set_base(self, repo: str, number: int, base: str) -> None:
        """Retarget pull request `number` of `repo` onto branch `base`."""
        # Not `gh pr edit`: it queries Projects (classic), which GitHub rejects.
        endpoint = f"repos/{repo}/pulls/{number}"
        self._gh("api", "-X", "PATCH", endpoint, "-f", f"base={base}")

    def pr_update_branch(self, repo: str, number: int) -> BranchUpdate:
        """Rebase the PR's branch onto its base if the base has commits it lacks.

        Behind means the base tip is not an ancestor of the branch. The fork
        point is the old base for `rebase_branch`.
        """
        view = self.pr_view(repo, number)
        if view.state != "open":
            msg = f"{repo}#{number} is {view.state}, so its branch is left as it is"
            raise GitHubError(msg)
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        base = f"origin/{view.base_ref}"
        if not self._ref_exists(clone, f"refs/remotes/origin/{view.head_ref}"):
            msg = f"{view.head_ref} of {repo}#{number} is not on origin"
            raise GitHubError(msg)
        if self._is_ancestor(clone, base, f"origin/{view.head_ref}"):
            return BranchUpdate(updated=False, conflicts=[], old_base_sha="")
        fork_point = self._git(
            clone, "merge-base", base, f"origin/{view.head_ref}"
        ).strip()
        tip = self._git(clone, "rev-parse", f"origin/{view.head_ref}").strip()
        result = self.rebase_branch(repo, view.head_ref, view.base_ref, fork_point)
        return BranchUpdate(
            updated=not result.conflicts,
            conflicts=result.conflicts,
            old_base_sha=fork_point,
            head_sha=result.head_sha,
            replaced_sha="" if result.conflicts else tip,
        )

    def branch_tip(self, repo: str, branch: str) -> str:
        """Return the tip of `branch` on origin, as git has it now.

        Not a pull request's `head_sha`, which GitHub's API can report behind a
        push.
        """
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        return self._git(clone, "rev-parse", f"origin/{branch}").strip()

    def fork_point(self, repo: str, branch: str, candidates: Sequence[str]) -> str:
        """Return the one of `candidates` in `branch`'s history nearest its tip.

        The branch is read as `rebase_branch` reads it. One that exists nowhere
        yet has no history to rule any out, so gives the first. None of them in
        it is a `GitHubError`.
        """
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        source = self._source(clone, branch)
        if source is None:
            return candidates[0]
        held = [sha for sha in candidates if self._is_ancestor(clone, sha, source)]
        if not held:
            msg = f"none of {', '.join(candidates)} is in the history of {branch}"
            raise GitHubError(msg)

        def commits_since(sha: str) -> int:
            return int(self._git(clone, "rev-list", "--count", f"{sha}..{source}"))

        return min(held, key=commits_since)

    def _source(self, clone: Path, branch: str) -> str | None:
        """Return the ref a rebase of `branch` starts from, None if it has none.

        Origin's copy, else the local branch of a worktree that has not pushed.
        """
        if self._ref_exists(clone, f"refs/remotes/origin/{branch}"):
            return f"origin/{branch}"
        if self._ref_exists(clone, f"refs/heads/{branch}"):
            return branch
        return None

    def _is_ancestor(self, path: Path, commit: str, of: str) -> bool:
        """Whether `commit` is in the history of `of`; False for an unknown one."""
        command = ["git", "-C", str(path), "merge-base", "--is-ancestor", commit, of]
        return _completed(command, self._git_timeout_s).returncode == 0

    def rebase_branch(
        self, repo: str, branch: str, onto: str, old_base_sha: str
    ) -> RebaseResult:
        """Rebase `branch` from `old_base_sha` onto `origin/<onto>`; push it if pushed.

        A branch that exists nowhere yet is left alone. One only a worktree
        holds (no push yet) is rebased in place of its local ref. Only `branch`
        is pushed, with a lease on the tip that was rebased.
        """
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        new_base = self._git(clone, "rev-parse", f"origin/{onto}").strip()
        source = self._source(clone, branch)
        if source is None:
            return RebaseResult(conflicts=[], base_sha=new_base)
        remote = source != branch
        with tempfile.TemporaryDirectory(prefix="rebase-") as tmp:
            path = Path(tmp) / "wt"
            self._git(clone, "worktree", "add", "--detach", str(path), source)
            try:
                tip = self._git(path, "rev-parse", "HEAD").strip()
                conflicts = self._rebase(path, branch, onto, old_base_sha)
                if conflicts:
                    return RebaseResult(conflicts=conflicts, base_sha=new_base)
                head = self._git(path, "rev-parse", "HEAD").strip()
                if remote:
                    self._git(
                        path,
                        "push",
                        f"--force-with-lease=refs/heads/{branch}:{tip}",
                        "origin",
                        f"HEAD:refs/heads/{branch}",
                    )
            finally:
                self._git(clone, "worktree", "remove", "--force", str(path))
        self._move_local_branch(clone, branch, tip, head)
        return RebaseResult(
            conflicts=[], base_sha=new_base, head_sha=head if remote else None
        )

    def _rebase(
        self, path: Path, branch: str, onto: str, old_base_sha: str
    ) -> list[str]:
        """Rebase the worktree's HEAD; return the conflicting files, or `[]`.

        A conflict is aborted. A base that is not in the branch's history, or a
        rebase that fails for another reason, is a `GitHubError`.
        """
        if not self._is_ancestor(path, old_base_sha, "HEAD"):
            msg = f"{old_base_sha} is not in the history of {branch}"
            raise GitHubError(msg)
        rebase = _completed(
            [
                "git",
                "-C",
                str(path),
                "rebase",
                "--onto",
                f"origin/{onto}",
                old_base_sha,
            ],
            self._git_timeout_s,
        )
        if rebase.returncode == 0:
            return []
        conflicts = self._git(path, "diff", "--name-only", "--diff-filter=U").split()
        self._git(path, "rebase", "--abort")
        if not conflicts:
            msg = f"git rebase of {branch} onto {onto} failed: {rebase.stderr}"
            raise GitHubError(msg)
        return conflicts

    def _move_local_branch(self, clone: Path, branch: str, old: str, new: str) -> None:
        """Move the local `branch` from `old` to `new`, if it sits at `old`.

        A worktree that has it checked out is reset only when it is clean; a
        branch with commits of its own, or a dirty worktree, is left as it is.
        """
        ref = f"refs/heads/{branch}"
        if (
            not self._ref_exists(clone, ref)
            or self._git(clone, "rev-parse", ref).strip() != old
        ):
            return
        for worktree in self._git(clone, "worktree", "list", "--porcelain").split(
            "\n\n"
        ):
            if f"branch {ref}" not in worktree.splitlines():
                continue
            path = Path(worktree.splitlines()[0].removeprefix("worktree "))
            if self._git(path, "status", "--porcelain").strip():
                return
            self._git(path, "reset", "--hard", new)
            return
        self._git(clone, "update-ref", ref, new, old)

    def pr_comments(self, repo: str, number: int) -> list[RemoteComment]:
        """Return the comments, review comments and reviews of a pull request."""
        comments = [
            RemoteComment(
                external_id=f"issue-comment:{raw['id']}",
                kind="pr_comment",
                author=raw["user"]["login"],
                body=raw["body"],
                url=raw["html_url"],
                path=None,
                line=None,
            )
            for raw in self._api_list(f"repos/{repo}/issues/{number}/comments")
        ]
        comments.extend(
            RemoteComment(
                external_id=f"review-comment:{raw['id']}",
                kind="review_comment",
                author=raw["user"]["login"],
                body=raw["body"],
                url=raw["html_url"],
                path=raw["path"],
                line=raw["line"],
            )
            for raw in self._api_list(f"repos/{repo}/pulls/{number}/comments")
        )
        comments.extend(
            RemoteComment(
                external_id=f"review:{raw['id']}",
                kind="review",
                author=raw["user"]["login"],
                body=raw["body"],
                url=raw["html_url"],
                path=None,
                line=None,
            )
            for raw in self._api_list(f"repos/{repo}/pulls/{number}/reviews")
            if raw["body"]
        )
        return comments

    def pr_checks(self, repo: str, number: int) -> list[RemoteCheck]:
        """Return the check runs on the head commit of a pull request."""
        return self.commit_checks(repo, self.pr_view(repo, number).head_sha)

    def commit_checks(self, repo: str, sha: str) -> list[RemoteCheck]:
        """Return the check runs on commit `sha`.

        Runs of a cancelled suite that another suite replaced are left out.
        """
        return [_remote_check(run) for run in self._check_runs(repo, sha)]

    def branch_checks(self, repo: str, branch: str) -> BranchChecks:
        """Return the latest commit of `branch` and its checks, in three reads."""
        ref = self._gh_json("api", f"repos/{repo}/git/ref/heads/{quote(branch)}")
        sha = ref["object"]["sha"]
        runs = self._check_runs(repo, sha)
        suites = {
            suite["id"]: suite
            for suite in self._api_pages(
                f"repos/{repo}/commits/{sha}/check-suites", "check_suites"
            )
        }
        checks = []
        running = False
        for run in runs:
            suite = suites[run["check_suite"]["id"]]
            running = running or suite["status"] != "completed"
            check = _remote_check(run)
            # `_remote_check` calls a cancelled run a failure, as a PR's is.
            if run["conclusion"] == "cancelled" or (
                suite["conclusion"] == "cancelled" and check.state != "pass"
            ):
                check = check.model_copy(update={"state": "pending"})
            checks.append(check)
        return BranchChecks(sha=sha, checks=checks, running=running)

    def _check_runs(self, repo: str, sha: str) -> list[dict[str, Any]]:
        """Return the check-runs entries of `sha`, replaced suites left out."""
        runs = self._api_pages(f"repos/{repo}/commits/{sha}/check-runs", "check_runs")
        return _without_replaced_suites(runs)

    def _checkout_branch(
        self, path: Path, clone: Path, branch: str, start: str
    ) -> None:
        """Check `branch` out in the existing worktree, keeping local commits."""
        if self._ref_exists(clone, f"refs/heads/{branch}"):
            self._git(path, "checkout", branch)
        elif self._ref_exists(clone, f"refs/remotes/origin/{branch}"):
            self._git(path, "checkout", "--track", "-b", branch, f"origin/{branch}")
        else:
            self._git(path, "checkout", "--no-track", "-b", branch, start)

    def _add_branch_worktree(
        self, path: Path, clone: Path, branch: str, start: str
    ) -> None:
        """Add a worktree on `branch`, keeping any local commits on it.

        A missing local branch is created tracking origin's copy if it has one,
        else at `start`.
        """
        if self._ref_exists(clone, f"refs/heads/{branch}"):
            self._git(clone, "worktree", "add", str(path), branch)
        elif self._ref_exists(clone, f"refs/remotes/origin/{branch}"):
            self._git(
                clone,
                "worktree",
                "add",
                "--track",
                "-b",
                branch,
                str(path),
                f"origin/{branch}",
            )
        else:
            self._git(
                clone,
                "worktree",
                "add",
                "--no-track",
                "-b",
                branch,
                str(path),
                start,
            )

    def _ref_exists(self, clone: Path, ref: str) -> bool:
        result = _completed(
            ["git", "-C", str(clone), "show-ref", "--verify", "--quiet", ref],
            self._git_timeout_s,
        )
        return result.returncode == 0

    def _git(self, path: Path, *args: str) -> str:
        return _run(["git", "-C", str(path), *args], self._git_timeout_s)

    def _gh(self, *args: str) -> str:
        return _run([self._gh_bin, *args], self._gh_timeout_s)

    def _gh_json(self, *args: str) -> dict[str, Any]:
        return json.loads(self._gh(*args))

    def _api_pages(self, endpoint: str, key: str) -> list[dict[str, Any]]:
        """Read every page of an endpoint that wraps each page's list under `key`."""
        pages = _json_documents(self._gh("api", "--paginate", endpoint))
        return [item for page in pages for item in page[key]]

    def _api_list(self, endpoint: str) -> list[dict[str, Any]]:
        pages = _json_documents(self._gh("api", "--paginate", endpoint))
        return [item for page in pages for item in page]
