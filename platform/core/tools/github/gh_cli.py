import contextlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import quote

from core.tools.github.tool import (
    CHECK_OUTPUT_LIMIT,
    BranchChecks,
    BranchUpdate,
    GitHubError,
    MergeConflict,
    PrState,
    RemoteCheck,
    RemoteComment,
)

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
        self, repo: str, path: Path, branch: str | None, base: str
    ) -> None:
        """Make `path` a worktree of `repo` on `branch`, or detached at the base."""
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        self._git(clone, "worktree", "prune")
        if branch is None:
            if path.exists():
                self._git(path, "checkout", "--force", "--detach", f"origin/{base}")
            else:
                self._git(
                    clone, "worktree", "add", "--detach", str(path), f"origin/{base}"
                )
            return
        if path.exists():
            self._checkout_branch(path, clone, branch, base)
        else:
            self._add_branch_worktree(path, clone, branch, base)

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
        """Update the PR's branch from its base (`update_branch`)."""
        view = self.pr_view(repo, number)
        if view.state != "open":
            msg = f"{repo}#{number} is {view.state}, so its branch is left as it is"
            raise GitHubError(msg)
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        if not self._ref_exists(clone, f"refs/remotes/origin/{view.head_ref}"):
            msg = f"{view.head_ref} of {repo}#{number} is not on origin"
            raise GitHubError(msg)
        return self.update_branch(repo, view.head_ref, view.base_ref)

    def update_branch(
        self, repo: str, branch: str, onto: str, replaced: int | None = None
    ) -> BranchUpdate:
        """Merge `origin/<onto>` into `branch`, as `GitHubTool` says."""
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        source = self._source(clone, branch)
        if source is None:
            return BranchUpdate(updated=False)
        merge = self._git(clone, "rev-parse", f"origin/{onto}").strip()
        if replaced is not None:
            merge = self._replacing(repo, clone, source, merge, replaced)
        if self._is_ancestor(clone, merge, source):
            return BranchUpdate(updated=False)
        with tempfile.TemporaryDirectory(prefix="update-") as tmp:
            path = Path(tmp) / "wt"
            self._git(clone, "worktree", "add", "--detach", str(path), source)
            try:
                tip = self._git(path, "rev-parse", "HEAD").strip()
                if files := self._merge(path, merge):
                    conflict = MergeConflict(onto=onto, merge=merge, files=files)
                    return BranchUpdate(updated=False, conflict=conflict)
                head = self._git(path, "rev-parse", "HEAD").strip()
                if source != branch:
                    self._git(path, "push", "origin", f"HEAD:refs/heads/{branch}")
            finally:
                self._git(clone, "worktree", "remove", "--force", str(path))
        self._move_local_branch(clone, branch, tip, head)
        if source == branch:
            return BranchUpdate(updated=True)
        return BranchUpdate(updated=True, head_sha=head, replaced_sha=tip)

    def branch_holds(self, repo: str, branch: str, commit: str) -> bool:
        """Whether `commit` is in `branch`'s history, read as an update reads it."""
        clone = self.ensure_clone(repo)
        self.fetch(repo)
        source = self._source(clone, branch)
        return source is not None and self._is_ancestor(clone, commit, source)

    def _source(self, clone: Path, branch: str) -> str | None:
        """Return the ref an update of `branch` starts from, None if it has none.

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

    def _replacing(
        self, repo: str, clone: Path, source: str, onto_sha: str, number: int
    ) -> str:
        """Return the commit whose merge into `source` puts `onto_sha` under it.

        `source` was built on the branch of pull request `number`, of which it holds
        the history up to their merge base outside `onto_sha`. The commit has
        `onto_sha`'s files, and that base and `onto_sha` as parents, so merging it
        takes the base as what both sides started from: the difference is what
        `source` added. A merge of `onto_sha` itself would set that work against its
        squashed or dropped copy.

        `onto_sha` itself is returned once `source` has made this replacement, or
        if `onto_sha` holds all they share.
        """
        view = self.pr_view(repo, number)
        ref = f"origin/{view.head_ref}"
        if not self._ref_exists(clone, f"refs/remotes/{ref}"):
            # Deleted on merge; GitHub keeps the commit for the pull request.
            ref = view.head_sha
            if not self._has_commit(clone, ref):
                self._git(clone, "fetch", "--no-write-fetch-head", "origin", ref)
        # Two where both branches merged the base branch: its own is not the old one.
        bases = self._git(clone, "merge-base", "--all", source, ref).split()
        own = [sha for sha in bases if not self._is_ancestor(clone, sha, onto_sha)]
        if not own:
            return onto_sha
        base = own[0]
        marker = f"Replaces-base: {base}"
        if self._git(clone, "log", "-1", "--format=%H", f"--grep=^{marker}$", source):
            return onto_sha
        message = f"Replace the base branch {view.head_ref}\n\n{marker}"
        parents = ["-p", onto_sha, "-p", base]
        tree = f"{onto_sha}^{{tree}}"
        return self._git(clone, "commit-tree", tree, *parents, "-m", message).strip()

    def _merge(self, path: Path, commit: str) -> list[str]:
        """Merge `commit` into the worktree's HEAD; return the conflicts, or `[]`.

        A conflict is aborted. A merge that fails for another reason is a
        `GitHubError`.
        """
        command = ["git", "-C", str(path), "merge", "--no-edit", commit]
        merge = _completed(command, self._git_timeout_s)
        if merge.returncode == 0:
            return []
        conflicts = self._git(path, "diff", "--name-only", "--diff-filter=U").split()
        if not conflicts:
            msg = f"git merge of {commit} failed: {merge.stderr}"
            raise GitHubError(msg)
        self._git(path, "merge", "--abort")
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

    def _checkout_branch(self, path: Path, clone: Path, branch: str, base: str) -> None:
        """Check `branch` out in the existing worktree, keeping local commits."""
        if self._ref_exists(clone, f"refs/heads/{branch}"):
            self._git(path, "checkout", branch)
        elif self._ref_exists(clone, f"refs/remotes/origin/{branch}"):
            self._git(path, "checkout", "--track", "-b", branch, f"origin/{branch}")
        else:
            self._git(path, "checkout", "--no-track", "-b", branch, f"origin/{base}")

    def _add_branch_worktree(
        self, path: Path, clone: Path, branch: str, base: str
    ) -> None:
        """Add a worktree on `branch`, keeping any local commits on it.

        A missing local branch is created tracking origin's copy if it has one,
        else from the base.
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
                f"origin/{base}",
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
