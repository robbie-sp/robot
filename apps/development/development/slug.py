import re


def slugify(text: str, fallback: str, max_len: int = 40) -> str:
    """Lowercase `text` into hyphen-separated alphanumerics, cut at `max_len`.

    Text with no Latin letters or digits slugs to nothing; `fallback` (such as
    `task-<id>`) names it instead.
    """
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].rstrip("-") or fallback
