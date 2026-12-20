"""Which images may reach a Note body: only the visual record's screenshots."""

import re

_IMAGE = re.compile(r'!\[([^\]]*)\]\(\s*([^)\s]*)(?:\s+"[^"]*")?\s*\)')
# `![alt][ref]` and `![alt]` take their address from a definition elsewhere.
_REFERENCE_IMAGE = re.compile(r"!(\[[^\]]*\])(?!\()(?:\[[^\]]*\])?")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_SLUG_DIRECTORY = r"[a-z0-9-]+/(?:before|after)/[A-Za-z0-9_.-]+\.png"


def _published(url: str, repo: str) -> bool:
    """Whether `url` is a blob URL `publish.sh` prints for a screenshot of `repo`."""
    pattern = (
        rf"https://github\.com/{re.escape(repo)}/blob/[0-9a-f]+/"
        rf"{_SLUG_DIRECTORY}\?raw=true"
    )
    return re.fullmatch(pattern, url) is not None


def _vet_line(line: str, repo: str) -> str:
    def refuse(match: re.Match[str]) -> str:
        alt, url = match.groups()
        if _published(url, repo):
            return match.group(0)
        return f"{alt} ({url})" if alt else url

    line = _IMAGE.sub(refuse, line)
    return _REFERENCE_IMAGE.sub(r"\1", line)


def vet_images(markdown: str, repo: str) -> str:
    """Return `markdown` with every image not published to `visual-record` refused.

    A refused image shows as its alt text and its address, as plain text. Text
    inside a fenced block (a diagram, a mockup) is left alone.
    """
    out: list[str] = []
    fence: str | None = None
    for line in markdown.split("\n"):
        opening = _FENCE.match(line)
        if fence is None:
            if opening:
                fence = opening.group(1)
                out.append(line)
            else:
                out.append(_vet_line(line, repo))
            continue
        if (
            opening
            and opening.group(1)[0] == fence[0]
            and len(opening.group(1)) >= len(fence)
        ):
            fence = None
        out.append(line)
    return "\n".join(out)
