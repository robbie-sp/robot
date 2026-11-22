import re


def slugify(text: str, max_len: int = 40) -> str:
    """Lowercase `text` into hyphen-separated alphanumerics, cut at `max_len`."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:max_len].rstrip("-")
