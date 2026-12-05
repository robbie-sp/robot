"""A Session's setup: the command an app names to prepare its workdir."""

import asyncio
import contextlib
import os
import shlex
import signal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

ERROR_TAIL_CHARS = 2000


async def run_setup(
    command: list[str],
    cwd: Path,
    env: Mapping[str, str],
    log_path: Path,
    timeout_s: float,
) -> str | None:
    """Run `command` in `cwd`, logging its output; return why it failed, or None.

    The error ends with the last of the output, which holds the cause. The
    command runs in its own process group, killed when it ends or overruns, so
    nothing it started outlives it.
    """
    shown = shlex.join(command)
    with log_path.open("ab") as log:
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=cwd,
                env=dict(env),
                stdin=asyncio.subprocess.DEVNULL,
                stdout=log,
                stderr=asyncio.subprocess.STDOUT,
                start_new_session=True,
            )
        except OSError as exc:
            return f"setup `{shown}` could not start: {exc}"
        try:
            async with asyncio.timeout(timeout_s):
                code = await process.wait()
        except TimeoutError:
            code = None
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            await process.wait()
    if code == 0:
        return None
    if code is None:
        how = f"timed out after {timeout_s:g}s"
    else:
        how = f"exited with code {code}"
    output = await asyncio.to_thread(log_path.read_text, errors="replace")
    return f"setup `{shown}` {how}:\n{output[-ERROR_TAIL_CHARS:]}"
