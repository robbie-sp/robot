import pytest

from development.slug import slugify


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Session console", "session-console"),
        ("  Fix: the (weird) bug!! ", "fix-the-weird-bug"),
        ("Ünïcode & spaces", "n-code-spaces"),
        ("", "fallback-1"),
        ("日本語のタイトル", "fallback-1"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text, "fallback-1") == expected


def test_slugify_truncates_without_trailing_hyphen():
    assert slugify("abcd efgh", "x", max_len=5) == "abcd"
    assert len(slugify("word " * 30, "x")) <= 40
