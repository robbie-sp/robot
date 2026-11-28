from github_support import open_pr

from core.sources.readers.github import RawItem, read_pr

REPO = "robbie-sp/robot"


def test_reader_comments_as_is(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "b", {"x": "x"})
    fake_github.add_comment(REPO, number, "alice", "looks odd")
    fake_github.add_comment(
        REPO, number, "bob", "rename", "review_comment", path="x", line=3
    )

    items = read_pr(tool, REPO, number)

    assert [(i.kind, i.originator, i.verified, i.body) for i in items] == [
        ("pr_comment", "alice", True, "looks odd"),
        ("review_comment", "bob", True, "rename"),
    ]
    assert (items[1].path, items[1].line) == ("x", 3)
    assert items[0].external_id.startswith("issue-comment:")


def test_reader_merged_state_item(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "b", {"x": "x"})
    fake_github.merge_on_github(REPO, number, "carol")

    (item,) = read_pr(tool, REPO, number)

    assert isinstance(item, RawItem)
    assert item.kind == "pr_merged"
    assert item.external_id == f"{REPO}#{number}:merged"
    assert item.originator == "carol"
    assert item.verified


def test_reader_closed_state_item(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "b", {"x": "x"})
    fake_github.close_on_github(REPO, number)

    (item,) = read_pr(tool, REPO, number)

    assert item.kind == "pr_closed"
    assert item.external_id == f"{REPO}#{number}:closed"
    assert not item.verified


def test_reader_open_pr_without_comments(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "b", {"x": "x"})

    assert read_pr(tool, REPO, number) == []


def test_reader_merged_without_merger_is_unknown(tmp_path, tool, fake_github):
    number = open_pr(fake_github, tool, REPO, tmp_path / "wt", "b", {"x": "x"})
    fake_github.merge_on_github(REPO, number, None)

    (item,) = read_pr(tool, REPO, number)

    assert (item.kind, item.originator, item.verified) == (
        "pr_merged",
        "unknown",
        False,
    )
