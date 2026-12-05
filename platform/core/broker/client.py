import json
import os
import socket
from typing import TYPE_CHECKING, Any, Self

from pydantic import JsonValue  # noqa: TC002

if TYPE_CHECKING:
    from types import TracebackType


class BrokerError(Exception):
    """The broker refused a call, or answered with an error."""


class BrokerClient:
    """A synchronous client of the broker's socket, for a test Session or a bridge."""

    def __init__(self, path: str | None = None) -> None:
        self._socket = socket.socket(socket.AF_UNIX)
        self._socket.connect(path or os.environ["ROBOT_BROKER_SOCKET"])
        self._reader = self._socket.makefile("rb")
        self._next_id = 0

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Close the connection."""
        self._reader.close()
        self._socket.close()

    def send_line(self, line: bytes) -> dict[str, Any]:
        """Send one raw line and return the decoded reply."""
        self._socket.sendall(line + b"\n")
        reply = self._reader.readline()
        if not reply:
            msg = "broker closed the connection"
            raise BrokerError(msg)
        return json.loads(reply)

    def request(
        self, method: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Send a JSON-RPC request and return its result; an error raises."""
        self._next_id += 1
        reply = self.send_line(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": self._next_id,
                    "method": method,
                    "params": params or {},
                }
            ).encode()
        )
        if "error" in reply:
            raise BrokerError(reply["error"]["message"])
        return reply["result"]

    def list_tools(self) -> list[dict[str, Any]]:
        """Return the Tools on offer."""
        return self.request("tools/list")["tools"]

    def call(self, tool: str, **arguments: JsonValue) -> dict[str, Any]:
        """Call a Tool and return its data; a refused or failed call raises."""
        result = self.request("tools/call", {"name": tool, "arguments": arguments})
        data = json.loads(result["content"][0]["text"])
        if result["isError"]:
            raise BrokerError(data["error"])
        return data
