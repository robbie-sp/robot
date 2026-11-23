import json
from typing import TYPE_CHECKING, Any

from core.client.schemas import SessionLogEntry

if TYPE_CHECKING:
    from pathlib import Path

TOOL_CALL_LIMIT = 500
TOOL_RESULT_LIMIT = 2000


def _text_of(content: list[dict[str, Any]]) -> str:
    return "\n".join(block["text"] for block in content if block["type"] == "text")


def condense(events_path: Path) -> list[SessionLogEntry]:
    """Condense pi's `events.jsonl` to the assistant's text and the tools it ran.

    pi appends to the file while a Session runs, so a final line that is not
    yet complete JSON (or ends mid-way through a multibyte character) is
    skipped.
    """
    entries: list[SessionLogEntry] = []
    lines = events_path.read_bytes().splitlines()
    for number, line in enumerate(lines, start=1):
        try:
            event = json.loads(line.decode())
        except UnicodeDecodeError, json.JSONDecodeError:
            if number == len(lines):
                break
            raise
        match event["type"]:
            case "message_end" if event["message"]["role"] == "assistant":
                text = _text_of(event["message"]["content"])
                if text:
                    entries.append(SessionLogEntry(kind="text", text=text, tool=None))
            case "tool_execution_start":
                args = json.dumps(event["args"])
                entries.append(
                    SessionLogEntry(
                        kind="tool_call",
                        text=args[:TOOL_CALL_LIMIT],
                        tool=event["toolName"],
                    )
                )
            case "tool_execution_end":
                entries.append(
                    SessionLogEntry(
                        kind="error" if event["isError"] else "tool_result",
                        text=_text_of(event["result"]["content"])[:TOOL_RESULT_LIMIT],
                        tool=event["toolName"],
                    )
                )
            case _:
                pass
    return entries
