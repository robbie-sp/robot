"""Reads what a model call used from the provider's reply as its bytes pass."""

import json
from dataclasses import dataclass

MAX_JSON_BYTES = 32 * 1024 * 1024
FIELDS = {
    "input_tokens": "input_tokens",
    "output_tokens": "output_tokens",
    "cache_read_input_tokens": "cache_read_tokens",
    "cache_creation_input_tokens": "cache_write_tokens",
}


@dataclass(frozen=True)
class Usage:
    """What one call used; `complete` is false when the reply was cut short."""

    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    complete: bool


def _count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


class UsageReader:
    """Watches one reply, an SSE stream or a single JSON body, and keeps its usage.

    Anthropic's stream gives the model and the input and cache counts in
    `message_start`, and the running output count in `message_delta`. Bytes are
    fed as they arrive and never kept, except a JSON body, which is one object.
    Anything unreadable is ignored: reading usage never raises.
    """

    def __init__(self, *, streaming: bool) -> None:
        self._streaming = streaming
        self._pending = b""
        self._body = bytearray()
        self._model: str | None = None
        self._counts: dict[str, int] = {}
        self._ended = False

    def feed(self, chunk: bytes) -> None:
        """Take the next bytes of the reply."""
        if not self._streaming:
            if len(self._body) < MAX_JSON_BYTES:
                self._body += chunk
            return
        *lines, self._pending = (self._pending + chunk).split(b"\n")
        for line in lines:
            self._line(line.rstrip(b"\r"))

    def usage(self) -> Usage | None:
        """Return what was seen, or None when the reply showed no usage."""
        if not self._streaming and self._body:
            self._json(bytes(self._body))
            self._body.clear()
            self._ended = bool(self._counts)
        elif self._pending:
            self._line(self._pending.rstrip(b"\r"))
            self._pending = b""
        if self._model is None or not self._counts:
            return None
        counts = {name: self._counts.get(name, 0) for name in FIELDS.values()}
        return Usage(model=self._model, complete=self._ended, **counts)

    def _line(self, line: bytes) -> None:
        if line.startswith(b"data:"):
            self._json(line.removeprefix(b"data:").strip())

    def _json(self, text: bytes) -> None:
        try:
            event = json.loads(text)
        except ValueError:
            return
        if not isinstance(event, dict):
            return
        match event.get("type"):
            case "message_start":
                message = event.get("message")
                if isinstance(message, dict):
                    self._take(message)
            case "message_delta":
                self._take(event)
                self._ended = True
            case "message_stop":
                self._ended = True
            case _:
                if "usage" in event and "model" in event:
                    self._take(event)

    def _take(self, holder: dict[str, object]) -> None:
        model = holder.get("model")
        if isinstance(model, str):
            self._model = model
        usage = holder.get("usage")
        if not isinstance(usage, dict):
            return
        for source, name in FIELDS.items():
            count = _count(usage.get(source))
            if count is not None:
                self._counts[name] = count
