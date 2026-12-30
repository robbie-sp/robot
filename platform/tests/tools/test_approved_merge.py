"""An owner's approval of a merge survives Core bringing the branch up to its base."""

import pytest
from github_support import git, open_pr
from sqlalchemy import select
from work_support import MANAGER, seed_levels

from core.db import transaction
from core.history import FactRow
from core.policy import AutonomyRow
from core.route import RequestRow
from core.tools.github import PrMergeRequested

REPO = "robbie-sp/robot"
BRANCH = "dev/p/1-one"


class Merges:
    """Merges of one pull request, held at an always-ask gate."""

    def __init__(self, engine, router, tool, fake_github, tmp_path):
        self.engine = engine
        self.router = router
        self.tool = tool
        self.github = fake_github
        self.tmp_path = tmp_path
        with transaction(engine) as db:
            seed_levels(
                db,
                "development",
                {"merge_pr": "always_ask", "merge_platform_pr": "always_ask"},
            )
        self.number = open_pr(
            fake_github, tool, REPO, tmp_path / "wt", BRANCH, {"x.txt": "x\n"}
        )

    def ask(self, **fields):
        """Submit the merge; return whether it was allowed or held."""
        request = PrMergeRequested(
            repo=REPO, pr_number=self.number, summary="s", findings=[], **fields
        )
        with transaction(self.engine) as db:
            return self.router.submit(db, request, MANAGER)

    def approve(self):
        """Approve the held merge, as the owner; return its id."""
        with transaction(self.engine) as db:
            (held,) = db.scalars(select(RequestRow).where(RequestRow.state == "held"))
            self.router.approve(db, held.id)
            return held.id

    def commit(self, branch, files):
        """Push a commit of `files` on top of `branch`; return its id."""
        self.tool.fetch(REPO)
        path = self.tmp_path / "foreign"
        self.tool.ensure_worktree(REPO, path, None, "main")
        git(path, "checkout", "--detach", f"refs/remotes/origin/{branch}")
        for name, content in files.items():
            (path / name).write_text(content)
        git(path, "add", "-A")
        git(path, "commit", "-m", f"change {branch}")
        git(path, "push", "origin", f"HEAD:refs/heads/{branch}")
        return git(path, "rev-parse", "HEAD")

    def approve_behind_main(self):
        """Ask, let main move on, and approve; return the approved Request's id."""
        assert self.ask() == "held"
        self.commit("main", {"m.txt": "m\n"})
        return self.approve()

    def facts(self, *types):
        with transaction(self.engine) as db:
            return list(
                db.scalars(
                    select(FactRow).where(FactRow.type.in_(types)).order_by(FactRow.id)
                )
            )

    @property
    def state(self):
        return self.github.pr(REPO, self.number)["state"]


@pytest.fixture
def merges(engine, router, tool, fake_github, tmp_path):
    return Merges(engine, router, tool, fake_github, tmp_path)


def test_an_approved_merge_of_a_stale_branch_waits_for_the_new_checks(merges):
    approved = merges.approve_behind_main()

    (waiting,) = merges.facts("PrMergeAwaitingChecks", "PrMerged", "PrMergeFailed")
    assert waiting.type == "PrMergeAwaitingChecks"
    assert waiting.payload == {
        "repo": REPO,
        "pr_number": merges.number,
        "head_sha": merges.tool.pr_view(REPO, merges.number).head_sha,
    }
    assert waiting.request_id == approved
    assert merges.state == "open"


def test_the_approval_covers_the_merge_asked_for_again(merges):
    approved = merges.approve_behind_main()

    assert merges.ask() == "allowed"

    assert merges.state == "merged"
    assert len(merges.facts("RequestApproved")) == 1
    (allowed,) = merges.facts("RequestAllowed")
    assert (allowed.payload["level"], allowed.payload["approved_request_id"]) == (
        "always_ask",
        approved,
    )


def test_a_commit_core_did_not_push_asks_again(merges):
    merges.approve_behind_main()
    merges.commit(BRANCH, {"evil.txt": "evil\n"})

    assert merges.ask() == "held"
    assert merges.state == "open"


def test_a_commit_that_lands_as_the_merge_is_applied_is_not_merged(merges, monkeypatch):
    merges.approve_behind_main()
    real = merges.tool.pr_update_branch

    def overtaken(repo, number):
        update = real(repo, number)
        merges.commit(BRANCH, {"evil.txt": "evil\n"})
        return update

    monkeypatch.setattr(merges.tool, "pr_update_branch", overtaken)

    assert merges.ask() == "allowed"

    assert merges.state == "open"
    assert len(merges.facts("PrMergeFailed")) == 1


def test_a_requester_cannot_claim_an_approval(merges):
    head = merges.tool.pr_view(REPO, merges.number).head_sha

    assert merges.ask(approval={"request_id": 1, "head_sha": head}) == "held"

    (request,) = merges.facts("PrMergeRequested")
    assert request.payload["approval"] is None


def test_an_approval_is_spent_by_the_merge_it_is_used_for(merges):
    merges.approve_behind_main()
    merges.github.refuse_next_merge("merge conflict in x.txt")
    assert merges.ask() == "allowed"
    assert merges.state == "open"

    assert merges.ask() == "held"


def test_a_branch_core_updated_without_an_approval_asks(merges):
    with transaction(merges.engine) as db:
        db.get_one(AutonomyRow, ("development", "merge_pr")).level = "act_silently"
    merges.commit("main", {"m.txt": "m\n"})
    assert merges.ask() == "allowed"
    assert len(merges.facts("PrMergeAwaitingChecks")) == 1
    with transaction(merges.engine) as db:
        db.get_one(AutonomyRow, ("development", "merge_pr")).level = "always_ask"

    assert merges.ask() == "held"


def test_an_approval_does_not_cover_a_change_that_reaches_the_platform(merges):
    merges.approve_behind_main()
    merges.github.report_rename(REPO, merges.number, "platform/a.py", "a.py")

    assert merges.ask() == "held"


def test_a_base_that_moves_again_asks_again(merges):
    merges.approve_behind_main()
    merges.commit("main", {"m2.txt": "m2\n"})

    assert merges.ask() == "allowed"
    assert merges.state == "open"
    assert len(merges.facts("PrMergeAwaitingChecks")) == 2

    assert merges.ask() == "held"


def test_a_conflict_with_the_moved_base_names_the_files(merges):
    fork = git(merges.tool.ensure_clone(REPO), "rev-parse", "origin/main")
    merges.ask()
    merges.commit("main", {"x.txt": "other\n"})

    merges.approve()

    (failed,) = merges.facts("PrMergeFailed", "PrMergeAwaitingChecks")
    assert failed.payload["conflict"] == {
        "onto": "main",
        "old_base_sha": fork,
        "files": ["x.txt"],
    }
    assert merges.state == "open"


def test_a_closed_pr_is_not_pushed_to(merges):
    """GitHub would not reopen it afterwards."""
    merges.ask()
    merges.commit("main", {"m.txt": "m\n"})
    before = merges.tool.pr_view(REPO, merges.number).head_sha
    merges.github.close_on_github(REPO, merges.number)

    merges.approve()

    assert [fact.type for fact in merges.facts("PrMergeFailed")] == ["PrMergeFailed"]
    assert merges.tool.pr_view(REPO, merges.number).head_sha == before
