import asyncio
import contextlib
import json
import os
import signal
import sys
import time
from typing import Any, cast

import pytest
from session_support import (
    FAKE_PI,
    fake_session_env,
    process_is_gone,
    write_scenario,
)

from core.config import Config
from core.work.sessions.app import SessionSpec
from core.work.sessions.harness import pi as pi_harness
from core.work.sessions.harness import run_pi

PI_COMMAND = [sys.executable, str(FAKE_PI)]


def fake_config(tmp_path, **settings):
    """A Config that runs the fake pi."""
    return Config(
        pi_command=PI_COMMAND, session_env=fake_session_env(tmp_path), **settings
    )


def pi_config(tmp_path):
    """The fake pi with no profile arguments."""
    return fake_config(tmp_path, pi_args=[])


def make_spec(  # noqa: PLR0913
    tmp_path,
    *,
    system_prompt_files=(),
    skills=(),
    extensions=(),
    exclude_tools=(),
    model=None,
    trusted=True,
):
    workdir = tmp_path / "work"
    workdir.mkdir(exist_ok=True)
    (workdir / "AGENTS.md").write_text("rules\n")
    return SessionSpec(
        prompt="do the thing",
        system_prompt_files=list(system_prompt_files),
        cwd=workdir,
        env={
            "ROBOT_OUTCOME_PATH": str(tmp_path / "outcome.json"),
            "ROBOT_TASK_ID": "7",
            "ROBOT_STEP_KIND": "execute",
        },
        name="proj/1/execute-3",
        skills=list(skills),
        extensions=list(extensions),
        exclude_tools=list(exclude_tools),
        model=model,
        trusted=trusted,
    )


def records(artifacts):
    lines = (artifacts / "events.jsonl").read_bytes().split(b"\n")
    return [json.loads(line) for line in lines if line]


async def test_harness_normal_session(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    common = tmp_path / "common.md"
    kind = tmp_path / "execute.md"
    spec = make_spec(tmp_path, system_prompt_files=[common, kind])
    artifacts = tmp_path / "artifacts"

    result = await run_pi(spec, artifacts, 20, pi_config(tmp_path))

    assert result.settled
    assert not result.aborted
    assert not result.timed_out
    assert result.exit_code == 0
    assert result.error is None
    assert result.tokens == 1234
    assert result.cost_usd == 0.5
    assert json.loads((tmp_path / "outcome.json").read_text())["summary"] == "ok"
    events = records(artifacts)
    started = events[0]
    assert started["type"] == "fake_pi_started"
    assert started["argv"] == [
        "--mode",
        "rpc",
        "--session-dir",
        str(artifacts / "pi"),
        "--name",
        "proj/1/execute-3",
        "--approve",
        "--append-system-prompt",
        str(spec.cwd / "AGENTS.md"),
        "--append-system-prompt",
        str(common),
        "--append-system-prompt",
        str(kind),
        "--model",
        Config().pi_model,
    ]
    assert started["cwd"] == str(spec.cwd)
    assert started["robot_env"] == {
        "ROBOT_OUTCOME_PATH": str(tmp_path / "outcome.json"),
        "ROBOT_STEP_KIND": "execute",
        "ROBOT_TASK_ID": "7",
    }
    types = [event["type"] for event in events]
    assert "agent_settled" in types
    assert {"id": "s1", "command": "get_session_stats"}.items() <= next(
        event for event in events if event.get("id") == "s1"
    ).items()
    assert (artifacts / "stderr.log").exists()


async def test_command_line_has_profile_flags_and_model(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    artifacts = tmp_path / "artifacts"
    profile = ["--no-extensions", "--no-skills", "--no-prompt-templates"]
    config = fake_config(tmp_path, pi_args=profile, pi_model="some-model")

    result = await run_pi(make_spec(tmp_path), artifacts, 20, config)

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert argv[argv.index("--no-extensions") :] == [
        *profile,
        "--model",
        "some-model",
    ]


async def test_missing_pi_is_an_error_result(tmp_path):
    result = await run_pi(
        make_spec(tmp_path),
        tmp_path / "artifacts",
        20,
        Config(pi_command=["/nonexistent"]),
    )

    assert result.error is not None
    assert result.error.startswith("could not start pi: ")
    assert not result.settled
    assert result.exit_code is None


async def test_framing_unicode_separator(tmp_path):
    hostile = '{"type":"message_update","x":"a\u2028b\u2029c"}'
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"emit": [hostile], "outcome": {"status": "done"}}]},
    )
    artifacts = tmp_path / "artifacts"

    result = await run_pi(make_spec(tmp_path), artifacts, 20, pi_config(tmp_path))

    assert result.settled
    assert {"type": "message_update", "x": "a\u2028b\u2029c"} in records(artifacts)


async def test_non_json_record_fails_session(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"emit": ["not json"], "outcome": {"status": "done"}}]},
    )
    artifacts = tmp_path / "artifacts"

    result = await run_pi(make_spec(tmp_path), artifacts, 20, pi_config(tmp_path))

    assert not result.settled
    assert result.error is not None
    assert result.error.startswith("pi wrote a record that is not JSON")
    assert b"\nnot json\n" in (artifacts / "events.jsonl").read_bytes()


async def test_crash_is_not_settled(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"behaviour": "crash"}]},
    )

    result = await run_pi(make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path))

    assert not result.settled
    assert result.exit_code == 1
    assert result.tokens is None
    assert result.error == "pi exited with code 1 before agent_settled"


def message_end(stop_reason, **fields):
    message = {"role": "assistant", "stopReason": stop_reason, **fields}
    return json.dumps({"type": "message_end", "message": message})


@pytest.mark.parametrize(
    ("emitted", "model_error"),
    [
        ([message_end("error", errorMessage="429 rate limit")], "429 rate limit"),
        (
            [message_end("error", errorMessage="429 rate limit"), message_end("stop")],
            None,
        ),
    ],
)
async def test_model_error_is_that_of_the_last_model_call(
    tmp_path, emitted, model_error
):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"behaviour": "no_outcome", "emit": emitted}]},
    )

    result = await run_pi(make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path))

    assert result.settled
    assert result.error is None
    assert result.model_error == model_error


async def test_timeout_aborts(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"behaviour": "hang"}]},
    )
    artifacts = tmp_path / "artifacts"
    started = time.monotonic()

    result = await run_pi(make_spec(tmp_path), artifacts, 1, pi_config(tmp_path))

    assert time.monotonic() - started < 15
    assert result.timed_out
    assert not result.settled
    assert result.error == "timed out after 1s"
    assert {"type": "agent_settled", "aborted": True} in records(artifacts)


async def test_extension_ui_cancelled(tmp_path):
    notify = {
        "type": "extension_ui_request",
        "id": "ui-notify",
        "method": "notify",
        "message": "hello",
    }
    confirm = {
        "type": "extension_ui_request",
        "id": "ui-confirm",
        "method": "confirm",
        "title": "Allow?",
        "message": "Really?",
    }
    write_scenario(
        tmp_path / "scenario.json",
        {
            "execute": [
                {
                    "emit": [json.dumps(notify), json.dumps(confirm)],
                    "outcome": {"status": "done"},
                }
            ]
        },
    )

    result = await run_pi(make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path))

    # The fake pi exits without settling unless the confirm, and only the
    # confirm, is answered with a cancellation.
    assert result.settled
    assert result.error is None


async def test_handled_prompt_ends_session(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"behaviour": "handled"}]},
    )
    started = time.monotonic()

    result = await run_pi(make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path))

    assert time.monotonic() - started < 10
    assert not result.settled
    assert not result.timed_out
    assert result.error == "pi handled the prompt without starting a run"


async def test_shutdown_bounds_reader(tmp_path, monkeypatch):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    monkeypatch.setattr(pi_harness, "SHUTDOWN_GRACE_S", 0.5)
    read = pi_harness._Protocol.read

    async def read_then_hang(self):
        await read(self)
        await asyncio.Event().wait()

    monkeypatch.setattr(pi_harness._Protocol, "read", read_then_hang)

    async with asyncio.timeout(10):
        result = await run_pi(
            make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path)
        )

    assert result.settled
    assert result.error is None


async def wait_until_gone(pid):
    for _ in range(50):
        if process_is_gone(pid):
            return True
        await asyncio.sleep(0.1)
    return False


async def test_shutdown_kills_grandchild_holding_stdout(tmp_path, monkeypatch):
    pid_file = tmp_path / "grandchild.pid"
    write_scenario(
        tmp_path / "scenario.json",
        {
            "execute": [
                {
                    "outcome": {"status": "done", "summary": "ok"},
                    "grandchild_pid_file": str(pid_file),
                }
            ]
        },
    )
    monkeypatch.setattr(pi_harness, "SHUTDOWN_GRACE_S", 0.5)

    try:
        async with asyncio.timeout(10):
            result = await run_pi(
                make_spec(tmp_path), tmp_path / "a", 20, pi_config(tmp_path)
            )
    finally:
        grandchild = int(pid_file.read_text())
        # Whatever the harness did, don't leave the sleep behind.
        gone = await wait_until_gone(grandchild)
        if not gone:
            with contextlib.suppress(ProcessLookupError):
                os.kill(grandchild, signal.SIGKILL)

    assert result.settled
    assert result.error is None
    assert gone


class ScriptedPi:
    """Stands in for pi's protocol: replays `records`, keeps what was sent."""

    def __init__(self, records):
        self.records = asyncio.Queue()
        for record in records:
            self.records.put_nowait(record)
        self.sent = []

    async def send(self, command):
        self.sent.append(command)


async def test_unexpected_stats_shape_leaves_stats_unknown():
    """pi's stats may change shape; that must not fail the Session or Core."""
    shapes = [
        {"tokens": 5, "cost": "?"},
        {},
        {"tokens": {"total": "many"}, "cost": None},
        [1, 2],
    ]
    for data in shapes:
        pi = ScriptedPi(
            [
                {"type": "agent_settled", "aborted": False},
                {"type": "response", "id": "s1", "success": True, "data": data},
            ]
        )
        progress = pi_harness._Progress()

        await pi_harness._converse(cast("Any", pi), "go", progress)

        assert (progress.settled, progress.tokens, progress.cost_usd) == (
            True,
            None,
            None,
        )
        assert progress.error is None


def make_skill(root, name):
    (root / name).mkdir(parents=True)
    (root / name / "SKILL.md").write_text(f"---\nname: {name}\n---\nbody\n")
    return root / name


async def test_profile_flags_name_exactly_the_skills(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    skills = tmp_path / "skills"
    named = [make_skill(skills, "b"), make_skill(skills, "a")]
    make_skill(skills, "unnamed")
    spec = make_spec(tmp_path, skills=named)
    artifacts = tmp_path / "artifacts"
    config = fake_config(tmp_path)

    result = await run_pi(spec, artifacts, 20, config)

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert "--no-context-files" in argv
    assert "--no-skills" in argv
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "--skill"] == [
        str(p) for p in named
    ]
    assert argv.index("--append-system-prompt") < argv.index("--skill")
    assert argv[argv.index("--append-system-prompt") + 1] == str(spec.cwd / "AGENTS.md")


async def test_no_skills_named_gives_no_skill_flag(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    artifacts = tmp_path / "artifacts"

    await run_pi(make_spec(tmp_path), artifacts, 20, pi_config(tmp_path))

    assert "--skill" not in records(artifacts)[0]["argv"]


async def test_unknown_skill_is_an_error_and_pi_never_starts(tmp_path):
    spec = make_spec(tmp_path, skills=[tmp_path / "skills" / "ghost"])
    artifacts = tmp_path / "artifacts"

    result = await run_pi(spec, artifacts, 20, pi_config(tmp_path))

    assert result.error is not None
    assert "ghost" in result.error
    assert not result.settled
    assert not (artifacts / "events.jsonl").exists()


async def test_missing_agents_md_is_an_error(tmp_path):
    spec = make_spec(tmp_path)
    (spec.cwd / "AGENTS.md").unlink()

    result = await run_pi(spec, tmp_path / "artifacts", 20, pi_config(tmp_path))

    assert result.error is not None
    assert "AGENTS.md" in result.error
    assert not result.settled


@pytest.mark.parametrize("has_agents_md", [True, False])
async def test_an_untrusted_session_takes_nothing_from_its_workdir(
    tmp_path, has_agents_md
):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    prompt = tmp_path / "AGENTS.md"
    spec = make_spec(tmp_path, system_prompt_files=[prompt], trusted=False)
    if not has_agents_md:
        (spec.cwd / "AGENTS.md").unlink()
    artifacts = tmp_path / "artifacts"

    result = await run_pi(spec, artifacts, 20, pi_config(tmp_path))

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert argv[argv.index("--name") + 2 :] == [
        "--no-approve",
        "--no-context-files",
        "--append-system-prompt",
        str(prompt),
        "--model",
        Config().pi_model,
    ]


async def test_named_extensions_come_after_the_discovery_off_flags(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    extension = tmp_path / "pi-subagents"
    extension.mkdir()
    spec = make_spec(tmp_path, extensions=[extension])
    artifacts = tmp_path / "artifacts"
    profile = ["--no-extensions", "--no-skills"]
    config = fake_config(tmp_path, pi_args=profile)

    result = await run_pi(spec, artifacts, 20, config)

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert argv[argv.index("--no-extensions") :] == [
        *profile,
        "--extension",
        str(extension),
        "--model",
        config.pi_model,
    ]


async def test_excluded_tools_reach_pi_after_the_named_extensions(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    extension = tmp_path / "pi-subagents"
    extension.mkdir()
    spec = make_spec(
        tmp_path, extensions=[extension], exclude_tools=["subagents_enable", "x"]
    )
    artifacts = tmp_path / "artifacts"

    result = await run_pi(spec, artifacts, 20, pi_config(tmp_path))

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert argv[argv.index("--extension") :] == [
        "--extension",
        str(extension),
        "--exclude-tools",
        "subagents_enable,x",
        "--model",
        Config().pi_model,
    ]


async def test_the_specs_model_beats_the_configured_one(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    spec = make_spec(tmp_path, model="lens-model")
    artifacts = tmp_path / "artifacts"
    config = fake_config(tmp_path, pi_args=[], pi_model="session-model")

    result = await run_pi(spec, artifacts, 20, config)

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert [argv[i + 1] for i, a in enumerate(argv) if a == "--model"] == ["lens-model"]


async def test_no_extension_or_excluded_tool_adds_no_flag_for_one(tmp_path):
    write_scenario(
        tmp_path / "scenario.json",
        {"execute": [{"outcome": {"status": "done", "summary": "ok"}}]},
    )
    artifacts = tmp_path / "artifacts"

    result = await run_pi(make_spec(tmp_path), artifacts, 20, pi_config(tmp_path))

    assert result.error is None
    argv = records(artifacts)[0]["argv"]
    assert "--extension" not in argv
    assert "--exclude-tools" not in argv
    assert argv[argv.index("--model") + 1] == Config().pi_model


async def test_a_missing_extension_is_an_error_result_before_pi_starts(tmp_path):
    missing = tmp_path / "node_modules" / "pi-subagents"
    spec = make_spec(tmp_path, extensions=[missing])
    artifacts = tmp_path / "artifacts"

    result = await run_pi(spec, artifacts, 20, pi_config(tmp_path))

    assert result.error == (
        "could not build the Session profile: "
        f"extension 'pi-subagents' not found at {missing}"
    )
    assert not result.settled
    assert result.exit_code is None
    assert not (artifacts / "events.jsonl").exists()
