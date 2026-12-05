import asyncio
import contextlib
import logging
import secrets
from typing import TYPE_CHECKING

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from core.gateway.facts import ModelUsageRecordRequested
from core.gateway.handlers import GATEWAY_PRINCIPAL
from core.gateway.usage import Usage, UsageReader
from core.history import FactContext
from core.work.sessions.models import SessionRow
from core.work.steps.models import StepRow

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from core.services import Services

logger = logging.getLogger(__name__)

PROVIDER_URL = "https://api.anthropic.com"
MAX_BODY_BYTES = 32 * 1024 * 1024
TOKEN_BYTES = 32
CALL_TIMEOUT_S = 60.0
READ_TIMEOUT_S = 600.0
# Headers pi sends that the provider needs; the key and everything else is dropped.
FORWARDED_HEADERS = ("content-type", "accept", "anthropic-version", "anthropic-beta")
PASSED_BACK_HEADERS = ("content-type", "retry-after", "request-id")


def _error(status: int, kind: str, message: str) -> JSONResponse:
    """Return a response in the provider's error shape."""
    return JSONResponse(
        {"type": "error", "error": {"type": kind, "message": message}},
        status_code=status,
    )


class GatewayNotConfiguredError(Exception):
    """The gateway is enabled but its credential file is missing or too open."""


def check_credential_file(path: Path | None) -> None:
    """Raise unless `path` is a file only its owner can read or write (mode 0600)."""
    if path is None:
        msg = "gateway_enabled needs gateway_credential_file"
        raise GatewayNotConfiguredError(msg)
    try:
        mode = path.stat().st_mode
    except OSError as exc:
        msg = f"gateway_credential_file {path} cannot be read: {exc.strerror}"
        raise GatewayNotConfiguredError(msg) from exc
    if mode & 0o077:
        msg = (
            f"gateway_credential_file {path} must be mode 0600, not {mode & 0o777:04o}"
        )
        raise GatewayNotConfiguredError(msg)


def read_credential(path: Path | None) -> str | None:
    """Return the key in `path`, or None when it is unset, unreadable or empty."""
    if path is None:
        return None
    try:
        return path.read_text().strip() or None
    except OSError:
        return None


class Gateway:
    """Lets each Session call the model provider without holding its credential.

    A Session's pi sends its calls here with a per-Session token as its API key.
    The token is made when the Session starts and revoked when it ends; it lives
    in memory only. The gateway forwards the call with the real key added, passes
    the reply through as it arrives, and records its usage as a Request from
    `core:gateway`. It writes no table itself.
    """

    def __init__(
        self,
        services: Services,
        provider_url: str = PROVIDER_URL,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._services = services
        self._provider_url = provider_url
        self._transport = transport
        self._tokens: dict[str, int] = {}

    def issue(self, session_id: int) -> str:
        """Return a new random token for the Session; earlier ones stay valid."""
        token = secrets.token_urlsafe(TOKEN_BYTES)
        self._tokens[token] = session_id
        return token

    def revoke(self, session_id: int) -> None:
        """End the Session's tokens; its calls in flight stop at their next chunk."""
        for token in [t for t, s in self._tokens.items() if s == session_id]:
            del self._tokens[token]

    def lookup(self, token: str | None) -> int | None:
        """Return the Session a token stands for, or None."""
        return None if token is None else self._tokens.get(token)

    def app(self) -> Starlette:
        """Return the proxy: one route, `POST /v1/messages`."""
        return Starlette(
            routes=[Route("/v1/messages", self._messages, methods=["POST"])]
        )

    async def run(self) -> None:
        """Serve `app()` on 127.0.0.1 until cancelled."""
        server = uvicorn.Server(
            uvicorn.Config(
                self.app(),
                host="127.0.0.1",
                port=self._services.config.gateway_port,
                log_level="warning",
            )
        )
        await server.serve()

    @staticmethod
    def _token_of(request: Request) -> str | None:
        key = request.headers.get("x-api-key")
        if key is None:
            bearer = request.headers.get("authorization", "")
            key = (
                bearer.removeprefix("Bearer ") if bearer.startswith("Bearer ") else None
            )
        return key

    async def _messages(self, request: Request) -> Response:
        session_id = self.lookup(self._token_of(request))
        if session_id is None:
            return _error(401, "authentication_error", "invalid token")
        declared = request.headers.get("content-length")
        if (
            declared is not None
            and declared.isdigit()
            and int(declared) > MAX_BODY_BYTES
        ):
            return _error(413, "request_too_large", "request body too large")
        try:
            body = await self._body(request)
        except ClientDisconnect:
            return Response(status_code=499)
        if body is None:
            return _error(413, "request_too_large", "request body too large")
        credential = read_credential(self._services.config.gateway_credential_file)
        if credential is None:
            logger.error(
                "the gateway's credential file is missing, unreadable or empty"
            )
            return _error(503, "api_error", "the gateway has no credential")
        headers = {
            name: request.headers[name]
            for name in FORWARDED_HEADERS
            if name in request.headers
        }
        headers["x-api-key"] = credential
        headers["accept-encoding"] = "identity"
        return await self._forward(session_id, body, headers)

    @staticmethod
    async def _body(request: Request) -> bytes | None:
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY_BYTES:
                return None
            chunks.append(chunk)
        return b"".join(chunks)

    async def _forward(
        self, session_id: int, body: bytes, headers: dict[str, str]
    ) -> Response:
        client = httpx.AsyncClient(
            base_url=self._provider_url,
            transport=self._transport,
            timeout=httpx.Timeout(CALL_TIMEOUT_S, read=READ_TIMEOUT_S),
        )
        try:
            upstream = await client.send(
                client.build_request(
                    "POST", "/v1/messages", content=body, headers=headers
                ),
                stream=True,
            )
        except httpx.HTTPError as exc:
            await client.aclose()
            logger.warning("the model provider is unreachable: %s", type(exc).__name__)
            return _error(502, "api_error", "the model provider is unreachable")
        content_type = upstream.headers.get("content-type", "")
        reader = UsageReader(streaming="text/event-stream" in content_type)
        passed = {
            name: upstream.headers[name]
            for name in PASSED_BACK_HEADERS
            if name in upstream.headers
        }
        return StreamingResponse(
            self._relay(session_id, client, upstream, reader),
            status_code=upstream.status_code,
            headers=passed,
        )

    async def _relay(
        self,
        session_id: int,
        client: httpx.AsyncClient,
        upstream: httpx.Response,
        reader: UsageReader,
    ) -> AsyncIterator[bytes]:
        """Pass the reply's bytes on first, then read them; record once it is over."""
        broken = False
        try:
            async for chunk in upstream.aiter_raw():
                if session_id not in self._tokens.values():
                    broken = True
                    break
                reader.feed(chunk)
                yield chunk
        except httpx.HTTPError:
            broken = True
        finally:
            with contextlib.suppress(Exception):
                await upstream.aclose()
                await client.aclose()
            usage = reader.usage() if upstream.status_code < 400 else None  # noqa: PLR2004
            if usage is not None:
                await asyncio.shield(self._record(session_id, usage, broken=broken))

    async def _record(self, session_id: int, usage: Usage, *, broken: bool) -> None:
        """Record the call; a failure is logged and never reaches the Session."""
        try:
            await asyncio.to_thread(self._submit, session_id, usage, broken)
        except Exception:
            logger.exception("recording model usage of Session %s failed", session_id)

    def _submit(self, session_id: int, usage: Usage, broken: bool) -> None:  # noqa: FBT001
        with self._services.transaction() as db:
            session = db.get_one(SessionRow, session_id)
            step = db.get_one(StepRow, session.step_id)
            self._services.router.submit(
                db,
                ModelUsageRecordRequested(
                    session_id=session_id,
                    model=usage.model,
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cache_read_tokens=usage.cache_read_tokens,
                    cache_write_tokens=usage.cache_write_tokens,
                    complete=usage.complete and not broken,
                ),
                FactContext(
                    principal=GATEWAY_PRINCIPAL,
                    app=step.app,
                    project_id=step.project_id,
                    task_id=step.task_id,
                    step_id=step.id,
                ),
            )
