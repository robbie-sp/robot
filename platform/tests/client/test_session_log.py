import json

import pytest

from core.client.schemas import SessionLogEntry
from core.client.session_log import condense


def write_events(path, events):
    path.write_text("\n".join(json.dumps(e) for e in events) + "\n")


def test_condense_session_log(tmp_path):
    path = tmp_path / "events.jsonl"
    write_events(
        path,
        [
            {"type": "agent_start"},
            {
                "type": "message_end",
                "message": {"role": "user", "content": "Do the thing"},
            },
            {
                "type": "message_end",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "thinking", "thinking": "hmm"},
                        {"type": "text", "text": "On it."},
                        {"type": "toolCall", "id": "c1", "name": "bash"},
                    ],
                },
            },
            {
                "type": "tool_execution_start",
                "toolCallId": "c1",
                "toolName": "bash",
                "args": {"command": "ls"},
            },
            {
                "type": "tool_execution_end",
                "toolCallId": "c1",
                "toolName": "bash",
                "result": {"content": [{"type": "text", "text": "a.txt"}]},
                "isError": False,
            },
        ],
    )

    assert condense(path) == [
        SessionLogEntry(kind="text", text="On it.", tool=None),
        SessionLogEntry(kind="tool_call", text='{"command": "ls"}', tool="bash"),
        SessionLogEntry(kind="tool_result", text="a.txt", tool="bash"),
    ]


def test_condense_marks_error_results(tmp_path):
    path = tmp_path / "events.jsonl"
    write_events(
        path,
        [
            {
                "type": "tool_execution_end",
                "toolName": "bash",
                "result": {"content": [{"type": "text", "text": "boom"}]},
                "isError": True,
            }
        ],
    )

    (entry,) = condense(path)

    assert (entry.kind, entry.text, entry.tool) == ("error", "boom", "bash")


def test_condense_truncates_calls_and_results(tmp_path):
    path = tmp_path / "events.jsonl"
    write_events(
        path,
        [
            {
                "type": "tool_execution_start",
                "toolName": "write",
                "args": {"content": "x" * 900},
            },
            {
                "type": "tool_execution_end",
                "toolName": "write",
                "result": {"content": [{"type": "text", "text": "y" * 3000}]},
                "isError": False,
            },
        ],
    )

    call, result = condense(path)

    assert len(call.text) == 500
    assert len(result.text) == 2000


ASSISTANT_HI = {
    "type": "message_end",
    "message": {"role": "assistant", "content": [{"type": "text", "text": "Hi"}]},
}


def test_condense_skips_a_partial_final_line(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(ASSISTANT_HI) + '\n{"type": "message_e')
    assert [e.text for e in condense(path)] == ["Hi"]


def test_condense_keeps_a_complete_final_line_without_newline(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(ASSISTANT_HI))
    assert [e.text for e in condense(path)] == ["Hi"]


def test_condense_still_fails_on_a_corrupt_middle_line(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text("not json\n" + json.dumps(ASSISTANT_HI) + "\n")
    with pytest.raises(json.JSONDecodeError):
        condense(path)


def test_condense_skips_a_multibyte_char_cut_at_the_end(tmp_path):
    path = tmp_path / "events.jsonl"
    partial = '{"type": "message_end", "text": "caf\u00e9"}'.replace("\\u00e9", "é")
    path.write_bytes(json.dumps(ASSISTANT_HI).encode() + b"\n" + partial.encode()[:-3])
    assert [e.text for e in condense(path)] == ["Hi"]


def test_condense_reads_multibyte_text(tmp_path):
    path = tmp_path / "events.jsonl"
    event = {
        "type": "message_end",
        "message": {
            "role": "assistant",
            "content": [{"type": "text", "text": "café ✓"}],
        },
    }
    path.write_bytes(json.dumps(event, ensure_ascii=False).encode())
    assert [e.text for e in condense(path)] == ["café ✓"]
