"""The shared domain-request vocabulary file and the mechanical parts of its rule."""

import re
from pathlib import Path
from typing import Literal

import pytest
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

SHARED = Path(__file__).resolve().parents[1]
APPS = SHARED.parent
FORBIDDEN_PREFIXES = ("create", "send", "add", "book", "schedule")
FORBIDDEN_WORDS = ("scheduler", "kid", "fitness")


class PayloadField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["text", "date", "datetime", "integer", "boolean", "list"]
    required: bool = False
    meaning: str = Field(min_length=1)
    items: dict[str, PayloadField] | None = None

    @model_validator(mode="after")
    def _list_has_items(self) -> PayloadField:
        if (self.type == "list") != (self.items is not None):
            msg = "`items` belongs to a list, and a list needs it"
            raise ValueError(msg)
        return self


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    meaning: str = Field(min_length=1)
    payload: dict[str, PayloadField]


def _entries() -> list[Entry]:
    raw = yaml.safe_load((SHARED / "domain-requests.yaml").read_text())
    return [Entry.model_validate(item) for item in raw]


def test_file_validates_against_the_entry_model():
    assert _entries()


def test_names_are_unique_snake_case():
    names = [e.name for e in _entries()]
    assert len(names) == len(set(names))
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*", n) for n in names)


def test_names_are_not_acts_or_apps():
    app_dirs = [p.name for p in APPS.iterdir() if p.is_dir() and p.name != "shared"]
    for name in (e.name for e in _entries()):
        assert not name.startswith(FORBIDDEN_PREFIXES), name
        assert not any(w in name for w in (*FORBIDDEN_WORDS, *app_dirs)), name


def test_seeded_entries_present():
    names = {e.name for e in _entries()}
    assert {"dated_commitment_exists", "week_of_sessions_proposed"} <= names


def test_model_rejects_list_without_items():
    with pytest.raises(ValueError, match="items"):
        PayloadField.model_validate({"type": "list", "meaning": "x"})


def test_required_defaults_to_false():
    assert (
        PayloadField.model_validate({"type": "text", "meaning": "x"}).required is False
    )


def test_session_items_require_title_day_minutes_but_not_notes():
    entry = next(e for e in _entries() if e.name == "week_of_sessions_proposed")
    items = entry.payload["sessions"].items
    assert items is not None
    assert {k for k, f in items.items() if f.required} == {"title", "day", "minutes"}
    assert items["notes"].required is False
