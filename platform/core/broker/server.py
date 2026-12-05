import asyncio
import contextlib
import json
import logging
from typing import TYPE_CHECKING

from pydantic import JsonValue

from core.broker.dispatch import UnknownToolError, dispatch
from core.broker.session import BrokerSession, load_session
from core.broker.tools import TOOLS

if TYPE_CHECKING:
    from pathlib import Path

    from core.services import Services

logger = logging.getLogger(__name__)

MAX_LINE_BYTES = 1024 * 1024
PROTOCOL_VERSION = "2024-11-05"
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602


type Json = dict[str, JsonValue]


def _error(request_id: JsonValue, code: int, message: str) -> Json:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _result(request_id: JsonValue, result: Json) -> Json:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _call(
    services: Services, session: BrokerSession, request_id: JsonValue, params: object
) -> Json:
    if not isinstance(params, dict) or not isinstance(params.get("name"), str):
        return _error(request_id, INVALID_PARAMS, "tools/call needs a name")
    try:
        result = dispatch(services, session, params["name"], params.get("arguments"))
    except UnknownToolError as exc:
        return _error(request_id, INVALID_PARAMS, str(exc))
    return _result(
        request_id,
        {
            "content": [{"type": "text", "text": json.dumps(result.data)}],
            "isError": result.is_error,
        },
    )


def handle_line(  # noqa: PLR0911 (one return per JSON-RPC answer)
    services: Services, session: BrokerSession, line: bytes
) -> Json | None:
    """Answer one JSON-RPC line from `session`; None for a notification."""
    try:
        message = json.loads(line)
    except ValueError:
        return _error(None, PARSE_ERROR, "malformed JSON")
    if not isinstance(message, dict) or not isinstance(message.get("method"), str):
        return _error(None, INVALID_REQUEST, "not a JSON-RPC request")
    request_id = message.get("id")
    if "id" not in message:
        return None
    match message["method"]:
        case "initialize":
            return _result(
                request_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "robot-core-broker", "version": "1"},
                },
            )
        case "tools/list":
            tools: list[JsonValue] = [tool.listing() for tool in TOOLS.values()]
            return _result(request_id, {"tools": tools})
        case "tools/call":
            return _call(services, session, request_id, message.get("params"))
        case other:
            return _error(request_id, METHOD_NOT_FOUND, f"unknown method {other!r}")


class Broker:
    """Serves each running Session its Tools over its own Unix socket.

    The socket a message arrives on is the Session's identity: it is read from
    the Session's rows when `open` is called and never from the message. Sockets
    live in `<runtime>/broker`, a 0700 directory, each file 0600. Stale socket
    files from an earlier run are deleted when the broker is made.
    """

    def __init__(self, services: Services) -> None:
        self._services = services
        self._directory = services.config.runtime_dir / "broker"
        self._servers: dict[int, asyncio.Server] = {}
        self._directory.mkdir(parents=True, exist_ok=True)
        self._directory.chmod(0o700)
        for stale in self._directory.glob("*.sock"):
            stale.unlink()

    def socket_path(self, session_id: int) -> Path:
        """Return where `session_id`'s socket is."""
        return self._directory / f"{session_id}.sock"

    async def open(self, session_id: int) -> Path:
        """Open the Session's socket and return its path."""
        session = await asyncio.to_thread(self._load, session_id)
        path = self.socket_path(session_id)
        path.unlink(missing_ok=True)
        server = await asyncio.start_unix_server(
            lambda r, w: self._serve(session, r, w),
            path=str(path),
            limit=MAX_LINE_BYTES,
        )
        path.chmod(0o600)
        self._servers[session_id] = server
        return path

    def _load(self, session_id: int) -> BrokerSession:
        with self._services.transaction() as db:
            return load_session(db, session_id)

    async def close(self, session_id: int) -> None:
        """Close the Session's socket and remove its file."""
        server = self._servers.pop(session_id, None)
        if server is not None:
            server.close()
            await server.wait_closed()
        self.socket_path(session_id).unlink(missing_ok=True)

    async def run(self) -> None:
        """Run until cancelled, then close every socket."""
        try:
            await asyncio.Event().wait()
        finally:
            for session_id in list(self._servers):
                await self.close(session_id)

    async def _serve(
        self,
        session: BrokerSession,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            while line := await reader.readline():
                response = await asyncio.to_thread(
                    handle_line, self._services, session, line
                )
                if response is not None:
                    writer.write(json.dumps(response).encode() + b"\n")
                    await writer.drain()
        except ValueError:  # a line over MAX_LINE_BYTES
            reply = _error(None, INVALID_REQUEST, "line too long")
            writer.write(json.dumps(reply).encode() + b"\n")
            with contextlib.suppress(ConnectionError):
                await writer.drain()
        except ConnectionError:
            pass
        finally:
            writer.close()
