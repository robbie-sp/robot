"""A fake model provider and canned Anthropic replies for the gateway's tests."""

import gzip
import json

from starlette.applications import Starlette
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

MODEL = "claude-sonnet-4-5-20250929"


def sse(event_type, **fields):
    return (
        f"event: {event_type}\ndata: {json.dumps({'type': event_type, **fields})}\n\n"
    )


def stream_events(*, model=MODEL, delta=True, input_tokens=100, output_tokens=40):
    """The SSE text of one reply; `delta=False` cuts it before `message_delta`."""
    events = [
        sse(
            "message_start",
            message={
                "model": model,
                "usage": {
                    "input_tokens": input_tokens,
                    "output_tokens": 1,
                    "cache_read_input_tokens": 10,
                    "cache_creation_input_tokens": 5,
                },
            },
        ),
        sse("content_block_delta", delta={"type": "text_delta", "text": "hi"}),
    ]
    if delta:
        events += [
            sse("message_delta", delta={}, usage={"output_tokens": output_tokens}),
            sse("message_stop"),
        ]
    return "".join(events)


def json_reply(model=MODEL):
    return {
        "model": model,
        "content": [],
        "usage": {"input_tokens": 7, "output_tokens": 3},
    }


class FakeProvider:
    """Stands in for Anthropic: records what it received, answers `mode`."""

    def __init__(self):
        self.mode = "sse"
        self.status = 200
        self.received = []

    def app(self):
        return Starlette(
            routes=[Route("/v1/messages", self._messages, methods=["POST"])]
        )

    async def _messages(self, request):
        self.received.append((dict(request.headers), await request.body()))
        if self.mode == "status":
            return JSONResponse({"error": "no"}, status_code=self.status)
        if self.mode == "json":
            return JSONResponse(json_reply())
        text = stream_events(delta=self.mode != "cut")
        if self.mode == "gzip" and "gzip" in request.headers.get("accept-encoding", ""):
            return Response(
                gzip.compress(text.encode()),
                media_type="text/event-stream",
                headers={"content-encoding": "gzip"},
            )

        async def body():
            for line in text.split("\n\n"):
                if line:
                    yield (line + "\n\n").encode()

        return StreamingResponse(body(), media_type="text/event-stream")


__all__ = ["MODEL", "FakeProvider", "Response", "json_reply", "sse", "stream_events"]
