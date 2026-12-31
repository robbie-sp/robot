import fcntl
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from core.tools.github import GhCli

AGENT_NAME = "agent-fake"
AGENT_EMAIL = "agent-fake@example.test"
GIT_IDENTITY = ["-c", "user.name=fake", "-c", "user.email=fake@localhost"]
COMMENT_KINDS = ("pr_comment", "review_comment", "review")


def _git(*args: str, cwd: Path | None = None) -> None:
    subprocess.run(
        ["git", *GIT_IDENTITY, *args], check=True, capture_output=True, cwd=cwd
    )


class FakeGitHub:
    """A fake GitHub: bare repos on disk, PR state in `state.json`, a fake `gh`.

    The `gh` script in `bin/` reads and writes the same `state.json` under
    `FAKE_GH_ROOT`; this class is the test's side of that file.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self._state_path = root / "state.json"
        self._lock_path = root / "state.lock"
        self._state_path.write_text(
            json.dumps({"repos": {}, "next_comment_id": 1, "next_check_id": 1})
        )

    @property
    def remote_template(self) -> str:
        """The `git_remote_template` that clones from this fake's bare repos."""
        return f"file://{self.root}/remotes/" + "{repo}.git"

    @property
    def bin_dir(self) -> Path:
        """The directory holding the fake `gh`."""
        return Path(__file__).parent / "bin"

    def env(self) -> dict[str, str]:
        """Environment variables that put the fake `gh` first on `PATH`."""
        return {
            "PATH": f"{self.bin_dir}{os.pathsep}{os.environ['PATH']}",
            "FAKE_GH_ROOT": str(self.root),
        }

    def tool(
        self, runtime_dir: Path, gh_timeout_s: int = 120, git_timeout_s: int = 600
    ) -> GhCli:
        """A `GhCli` that runs the fake `gh` and clones from the bare repos."""
        return GhCli(
            runtime_dir,
            gh_bin=str(self.bin_dir / "gh"),
            remote_template=self.remote_template,
            git_name=AGENT_NAME,
            git_email=AGENT_EMAIL,
            gh_timeout_s=gh_timeout_s,
            git_timeout_s=git_timeout_s,
        )

    def create_repo(self, repo: str, files: dict[str, str]) -> None:
        """Create the bare repo with an initial commit of `files` on `main`."""
        bare = self.root / "remotes" / f"{repo}.git"
        bare.parent.mkdir(parents=True, exist_ok=True)
        _git("init", "--bare", "--initial-branch=main", str(bare))
        with tempfile.TemporaryDirectory() as seed:
            seed_dir = Path(seed)
            _git("init", "--initial-branch=main", str(seed_dir))
            for name, content in ({"AGENTS.md": "rules\n"} | files).items():
                file = seed_dir / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(content)
            _git("add", "-A", cwd=seed_dir)
            _git("commit", "-m", "Initial commit", cwd=seed_dir)
            _git("push", str(bare), "main", cwd=seed_dir)
        with self._locked() as state:
            state["repos"][repo] = {"next_number": 1, "prs": {}}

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
        """Add a comment, review comment or review to a pull request."""
        if kind not in COMMENT_KINDS:
            msg = f"unknown comment kind {kind}"
            raise ValueError(msg)
        with self._locked() as state:
            comment_id = state["next_comment_id"]
            state["next_comment_id"] += 1
            state["repos"][repo]["prs"][str(number)]["comments"].append(
                {
                    "id": comment_id,
                    "kind": kind,
                    "author": author,
                    "body": body,
                    "path": path,
                    "line": line,
                }
            )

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
        suite: int = 1,
    ) -> int:
        """Add a check run on the PR's head commit, and return its id.

        With no `conclusion` it is still in progress.
        """
        head = self._tip(repo, self.pr(repo, number)["head"])
        with self._locked() as state:
            run_id = state["next_check_id"]
            state["next_check_id"] += 1
            state["repos"][repo]["prs"][str(number)]["checks"].append(
                {
                    "id": run_id,
                    "sha": head,
                    "name": name,
                    "app": app,
                    "status": "in_progress" if conclusion is None else "completed",
                    "conclusion": conclusion,
                    "title": title,
                    "summary": summary,
                    "text": text,
                    "suite": suite,
                }
            )
        return run_id

    def add_branch_check(  # noqa: PLR0913
        self,
        repo: str,
        branch: str,
        name: str,
        conclusion: str | None = None,
        *,
        app: str = "github-actions",
        suite: int = 1,
    ) -> None:
        """Add a check run on the branch's latest commit.

        With no `conclusion` it is still in progress.
        """
        sha = self._tip(repo, branch)
        with self._locked() as state:
            run_id = state["next_check_id"]
            state["next_check_id"] += 1
            state["repos"][repo].setdefault("branch_checks", []).append(
                {
                    "id": run_id,
                    "sha": sha,
                    "name": name,
                    "app": app,
                    "status": "in_progress" if conclusion is None else "completed",
                    "conclusion": conclusion,
                    "title": "",
                    "summary": "",
                    "text": "",
                    "suite": suite,
                }
            )

    def add_suite(
        self,
        repo: str,
        branch: str,
        suite: int,
        status: str,
        conclusion: str | None = None,
    ) -> None:
        """Say how a check suite of the branch's latest commit stands.

        A suite not added here is as its runs are: in progress while one is,
        with no conclusion.
        """
        sha = self._tip(repo, branch)
        with self._locked() as state:
            suites = state["repos"][repo].setdefault("suites", {})
            suites.setdefault(sha, {})[str(suite)] = {
                "status": status,
                "conclusion": conclusion,
            }

    def _tip(self, repo: str, branch: str) -> str:
        bare = self.root / "remotes" / f"{repo}.git"
        head = subprocess.run(
            ["git", "--git-dir", str(bare), "rev-parse", f"refs/heads/{branch}"],
            check=True,
            capture_output=True,
            text=True,
        )
        return head.stdout.strip()

    def complete_check(
        self, repo: str, number: int, run_id: int, conclusion: str
    ) -> None:
        """Complete the in-progress check run `run_id` with `conclusion`."""
        with self._locked() as state:
            checks = state["repos"][repo]["prs"][str(number)]["checks"]
            (check,) = [c for c in checks if c["id"] == run_id]
            check["status"] = "completed"
            check["conclusion"] = conclusion

    def set_mergeable(self, repo: str, number: int, mergeable: str) -> None:
        """Set what GitHub reports: `mergeable`, `conflicting` or `unknown`."""
        with self._locked() as state:
            state["repos"][repo]["prs"][str(number)]["mergeable"] = mergeable

    def merge_on_github(self, repo: str, number: int, by: str) -> None:
        """Mark a pull request merged by `by`, as if done in the web UI."""
        with self._locked() as state:
            pr = state["repos"][repo]["prs"][str(number)]
            pr["state"] = "merged"
            pr["merged_by"] = by

    def close_on_github(self, repo: str, number: int) -> None:
        """Close a pull request, as if done in the web UI."""
        subprocess.run(
            [str(self.bin_dir / "gh"), "pr", "close", str(number), "-R", repo],
            check=True,
            capture_output=True,
            env=os.environ | self.env(),
        )

    def report_rename(self, repo: str, number: int, old: str, new: str) -> None:
        """Make a pull request's file list report only `old` renamed to `new`."""
        with self._locked() as state:
            state["repos"][repo]["prs"][str(number)]["files"] = [
                {"filename": new, "previous_filename": old}
            ]

    def refuse_next_merge(self, error: str) -> None:
        """Make the next `gh pr merge` fail with `error`, leaving the PR open."""
        with self._locked() as state:
            state["refuse_next_merge"] = error

    def pr(self, repo: str, number: int) -> dict[str, Any]:
        """Return a pull request's stored state."""
        with self._locked() as state:
            return state["repos"][repo]["prs"][str(number)]

    def _locked(self) -> _LockedState:
        return _LockedState(self._state_path, self._lock_path)


class _LockedState:
    """Context manager: lock `state.json`, yield it, write it back on exit."""

    def __init__(self, state_path: Path, lock_path: Path) -> None:
        self._state_path = state_path
        self._lock_path = lock_path

    def __enter__(self) -> dict[str, Any]:
        self._lock_file = self._lock_path.open("w")
        fcntl.flock(self._lock_file, fcntl.LOCK_EX)
        self._state = json.loads(self._state_path.read_text())
        return self._state

    def __exit__(self, *exc: object) -> None:
        if exc[0] is None:
            self._state_path.write_text(json.dumps(self._state))
        self._lock_file.close()
