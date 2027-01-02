import json
import os
import shutil
import subprocess
import threading
import time

import pytest
from fakes.github_state import AGENT_EMAIL, AGENT_NAME
from github_support import git, open_pr

from core.tools.github import GitHubError

REPO = "robbie-sp/robot"


def test_clone_is_created_once_under_runtime(tmp_path, tool):
    clone = tool.ensure_clone(REPO)
    assert clone == tmp_path / "runtime" / "repos" / "robbie-sp" / "robot"
    assert (clone / "README.md").read_text() == "hello\n"
    assert tool.ensure_clone(REPO) == clone


def test_worktree_create_and_reuse(tmp_path, tool):
    path = tmp_path / "wt"
    tool.ensure_worktree(REPO, path, "dev/p/1-one", "origin/main")
    assert git(path, "branch", "--show-current") == "dev/p/1-one"
    (path / "scratch.txt").write_text("keep\n")
    tool.ensure_worktree(REPO, path, "dev/p/1-one", "origin/main")
    assert git(path, "branch", "--show-current") == "dev/p/1-one"
    assert (path / "scratch.txt").read_text() == "keep\n"


def test_worktree_detached_is_reset_to_base(tmp_path, tool):
    path = tmp_path / "wt"
    tool.ensure_worktree(REPO, path, None, "origin/main")
    assert git(path, "branch", "--show-current") == ""
    (path / "README.md").write_text("dirty\n")
    tool.ensure_worktree(REPO, path, None, "origin/main")
    assert (path / "README.md").read_text() == "hello\n"
    assert git(path, "rev-parse", "HEAD") == git(path, "rev-parse", "origin/main")


def test_worktree_tracks_branch_that_exists_on_origin(tmp_path, fake_github, tool):
    open_pr(fake_github, tool, REPO, tmp_path / "first", "dev/p/1-one", {"a.txt": "a"})
    git(
        tool.ensure_clone(REPO),
        "worktree",
        "remove",
        "--force",
        str(tmp_path / "first"),
    )
    second = tmp_path / "second"
    tool.ensure_worktree(REPO, second, "dev/p/1-one", "origin/main")
    assert (second / "a.txt").read_text() == "a"
    assert git(second, "rev-parse", "--abbrev-ref", "@{upstream}") == (
        "origin/dev/p/1-one"
    )


def test_worktree_keeps_unpushed_local_commits(tmp_path, fake_github, tool):
    first = tmp_path / "first"
    open_pr(fake_github, tool, REPO, first, "dev/p/1-one", {"a.txt": "a"})
    (first / "local.txt").write_text("local\n")
    git(first, "add", "-A")
    git(first, "commit", "-m", "local only")
    local_head = git(first, "rev-parse", "HEAD")
    git(tool.ensure_clone(REPO), "worktree", "remove", "--force", str(first))

    second = tmp_path / "second"
    tool.ensure_worktree(REPO, second, "dev/p/1-one", "origin/main")

    assert git(second, "rev-parse", "HEAD") == local_head
    assert (second / "local.txt").read_text() == "local\n"


def test_worktree_removed_outside_git_is_recreated(tmp_path, tool):
    path = tmp_path / "wt"
    tool.ensure_worktree(REPO, path, "dev/p/1-one", "origin/main")
    shutil.rmtree(path)
    tool.ensure_worktree(REPO, path, "dev/p/1-one", "origin/main")
    assert git(path, "branch", "--show-current") == "dev/p/1-one"


def test_detached_worktree_removed_outside_git_is_recreated(tmp_path, tool):
    path = tmp_path / "wt"
    tool.ensure_worktree(REPO, path, None, "origin/main")
    shutil.rmtree(path)
    tool.ensure_worktree(REPO, path, None, "origin/main")
    assert (path / "README.md").read_text() == "hello\n"


def test_commit_in_worktree_uses_configured_identity(tmp_path, tool):
    path = tmp_path / "wt"
    tool.ensure_worktree(REPO, path, "dev/p/1-one", "origin/main")
    empty_home = tmp_path / "empty-home"
    empty_home.mkdir()
    (path / "new.txt").write_text("new\n")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(empty_home),
        "XDG_CONFIG_HOME": str(empty_home),
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    for args in (["add", "-A"], ["commit", "-m", "agent work"]):
        subprocess.run(
            ["git", "-C", str(path), *args],
            check=True,
            capture_output=True,
            env=env,
        )
    assert git(path, "log", "-1", "--format=%an <%ae>") == (
        f"{AGENT_NAME} <{AGENT_EMAIL}>"
    )


def test_pr_roundtrip(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x.txt": "x\n"}
    )
    state = tool.pr_view(REPO, number)
    assert state.state == "open"
    assert state.head_ref == "dev/p/1-one"
    assert state.base_ref == "main"
    assert state.merged_by is None
    assert state.url == f"https://github.com/{REPO}/pull/{number}"
    assert tool.pr_files(REPO, number) == ["x.txt"]

    tool.pr_merge(REPO, number, "squash")

    merged = tool.pr_view(REPO, number)
    assert merged.state == "merged"
    assert merged.merged_by == "robbie-sp"
    assert tool.pr_files(REPO, number) == ["x.txt"]
    tool.fetch(REPO)
    clone = tool.ensure_clone(REPO)
    assert git(clone, "show", "origin/main:x.txt") == "x"
    branches = git(clone, "branch", "-r", "--list", "origin/dev/*")
    assert branches == ""


def test_pr_merge_refuses_a_head_other_than_the_one_given(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    with pytest.raises(GitHubError, match="Head branch was modified"):
        tool.pr_merge(REPO, number, "squash", head_sha="0" * 40)

    head = tool.pr_view(REPO, number).head_sha
    tool.pr_merge(REPO, number, "squash", head_sha=head)
    assert tool.pr_view(REPO, number).state == "merged"


def test_pr_close(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    tool.pr_close(REPO, number)
    assert tool.pr_view(REPO, number).state == "closed"


def test_pr_state_follows_github_side_changes(tmp_path, fake_github, tool):
    merged = open_pr(fake_github, tool, REPO, tmp_path / "a", "dev/p/1-a", {"a": "a"})
    closed = open_pr(fake_github, tool, REPO, tmp_path / "b", "dev/p/2-b", {"b": "b"})
    fake_github.merge_on_github(REPO, merged, "someone")
    fake_github.close_on_github(REPO, closed)
    assert tool.pr_view(REPO, merged).merged_by == "someone"
    assert tool.pr_view(REPO, merged).state == "merged"
    assert tool.pr_view(REPO, closed).state == "closed"
    assert fake_github.pr(REPO, closed)["state"] == "closed"


def test_comments_external_ids(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    fake_github.add_comment(REPO, number, "alice", "looks odd")
    fake_github.add_comment(
        REPO, number, "bob", "rename", kind="review_comment", path="x", line=3
    )
    fake_github.add_comment(REPO, number, "carol", "overall fine", kind="review")
    fake_github.add_comment(REPO, number, "dave", "", kind="review")

    comments = tool.pr_comments(REPO, number)

    assert [(c.kind, c.author, c.body, c.path, c.line) for c in comments] == [
        ("pr_comment", "alice", "looks odd", None, None),
        ("review_comment", "bob", "rename", "x", 3),
        ("review", "carol", "overall fine", None, None),
    ]
    prefixes = [c.external_id.split(":")[0] for c in comments]
    assert prefixes == ["issue-comment", "review-comment", "review"]
    assert len({c.external_id for c in comments}) == 3
    assert all(c.url.startswith(f"https://github.com/{REPO}/pull/") for c in comments)


def test_gh_failure_raises(tool):
    with pytest.raises(GitHubError, match="no pull requests found"):
        tool.pr_view(REPO, 99)


def test_merge_of_merged_pr_raises(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    tool.pr_merge(REPO, number, "squash")
    with pytest.raises(GitHubError, match="already merged"):
        tool.pr_merge(REPO, number, "squash")


def test_git_failure_raises(tmp_path, tool):
    with pytest.raises(GitHubError):
        tool.ensure_clone("robbie-sp/missing")


def test_fake_github_hosts_two_repos_under_one_owner(tmp_path, fake_github, tool):
    fake_github.create_repo("robbie-sp/other", {"o.txt": "o\n"})
    clone = tool.ensure_clone("robbie-sp/other")
    assert (clone / "o.txt").read_text() == "o\n"


def test_fake_refuses_the_next_merge_once(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    fake_github.refuse_next_merge("merge conflict in x")
    with pytest.raises(GitHubError, match="merge conflict in x"):
        tool.pr_merge(REPO, number, "squash")
    assert tool.pr_view(REPO, number).state == "open"
    tool.pr_merge(REPO, number, "squash")
    assert tool.pr_view(REPO, number).state == "merged"


def test_pr_files_reads_every_page_of_the_files_api(tmp_path, fake_github, tool):
    """`gh pr view --json files` stops at 100 files; the REST API paginates."""
    number = open_pr(
        fake_github,
        tool,
        REPO,
        tmp_path / "wt",
        "dev/p/1-one",
        {"apps/a.py": "a\n", "platform/b.py": "b\n"},
    )
    listed = subprocess.run(
        [
            str(fake_github.bin_dir / "gh"),
            "api",
            "--paginate",
            f"repos/{REPO}/pulls/{number}/files",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert [f["filename"] for f in json.loads(listed.stdout)] == [
        "apps/a.py",
        "platform/b.py",
    ]
    assert tool.pr_files(REPO, number) == ["apps/a.py", "platform/b.py"]


def test_hanging_gh_times_out(tmp_path, fake_github, monkeypatch):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    tool = fake_github.tool(tmp_path / "runtime", gh_timeout_s=1)
    monkeypatch.setenv("FAKE_GH_HANG_S", "30")
    with pytest.raises(GitHubError, match="timed out after 1s"):
        tool.pr_view(REPO, 1)


def test_hanging_git_times_out(tmp_path, fake_github, monkeypatch):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    hanging_git = tmp_path / "bin" / "git"
    hanging_git.parent.mkdir()
    hanging_git.write_text("#!/bin/sh\nexec sleep 30\n")
    hanging_git.chmod(0o755)
    monkeypatch.setenv("PATH", f"{hanging_git.parent}{os.pathsep}{os.environ['PATH']}")
    tool = fake_github.tool(tmp_path / "runtime", git_timeout_s=1)
    with pytest.raises(GitHubError, match="timed out after 1s"):
        tool.ensure_clone(REPO)


def test_timed_out_clone_leaves_no_half_clone_to_reuse(
    tmp_path, fake_github, monkeypatch
):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    real_path = os.environ["PATH"]
    half_cloning_git = tmp_path / "bin" / "git"
    half_cloning_git.parent.mkdir()
    half_cloning_git.write_text(
        "#!/bin/sh\nfor destination; do :; done\n"
        'mkdir -p "$destination"\nexec sleep 30\n'
    )
    half_cloning_git.chmod(0o755)
    monkeypatch.setenv("PATH", f"{half_cloning_git.parent}{os.pathsep}{real_path}")
    tool = fake_github.tool(tmp_path / "runtime", git_timeout_s=1)
    with pytest.raises(GitHubError, match="timed out after 1s"):
        tool.ensure_clone(REPO)
    monkeypatch.setenv("PATH", real_path)
    clone = tool.ensure_clone(REPO)
    configured = subprocess.run(
        ["git", "-C", str(clone), "config", "user.name"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert configured.stdout.strip() == AGENT_NAME


def test_timed_out_git_leaves_no_process_behind(tmp_path, fake_github, monkeypatch):
    fake_github.create_repo(REPO, {"README.md": "hello\n"})
    grandchild_pid_file = tmp_path / "grandchild.pid"
    hanging_git = tmp_path / "bin" / "git"
    hanging_git.parent.mkdir()
    hanging_git.write_text(
        f"#!/bin/sh\nsleep 30 &\necho $! > {grandchild_pid_file}\nwait\n"
    )
    hanging_git.chmod(0o755)
    monkeypatch.setenv("PATH", f"{hanging_git.parent}{os.pathsep}{os.environ['PATH']}")
    tool = fake_github.tool(tmp_path / "runtime", git_timeout_s=1)
    with pytest.raises(GitHubError, match="timed out after 1s"):
        tool.ensure_clone(REPO)
    grandchild_pid = int(grandchild_pid_file.read_text())
    for _ in range(50):
        try:
            os.kill(grandchild_pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail("the timed-out git's grandchild is still running")


def test_prompts_disabled(tmp_path, tool, monkeypatch):
    env_log = tmp_path / "gh-env.json"
    monkeypatch.setenv("FAKE_GH_ENV_LOG", str(env_log))
    with pytest.raises(GitHubError, match="no pull requests found"):
        tool.pr_view(REPO, 99)
    recorded = json.loads(env_log.read_text())
    assert recorded["GIT_TERMINAL_PROMPT"] == "0"
    assert recorded["GH_PROMPT_DISABLED"] == "1"


def test_pr_view_reports_head_commit_and_mergeability(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x\n"}
    )
    state = tool.pr_view(REPO, number)
    assert state.head_sha == git(tmp_path / "wt", "rev-parse", "HEAD")
    assert state.mergeable == "mergeable"
    for reported in ("conflicting", "unknown"):
        fake_github.set_mergeable(REPO, number, reported)
        assert tool.pr_view(REPO, number).mergeable == reported


def test_pr_view_reports_the_description_and_reads_null_as_empty(
    tmp_path, fake_github, tool, monkeypatch
):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x\n"}
    )
    assert tool.pr_view(REPO, number).body == "B"

    real = tool._gh_json

    def null_body(*args):
        return {**real(*args), "body": None}

    monkeypatch.setattr(tool, "_gh_json", null_body)
    assert tool.pr_view(REPO, number).body == ""


def test_pr_checks_map_conclusions_and_cut_output(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x\n"}
    )
    other = open_pr(
        fake_github, tool, REPO, tmp_path / "wt2", "dev/p/2-two", {"y": "y"}
    )
    fake_github.add_check(REPO, other, "elsewhere", "failure")
    failed = fake_github.add_check(
        REPO,
        number,
        "lint",
        "failure",
        app="actions",
        title="2 errors",
        summary="E1\nE2",
        text="t" * 5000,
    )
    fake_github.add_check(REPO, number, "tests", "success")
    fake_github.add_check(REPO, number, "docs", "skipped")
    fake_github.add_check(REPO, number, "slow")
    fake_github.add_check(REPO, number, "timeout", "timed_out")

    checks = tool.pr_checks(REPO, number)

    assert [(c.name, c.state) for c in checks] == [
        ("lint", "fail"),
        ("tests", "pass"),
        ("docs", "pass"),
        ("slow", "pending"),
        ("timeout", "fail"),
    ]
    lint = checks[0]
    assert (lint.run_id, lint.app) == (failed, "actions")
    assert lint.url == f"https://github.com/{REPO}/actions/runs/{failed}"
    assert lint.output.startswith("2 errors\n\nE1\nE2\n\nttt")
    assert len(lint.output) == 4000


CANCELLED_SUITE = [
    ("lint", "cancelled", 2),
    ("tests", "cancelled", 2),
    ("gate", "failure", 2),
]
KEPT = [("lint", "fail"), ("tests", "fail"), ("gate", "fail")]


@pytest.mark.parametrize(
    ("others", "expected"),
    [
        pytest.param(
            [("lint", 1), ("tests", 1), ("gate", 1)],
            [("lint", "pass"), ("tests", "pass"), ("gate", "pass")],
            id="replaced-run-is-dropped",
        ),
        pytest.param(
            [("lint", 1)], [*KEPT, ("lint", "pass")], id="partly-replaced-run-is-kept"
        ),
        pytest.param(
            [("lint", 1), ("tests", 1)],
            [*KEPT, ("lint", "pass"), ("tests", "pass")],
            id="failed-job-the-replacement-lacks-is-kept",
        ),
        pytest.param(
            [("lint", 1), ("tests", 3), ("gate", 3)],
            [*KEPT, ("lint", "pass"), ("tests", "pass"), ("gate", "pass")],
            id="names-split-over-two-suites-are-kept",
        ),
        pytest.param(
            [("lint", 1), ("tests", 1, None)],
            [("lint", "pass"), ("tests", "pending")],
            id="running-replacement-without-gate-yet-drops-the-run",
        ),
        pytest.param(
            [("lint", 1, None)],
            [*KEPT, ("lint", "pending")],
            id="running-run-lacking-a-cancelled-job-is-kept",
        ),
    ],
)
def test_pr_checks_drop_a_cancelled_suite_another_suite_replaced(
    tmp_path, fake_github, tool, others, expected
):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x\n"}
    )
    for name, conclusion, suite in CANCELLED_SUITE:
        fake_github.add_check(REPO, number, name, conclusion, suite=suite)
    for name, suite, *running in others:
        conclusion = running[0] if running else "success"
        fake_github.add_check(REPO, number, name, conclusion, suite=suite)

    checks = tool.pr_checks(REPO, number)

    assert [(c.name, c.state) for c in checks] == expected


@pytest.mark.parametrize(
    ("conclusion", "app"),
    [
        pytest.param("cancelled", "github-actions", id="two-cancelled-suites"),
        pytest.param("success", "other-ci", id="same-name-from-another-app"),
    ],
)
def test_pr_checks_keep_a_cancelled_suite_nothing_replaced(
    tmp_path, fake_github, tool, conclusion, app
):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x\n"}
    )
    fake_github.add_check(REPO, number, "lint", "cancelled", suite=1)
    fake_github.add_check(REPO, number, "lint", conclusion, suite=2, app=app)

    checks = tool.pr_checks(REPO, number)

    assert len(checks) == 2
    assert checks[0].state == "fail"


def _commit_on(tool, wt, branch, base, files, *, push_to=None):  # noqa: PLR0913
    """Commit `files` in a worktree on `branch` (from `base`) and push it."""
    tool.ensure_worktree(REPO, wt, branch, f"origin/{base}")
    for name, content in files.items():
        (wt / name).write_text(content)
    git(wt, "add", "-A")
    git(wt, "commit", "-m", f"work on {branch}")
    git(wt, "push", "-u", "origin", f"{branch}:{push_to or branch}")
    return git(wt, "rev-parse", "HEAD")


def _stack(tmp_path, tool):
    """Branch `dev/p/1-a` on main and `dev/p/2-b` on it; return A's tip."""
    a_tip = _commit_on(tool, tmp_path / "a", "dev/p/1-a", "main", {"a.txt": "a\n"})
    _commit_on(tool, tmp_path / "b", "dev/p/2-b", "dev/p/1-a", {"b.txt": "b\n"})
    return a_tip


def _remote(tool, ref, path=None):
    clone = tool.ensure_clone(REPO)
    git(clone, "fetch", "origin")
    return (
        git(clone, "show", f"origin/{ref}:{path}")
        if path
        else git(clone, "rev-parse", f"origin/{ref}")
    )


def test_rebase_branch_clean_pushes_with_lease(tmp_path, tool):
    a_tip = _stack(tmp_path, tool)
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    result = tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)

    assert result.conflicts == []
    assert result.base_sha == _remote(tool, "main")
    clone = tool.ensure_clone(REPO)
    git(clone, "fetch", "origin")
    assert git(clone, "merge-base", "origin/main", "origin/dev/p/2-b") == (
        result.base_sha
    )
    assert _remote(tool, "dev/p/2-b", "b.txt") == "b"
    assert _remote(tool, "dev/p/2-b", "m.txt") == "m"
    tree = git(clone, "ls-tree", "--name-only", "origin/dev/p/2-b").split()
    assert "a.txt" not in tree
    assert "rebase-" not in git(clone, "worktree", "list")
    assert git(tmp_path / "b", "branch", "--show-current") == "dev/p/2-b"


def test_rebase_branch_conflict_aborts_and_pushes_nothing(tmp_path, tool):
    a_tip = _stack(tmp_path, tool)
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"b.txt": "other\n"}, push_to="main"
    )
    before = _remote(tool, "dev/p/2-b")

    result = tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)

    assert result.conflicts == ["b.txt"]
    assert result.base_sha == _remote(tool, "main")
    assert _remote(tool, "dev/p/2-b") == before
    clone = tool.ensure_clone(REPO)
    assert "rebase-" not in git(clone, "worktree", "list")


def test_rebase_branch_refuses_a_moved_remote_branch(tmp_path, tool, monkeypatch):
    a_tip = _stack(tmp_path, tool)
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )
    clone = tool.ensure_clone(REPO)
    real = tool._git

    def moved_before_push(path, *args):
        if args[0] == "push":
            _commit_on(tool, tmp_path / "c", "dev/p/2-b", "main", {"c.txt": "c\n"})
        return real(path, *args)

    monkeypatch.setattr(tool, "_git", moved_before_push)
    with pytest.raises(GitHubError):
        tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)
    assert clone.exists()


def test_pr_set_base(tmp_path, fake_github, tool):
    number = open_pr(
        fake_github, tool, REPO, tmp_path / "wt", "dev/p/1-one", {"x": "x"}
    )
    open_pr(fake_github, tool, REPO, tmp_path / "zero", "dev/p/0-zero", {"z": "z"})
    tool.pr_set_base(REPO, number, "dev/p/0-zero")
    assert tool.pr_view(REPO, number).base_ref == "dev/p/0-zero"


def _stacked_prs(tmp_path, fake_github, tool):
    """Open a PR and one based on its branch; return their numbers."""
    lower = open_pr(
        fake_github, tool, REPO, tmp_path / "low", "dev/p/1-low", {"l": "l"}
    )
    upper = open_pr(fake_github, tool, REPO, tmp_path / "up", "dev/p/2-up", {"u": "u"})
    tool.pr_set_base(REPO, upper, "dev/p/1-low")
    return lower, upper


def test_open_prs_onto_lists_the_open_prs_based_on_a_branch(
    tmp_path, fake_github, tool
):
    _lower, upper = _stacked_prs(tmp_path, fake_github, tool)
    assert tool.open_prs_onto(REPO, "dev/p/1-low") == [upper]
    tool.pr_close(REPO, upper)
    assert tool.open_prs_onto(REPO, "dev/p/1-low") == []


def test_a_pr_closed_by_its_base_branchs_deletion_is_told_apart_and_reopened(
    tmp_path, fake_github, tool
):
    lower, upper = _stacked_prs(tmp_path, fake_github, tool)
    tool.pr_merge(REPO, lower, "squash")

    assert tool.pr_view(REPO, upper).state == "closed"
    assert tool.pr_closed_with_base(REPO, upper)

    tool.pr_reopen(REPO, upper)
    assert tool.pr_view(REPO, upper).state == "open"
    # The owner closes it later: the deletion is still in the timeline.
    fake_github.close_on_github(REPO, upper)
    assert not tool.pr_closed_with_base(REPO, upper)


def test_a_pr_force_pushed_while_closed_cannot_be_reopened(tmp_path, fake_github, tool):
    lower, upper = _stacked_prs(tmp_path, fake_github, tool)
    fork = git(tool.ensure_clone(REPO), "rev-parse", "origin/main")
    tool.pr_merge(REPO, lower, "squash")
    tool.rebase_branch(REPO, "dev/p/2-up", "main", fork)

    with pytest.raises(GitHubError, match="Could not open the pull request"):
        tool.pr_reopen(REPO, upper)


def test_rebase_branch_moves_the_local_branch_of_its_worktree(tmp_path, tool):
    a_tip = _stack(tmp_path, tool)
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    result = tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)

    worktree = tmp_path / "b"
    assert git(worktree, "rev-parse", "HEAD") == _remote(tool, "dev/p/2-b")
    assert (worktree / "m.txt").read_text() == "m\n"
    assert result.conflicts == []


def test_rebase_branch_leaves_a_dirty_worktree(tmp_path, tool):
    a_tip = _stack(tmp_path, tool)
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )
    (tmp_path / "b" / "scratch.txt").write_text("wip\n")
    before = git(tmp_path / "b", "rev-parse", "HEAD")

    tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)

    assert git(tmp_path / "b", "rev-parse", "HEAD") == before
    assert (tmp_path / "b" / "scratch.txt").exists()


def test_rebase_branch_that_was_never_pushed_follows_its_local_ref(tmp_path, tool):
    a_tip = _commit_on(tool, tmp_path / "a", "dev/p/1-a", "main", {"a.txt": "a\n"})
    tool.ensure_worktree(REPO, tmp_path / "b", "dev/p/2-b", "origin/dev/p/1-a")
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    result = tool.rebase_branch(REPO, "dev/p/2-b", "main", a_tip)

    assert result.conflicts == []
    assert git(tmp_path / "b", "rev-parse", "HEAD") == result.base_sha
    assert (
        git(tool.ensure_clone(REPO), "branch", "-r", "--list", "origin/dev/p/2-b") == ""
    )


def test_rebase_branch_that_exists_nowhere_is_left_alone(tmp_path, tool):
    result = tool.rebase_branch(REPO, "dev/p/9-none", "main", "abc")
    assert result.conflicts == []
    assert result.base_sha == _remote(tool, "main")


def test_rebase_branch_refuses_a_base_not_in_its_history(tmp_path, tool):
    _stack(tmp_path, tool)
    with pytest.raises(GitHubError, match="not in the history"):
        tool.rebase_branch(REPO, "dev/p/2-b", "main", "0" * 40)


def test_branch_tip_is_origins_after_a_push_from_elsewhere(tmp_path, tool):
    _stack(tmp_path, tool)
    other = tmp_path / "other"
    git(tmp_path, "clone", str(tool.ensure_clone(REPO)), str(other))
    origin = git(tool.ensure_clone(REPO), "remote", "get-url", "origin")
    git(other, "push", origin, "origin/main:refs/heads/dev/p/3-c")

    assert tool.branch_tip(REPO, "dev/p/3-c") == _remote(tool, "main")


def test_branch_tip_of_a_branch_not_on_origin_is_an_error(tool):
    with pytest.raises(GitHubError):
        tool.branch_tip(REPO, "dev/p/9-none")


def test_fork_point_is_the_held_candidate_nearest_the_tip(tmp_path, tool):
    """The older one comes first when the branch beneath was reset back to it."""
    older = _remote(tool, "main")
    a_tip = _stack(tmp_path, tool)

    assert tool.fork_point(REPO, "dev/p/2-b", [older, a_tip]) == a_tip


def test_fork_point_passes_over_candidates_the_branch_does_not_hold(tmp_path, tool):
    a_tip = _stack(tmp_path, tool)
    main = _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    assert tool.fork_point(REPO, "dev/p/2-b", [main, "0" * 40, a_tip]) == a_tip


def test_fork_point_reads_the_local_branch_of_one_never_pushed(tmp_path, tool):
    a_tip = _commit_on(tool, tmp_path / "a", "dev/p/1-a", "main", {"a.txt": "a\n"})
    tool.ensure_worktree(REPO, tmp_path / "b", "dev/p/2-b", "origin/dev/p/1-a")

    assert tool.fork_point(REPO, "dev/p/2-b", ["0" * 40, a_tip]) == a_tip


def test_fork_point_of_a_branch_that_exists_nowhere_is_the_first(tool):
    assert tool.fork_point(REPO, "dev/p/9-none", ["abc", "def"]) == "abc"


def test_fork_point_with_no_candidate_held_is_an_error(tmp_path, tool):
    _stack(tmp_path, tool)
    with pytest.raises(GitHubError, match="is in the history"):
        tool.fork_point(REPO, "dev/p/2-b", ["0" * 40])


def test_a_new_branch_starts_at_the_commit_given(tmp_path, tool):
    old = _remote(tool, "main")
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    tool.ensure_worktree(REPO, tmp_path / "wt", "dev/p/1-one", old)

    assert git(tmp_path / "wt", "rev-parse", "HEAD") == old


def test_fetch_makes_remote_tracking_refs_match_the_remote(tmp_path, tool):
    wt = tmp_path / "wt"
    tip = _commit_on(tool, wt, "dev/p/1-a", "main", {"a.txt": "a\n"})
    clone = tool.ensure_clone(REPO)
    git(clone, "update-ref", "-d", "refs/remotes/origin/dev/p/1-a")
    git(clone, "update-ref", "refs/remotes/origin/main", tip)
    git(clone, "update-ref", "refs/remotes/origin/gone", tip)

    tool.fetch(REPO)

    main = git(clone, "ls-remote", "origin", "refs/heads/main").split()[0]
    assert git(clone, "rev-parse", "origin/dev/p/1-a") == tip
    assert git(clone, "rev-parse", "origin/main") == main
    assert git(clone, "branch", "-r", "--list", "origin/gone") == ""


def test_concurrent_fetches_of_a_moving_remote_all_succeed(tmp_path, tool):
    tool.ensure_clone(REPO)
    wt = tmp_path / "wt"
    errors = []

    def fetch_repeatedly():
        for _ in range(5):
            try:
                tool.fetch(REPO)
            except GitHubError as error:
                errors.append(error)

    fetchers = [threading.Thread(target=fetch_repeatedly) for _ in range(8)]
    for fetcher in fetchers:
        fetcher.start()
    for number in range(5):
        files = {"m.txt": f"{number}\n"}
        _commit_on(tool, wt, "scratch", "main", files, push_to="main")
    for fetcher in fetchers:
        fetcher.join()

    assert errors == []


def test_pr_update_branch_leaves_a_branch_level_with_its_base(
    tmp_path, tool, fake_github
):
    number = open_pr(fake_github, tool, REPO, tmp_path / "a", "dev/p/1-a", {"a": "a"})
    before = _remote(tool, "dev/p/1-a")

    assert not tool.pr_update_branch(REPO, number).updated
    assert _remote(tool, "dev/p/1-a") == before


def test_pr_update_branch_rebases_a_branch_behind_its_base(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "a", "dev/p/1-a", {"a": "a"})
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    update = tool.pr_update_branch(REPO, number)

    assert (update.updated, update.head_sha) == (True, _remote(tool, "dev/p/1-a"))
    assert _remote(tool, "dev/p/1-a", "m.txt") == "m"
    assert _remote(tool, "dev/p/1-a", "a") == "a"
    assert not tool.pr_update_branch(REPO, number).updated


def test_the_checks_of_a_commit_the_rebase_replaced_can_still_be_read(
    tmp_path, tool, fake_github
):
    number = open_pr(fake_github, tool, REPO, tmp_path / "a", "dev/p/1-a", {"a": "a"})
    fake_github.add_check(REPO, number, "gate", "success")
    before = _remote(tool, "dev/p/1-a")
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"m.txt": "m\n"}, push_to="main"
    )

    update = tool.pr_update_branch(REPO, number)

    assert update.replaced_sha == before
    assert [c.name for c in tool.commit_checks(REPO, before)] == ["gate"]
    assert tool.commit_checks(REPO, update.head_sha) == []


def test_pr_update_branch_names_the_conflict_and_pushes_nothing(
    tmp_path, tool, fake_github
):
    number = open_pr(fake_github, tool, REPO, tmp_path / "a", "dev/p/1-a", {"a": "a"})
    _commit_on(
        tool, tmp_path / "m", "scratch", "main", {"a": "other\n"}, push_to="main"
    )
    before = _remote(tool, "dev/p/1-a")

    update = tool.pr_update_branch(REPO, number)

    assert (update.updated, update.conflicts) == (False, ["a"])
    assert update.old_base_sha == git(
        tool.ensure_clone(REPO), "rev-parse", "origin/main~1"
    )
    assert _remote(tool, "dev/p/1-a") == before


def _states(checks):
    return [(check.name, check.state) for check in checks]


def test_branch_checks_report_the_tip_and_its_checks(tool, fake_github):
    fake_github.add_branch_check(REPO, "main", "tests", "success")
    fake_github.add_branch_check(REPO, "main", "ui", "failure")

    branch = tool.branch_checks(REPO, "main")

    assert branch.sha == _remote(tool, "main")
    assert _states(branch.checks) == [("tests", "pass"), ("ui", "fail")]
    assert branch.running is False


def test_a_check_not_passed_in_a_cancelled_suite_is_pending(tool, fake_github):
    for name, conclusion in (
        ("lint", "success"),
        ("tests", "cancelled"),
        ("gate", "failure"),
    ):
        fake_github.add_branch_check(REPO, "main", name, conclusion)
    fake_github.add_suite(REPO, "main", 1, "completed", "cancelled")

    checks = tool.branch_checks(REPO, "main").checks

    assert _states(checks) == [
        ("lint", "pass"),
        ("tests", "pending"),
        ("gate", "pending"),
    ]


@pytest.mark.parametrize(
    ("status", "conclusion"),
    [
        pytest.param("completed", "failure", id="suite-failed"),
        pytest.param("in_progress", None, id="suite-still-running"),
    ],
)
def test_a_cancelled_check_is_pending_whatever_its_suite_says(
    tool, fake_github, status, conclusion
):
    fake_github.add_branch_check(REPO, "main", "tests", "cancelled")
    fake_github.add_suite(REPO, "main", 1, status, conclusion)

    assert _states(tool.branch_checks(REPO, "main").checks) == [("tests", "pending")]


@pytest.mark.parametrize(
    ("status", "with_run", "running"),
    [
        pytest.param("in_progress", True, True, id="suite-still-running"),
        pytest.param("queued", False, False, id="queued-suite-with-no-run"),
    ],
)
def test_a_suite_still_running_marks_the_branch_running(
    tool, fake_github, status, with_run, running
):
    fake_github.add_branch_check(REPO, "main", "lint", "success")
    suite = 1 if with_run else 2
    fake_github.add_suite(REPO, "main", suite, status)

    assert tool.branch_checks(REPO, "main").running is running


def test_branch_checks_drop_a_replaced_cancelled_suite(tool, fake_github):
    fake_github.add_branch_check(REPO, "main", "lint", "cancelled", suite=1)
    fake_github.add_branch_check(REPO, "main", "lint", "success", suite=2)

    assert _states(tool.branch_checks(REPO, "main").checks) == [("lint", "pass")]
