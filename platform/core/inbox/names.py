"""How a Note names a Task, and the check that refuses a bare number.

A position or id alone ("Task 12") tells the owner nothing; the name is the
title with its id: `Plan it (#12)`.
"""

import re

# No `\b` ends it: a Note may cut or escape a quoted text just after the number.
_BARE_TASK_NUMBER = re.compile(r"\bTask\s+#?\d+", re.IGNORECASE)


class BareTaskNumber(ValueError):  # noqa: N818
    """A text names a Task by number alone."""


def task_name(title: str, task_id: int) -> str:
    """Return the Task's name: its title and id, as `Title (#12)`."""
    return f"{title} (#{task_id})"


def reject_bare_task_number(text: str, field: str) -> None:
    """Raise `BareTaskNumber` naming `field` and the text if `text` has `Task <n>`."""
    found = _BARE_TASK_NUMBER.search(text)
    if found is not None:
        msg = (
            f"{field} names a Task by number alone ({found.group()!r}): "
            f"write the title with its id, like 'Title (#12)'. Text: {text!r}"
        )
        raise BareTaskNumber(msg)
