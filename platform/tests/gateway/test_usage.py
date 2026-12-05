import json

from gateway_support import MODEL, json_reply, stream_events

from core.gateway.usage import UsageReader


def read(text, *, streaming=True, size=None):
    reader = UsageReader(streaming=streaming)
    data = text.encode()
    step = size or max(len(data), 1)
    for start in range(0, len(data), step):
        reader.feed(data[start : start + step])
    return reader.usage()


def test_a_whole_stream_gives_the_counts():
    usage = read(stream_events())
    assert usage is not None
    assert (usage.model, usage.input_tokens, usage.output_tokens) == (MODEL, 100, 40)
    assert (usage.cache_read_tokens, usage.cache_write_tokens) == (10, 5)
    assert usage.complete


def test_a_stream_one_byte_at_a_time_gives_the_same_counts():
    assert read(stream_events(), size=1) == read(stream_events())


def test_a_stream_cut_before_the_final_count_is_partial():
    usage = read(stream_events(delta=False))
    assert usage is not None
    assert (usage.input_tokens, usage.output_tokens) == (100, 1)
    assert not usage.complete


def test_a_json_body_is_read():
    usage = read(json.dumps(json_reply()), streaming=False)
    assert usage is not None
    assert (usage.input_tokens, usage.output_tokens, usage.complete) == (7, 3, True)


def test_garbage_gives_nothing():
    assert read("data: {not json\n\n\x00\xff") is None
    assert read("not json", streaming=False) is None
    assert read("data: [1, 2]\n\ndata: 5\n\n") is None
    assert read("") is None


def test_a_reply_without_usage_gives_nothing():
    assert read('data: {"type": "ping"}\n\n') is None
    assert read(json.dumps({"error": "x"}), streaming=False) is None


def test_a_last_line_without_newline_is_read():
    assert read(stream_events().rstrip("\n")) is not None


def test_bad_counts_are_ignored():
    text = json.dumps(
        {
            "type": "message_start",
            "message": {
                "model": "m",
                "usage": {"input_tokens": -1, "output_tokens": True},
            },
        }
    )
    assert read(f"data: {text}\n\n") is None
