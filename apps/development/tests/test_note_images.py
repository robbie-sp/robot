import pytest

from development.manager.note_images import vet_images

REPO = "o/r"
GOOD = f"https://github.com/{REPO}/blob/abc123/my-slug/before/home.png?raw=true"


def test_a_visual_record_image_is_kept():
    text = f"Before:\n\n![home]({GOOD})\n"
    assert vet_images(text, REPO) == text


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/x.png",
        "https://github.com/other/r/blob/abc/s/before/x.png?raw=true",
        f"https://github.com/{REPO}/blob/abc/x.png?raw=true",
        f"https://github.com/{REPO}/blob/abc/s/during/x.png?raw=true",
        f"https://github.com/{REPO}/blob/abc/s/before/x.png",
        f"https://github.com/{REPO}/blob/abc/s/before/x.svg?raw=true",
        f"https://github.com/{REPO}/blob/abc/s/before/../../x.png?raw=true",
        f"https://github.com/{REPO}/blob/abc/s/before/x.png?raw=true&a=b",
        "javascript:alert(1)",
        "data:image/png;base64,AAAA",
    ],
)
def test_any_other_image_becomes_its_alt_and_address(url):
    assert vet_images(f"![shot]({url})", REPO) == f"shot ({url})"


def test_an_image_without_alt_text_becomes_its_address():
    assert vet_images("![](https://e.x/a.png)", REPO) == "https://e.x/a.png"


def test_a_title_never_rescues_an_unvetted_address():
    assert vet_images('![a](https://e.x/a.png "t")', REPO) == "a (https://e.x/a.png)"
    assert vet_images(f'![a]({GOOD} "t")', REPO) == f'![a]({GOOD} "t")'


def test_a_reference_style_image_is_not_drawn():
    text = "![a][r]\n\n![b]\n\n[r]: https://e.x/a.png\n[b]: https://e.x/b.png"
    out = vet_images(text, REPO)
    assert "![" not in out


def test_fenced_blocks_are_untouched():
    text = (
        "```mermaid\nA[![x](https://e.x/a.png)]\n```\n\n"
        "~~~~html mockup\n<img src=x>\n![y](https://e.x/b.png)\n```\n~~~~\n\n"
        "![z](https://e.x/c.png)"
    )
    out = vet_images(text, REPO)
    assert out.startswith(text.rsplit("\n\n", 1)[0])
    assert out.endswith("z (https://e.x/c.png)")


def test_several_images_on_one_line_are_each_vetted():
    out = vet_images(f"![a]({GOOD}) ![b](https://e.x/b.png)", REPO)
    assert out == f"![a]({GOOD}) b (https://e.x/b.png)"


def test_empty_text_stays_empty():
    assert vet_images("", REPO) == ""
