"""The pi harness: the only module that knows pi's command line and RPC protocol."""

import asyncio
import contextlib
import json
import os
import signal
from dataclasses import dataclass
from typing import IO, TYPE_CHECKING, Any

from core.work.sessions.environment import session_environment
from core.work.sessions.harness.profile import (
    ProfileError,
    agents_file,
    check_extensions,
    check_skills,
)

if TYPE_CHECKING:
    from pathlib import Path

    from core.config import Config
    from core.work.sessions.app import SessionSpec

SHUTDOWN_GRACE_S = 30
READ_CHUNK = 65536
# Extension UI methods that block until answered; the rest are fire-and-forget.
DIALOG_METHODS = frozenset({"select", "confirm", "input", "editor"})


@dataclass(frozen=True)
class HarnessResult:
    """How a pi Session ended.

    `error` is None only for a clean settle. A run can settle cleanly after its
    last model call failed; `model_error` is that call's error, else None.
    """

    settled: bool
    aborted: bool
    timed_out: bool
    exit_code: int | None
    tokens: int | None
    cost_usd: float | None
    error: str | None
    model_error: str | None


class _Protocol:
    """One pi process: commands to its stdin, records from its stdout."""

    def __init__(self, process: asyncio.subprocess.Process, events: IO[bytes]) -> None:
        self._process = process
        self._events = events
        self.records: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.protocol_error: str | None = None

    async def send(self, command: dict[str, Any]) -> None:
        stdin = self._process.stdin
        if stdin is None or stdin.is_closing():
            return
        stdin.write(json.dumps(command).encode() + b"\n")
        try:
            await stdin.drain()
        except BrokenPipeError, ConnectionResetError:
            # pi has exited; the reader sees that as end of stdout.
            return

    def close_stdin(self) -> None:
        stdin = self._process.stdin
        if stdin is not None and not stdin.is_closing():
            stdin.close()

    async def read(self) -> None:
        """Split stdout on LF only, log every record, and queue it; None at EOF."""
        stdout = self._process.stdout
        if stdout is None:
            msg = "pi was started without a stdout pipe"
            raise RuntimeError(msg)
        pending = b""
        while chunk := await stdout.read(READ_CHUNK):
            *lines, pending = (pending + chunk).split(b"\n")
            for line in lines:
                self._record(line)
        self._record(pending)
        await self.records.put(None)

    def _record(self, line: bytes) -> None:
        line = line.removesuffix(b"\r")
        if not line:
            return
        self._events.write(line + b"\n")
        self._events.flush()
        if self.protocol_error is not None:
            return
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            self.protocol_error = f"pi wrote a record that is not JSON: {exc}"
            self.records.put_nowait(None)
            return
        self.records.put_nowait(record)


@dataclass
class _Progress:
    settled: bool = False
    aborted: bool = False
    tokens: int | None = None
    cost_usd: float | None = None
    error: str | None = None
    model_error: str | None = None


def _session_stats(data: object) -> tuple[int | None, float | None]:
    """Read tokens and cost from `get_session_stats` data; None where unexpected.

    The stats are informational, so a change in pi's shape must not fail the
    Session.
    """
    if not isinstance(data, dict):
        return None, None
    tokens = data.get("tokens")
    total = tokens.get("total") if isinstance(tokens, dict) else None
    cost = data.get("cost")
    return (
        total if isinstance(total, int) and not isinstance(total, bool) else None,
        float(cost)
        if isinstance(cost, int | float) and not isinstance(cost, bool)
        else None,
    )


async def _converse(pi: _Protocol, prompt: str, progress: _Progress) -> None:
    """Send the prompt and follow the run until settled and stats are read."""
    await pi.send({"id": "p1", "type": "prompt", "message": prompt})
    while (record := await pi.records.get()) is not None:
        match record:
            case {"type": "extension_ui_request", "id": ui_id, "method": method} if (
                method in DIALOG_METHODS
            ):
                await pi.send(
                    {"type": "extension_ui_response", "id": ui_id, "cancelled": True}
                )
            case {
                "type": "message_end",
                "message": {
                    "role": "assistant",
                    "stopReason": "error",
                    "errorMessage": error,
                },
            }:
                progress.model_error = error
            case {"type": "message_end", "message": {"role": "assistant"}}:
                # A later call that did not fail: pi's retry got through.
                progress.model_error = None
            case {"type": "agent_settled", "aborted": aborted}:
                progress.settled = True
                progress.aborted = aborted
                await pi.send({"id": "s1", "type": "get_session_stats"})
            case {"type": "response", "id": "s1", "success": True, "data": data}:
                progress.tokens, progress.cost_usd = _session_stats(data)
                return
            case {"type": "response", "id": "s1"}:
                return
            case {"type": "response", "id": "p1", "success": False, "error": error}:
                progress.error = f"pi rejected the prompt: {error}"
                return
            case {
                "type": "response",
                "id": "p1",
                "success": True,
                "data": {"disposition": "handled"},
            }:
                # pi ran the prompt as a command: no run starts, so none settles.
                progress.error = "pi handled the prompt without starting a run"
                return
            case _:
                pass


def _signal_group(process: asyncio.subprocess.Process, sig: signal.Signals) -> None:
    """Signal pi's process group (pi leads it), so its children get it too."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, sig)


async def _wait_exit(process: asyncio.subprocess.Process) -> None:
    """Wait for pi to exit, but never longer than the grace period.

    `Process.wait()` also waits for the pipes to close, which a child of pi that
    inherited its stdout can prevent; `process.returncode` is set regardless.
    """
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(process.wait(), SHUTDOWN_GRACE_S)


async def _shut_down(process: asyncio.subprocess.Process, pi: _Protocol) -> None:
    """Close stdin, then SIGTERM after the grace period, then SIGKILL after another."""
    pi.close_stdin()
    await _wait_exit(process)
    if process.returncode is None:
        _signal_group(process, signal.SIGTERM)
        await _wait_exit(process)
    if process.returncode is None:
        _signal_group(process, signal.SIGKILL)
        await _wait_exit(process)


def _error(
    progress: _Progress, *, timed_out: bool, timeout_s: float, code: int | None
) -> str | None:
    if timed_out:
        return f"timed out after {timeout_s:g}s"
    if progress.error is not None:
        return progress.error
    if not progress.settled:
        return f"pi exited with code {code} before agent_settled"
    if progress.aborted:
        return "pi aborted the run"
    return None


async def run_pi(
    spec: SessionSpec,
    artifacts_dir: Path,
    timeout_s: float,
    config: Config,
) -> HarnessResult:
    """Run one pi Session over RPC, logging to `artifacts_dir`, within `timeout_s`.

    `config` says how to launch pi: its command, extra arguments and model.

    A pi that cannot be started is an error result, not an exception.
    """
    await asyncio.to_thread(artifacts_dir.mkdir, parents=True, exist_ok=True)
    try:
        # An untrusted Session takes nothing from its workdir: no project
        # settings, no context files and not its AGENTS.md.
        if spec.trusted:
            agents = await asyncio.to_thread(agents_file, spec.cwd)
            trust = ["--approve", "--append-system-prompt", str(agents)]
        else:
            trust = ["--no-approve", "--no-context-files"]
        skills = await asyncio.to_thread(check_skills, spec.skills)
        extensions = await asyncio.to_thread(check_extensions, spec.extensions)
    except ProfileError as exc:
        return HarnessResult(
            settled=False,
            aborted=False,
            timed_out=False,
            exit_code=None,
            tokens=None,
            cost_usd=None,
            error=f"could not build the Session profile: {exc}",
            model_error=None,
        )
    command = [
        *config.pi_command,
        "--mode",
        "rpc",
        "--session-dir",
        str(artifacts_dir / "pi"),
        "--name",
        spec.name,
        *trust,
        *(
            arg
            for path in spec.system_prompt_files
            for arg in ("--append-system-prompt", str(path))
        ),
        *(arg for path in skills for arg in ("--skill", str(path))),
        *config.pi_args,
        *(arg for path in extensions for arg in ("--extension", str(path))),
        *(
            ("--exclude-tools", ",".join(spec.exclude_tools))
            if spec.exclude_tools
            else ()
        ),
        *(
            ("--model", model)
            if (model := spec.model or config.pi_model) is not None
            else ()
        ),
    ]
    with (
        (artifacts_dir / "events.jsonl").open("ab") as events,
        (artifacts_dir / "stderr.log").open("ab") as stderr,
    ):
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=spec.cwd,
                env=session_environment(config, spec.env),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=stderr,
                start_new_session=True,
            )
        except OSError as exc:
            return HarnessResult(
                settled=False,
                aborted=False,
                timed_out=False,
                exit_code=None,
                tokens=None,
                cost_usd=None,
                error=f"could not start pi: {exc}",
                model_error=None,
            )
        pi = _Protocol(process, events)
        reader = asyncio.create_task(pi.read())
        progress = _Progress()
        timed_out = False
        try:
            try:
                async with asyncio.timeout(timeout_s):
                    await _converse(pi, spec.prompt, progress)
            except TimeoutError:
                timed_out = True
                await pi.send({"type": "abort"})
            await _shut_down(process, pi)
            try:
                await asyncio.wait_for(reader, SHUTDOWN_GRACE_S)
            except TimeoutError:
                reader.cancel()
        finally:
            # Never leave pi, or anything it started, running.
            reader.cancel()
            _signal_group(process, signal.SIGKILL)
            await _wait_exit(process)
    if progress.error is None and pi.protocol_error is not None:
        progress.error = pi.protocol_error
    return HarnessResult(
        settled=progress.settled,
        aborted=progress.aborted,
        timed_out=timed_out,
        exit_code=process.returncode,
        tokens=progress.tokens,
        cost_usd=progress.cost_usd,
        error=_error(
            progress, timed_out=timed_out, timeout_s=timeout_s, code=process.returncode
        ),
        model_error=progress.model_error,
    )
