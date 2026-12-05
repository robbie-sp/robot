"""A fake pi: speaks the RPC subset the harness uses and acts out a scenario.

Run as `[sys.executable, this file]`. Standalone: stdlib, `git`, and the `gh` on
`PATH` (the fake gh in tests). `FAKE_PI_SCENARIO` names a JSON file
`{"<kind-key>": [entry, ...]}`; the kind key is `project-plan` for a Project
Step (empty `ROBOT_TASK_ID`), else `ROBOT_STEP_KIND`. Each prompt consumes the next
entry of its kind; the counters, and the PR opened on each branch, live in
`<scenario>.state` under the lock `<scenario>.lock`.

An entry: `{"behaviour": "normal"|"crash"|"hang"|"no_outcome"|"bad_json"|
"handled",
"edits": {path: content}, "commit": bool, "push": bool, "open_pr": bool,
"comment": str|null, "outcome": {...}, "emit": [raw lines],
"grandchild_pid_file": path, "broker_calls": [{"tool", "args"}],
"broker_replies_file": path, "gateway_call_file": path}`. `broker_calls` are made
over `ROBOT_BROKER_SOCKET` and the raw JSON-RPC replies written to
`broker_replies_file`. `gateway_call_file` makes the fake read `models.json` in
`PI_CODING_AGENT_DIR`, call its `anthropic` `baseUrl` with `ROBOT_MODEL_TOKEN` as the
key, and write `{"env", "files", "status", "body"}` there. `grandchild_pid_file`
makes the fake leave a `sleep 300` behind that inherits its stdout, and write the
sleep's pid there.
In the outcome, the value `"$PR"` becomes the branch's PR number, `"$SHA"` the
HEAD commit, and `"$ANSWERS"` an answer per finding and comment the prompt
lists, which a done execute outcome must carry.
An emitted dialog `extension_ui_request` must be answered by exactly
`{"type": "extension_ui_response", "id": <its id>, "cancelled": true}`, or the
fake exits with code 3 without settling. `handled` answers the prompt with
disposition `handled` and starts no run.
"""

import fcntl
import json
import os
import re
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

TOKENS = 1234
COST_USD = 0.5
DIALOG_METHODS = {"select", "confirm", "input", "editor"}
DEFAULT_OUTCOME = {"status": "done", "summary": "fake pi did its work"}


def send(record):
    """Write one record: a dict as JSON, a str as the raw line."""
    line = record if isinstance(record, str) else json.dumps(record)
    sys.stdout.buffer.write(line.encode() + b"\n")
    sys.stdout.buffer.flush()


def read_command():
    line = sys.stdin.buffer.readline()
    return None if not line else json.loads(line)


def run(*command):
    return subprocess.run(
        command, check=True, capture_output=True, text=True
    ).stdout.strip()


@contextmanager
def locked_state():
    scenario = os.environ["FAKE_PI_SCENARIO"]
    with Path(f"{scenario}.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = Path(f"{scenario}.state")
        state = (
            json.loads(path.read_text()) if path.exists() else {"next": {}, "prs": {}}
        )
        yield state
        path.write_text(json.dumps(state))


def kind_key():
    if os.environ["ROBOT_TASK_ID"] == "":
        return "project-plan"
    return os.environ["ROBOT_STEP_KIND"]


def take_entry(key):
    scenario = json.loads(Path(os.environ["FAKE_PI_SCENARIO"]).read_text())
    with locked_state() as state:
        index = state["next"].get(key, 0)
        state["next"][key] = index + 1
    return scenario[key][index]


def branch():
    return run("git", "rev-parse", "--abbrev-ref", "HEAD")


def branch_pr():
    with locked_state() as state:
        return state["prs"][branch()]


def open_pr(key):
    # Draft, as execute opens one; the Manager marks it ready at the merge gate.
    url = run(
        "gh", "pr", "create", "--draft", "--title", f"fake pi {key}", "--body", "fake"
    )
    number = int(url.rsplit("/", 1)[1])
    with locked_state() as state:
        state["prs"][branch()] = number
    return number


def act(entry, key):
    """Apply the entry's edits, commit, push, PR and comment, in that order."""
    if "grandchild_pid_file" in entry:
        grandchild = subprocess.Popen(["sleep", "300"])
        Path(entry["grandchild_pid_file"]).write_text(str(grandchild.pid))
    for name, content in entry.get("edits", {}).items():
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    if entry.get("commit"):
        run("git", "add", "-A")
        run("git", "commit", "-m", f"fake pi: {key}")
    if entry.get("push"):
        run("git", "push", "-u", "origin", "HEAD")
    if entry.get("open_pr"):
        open_pr(key)
    if "broker_calls" in entry:
        replies = broker_calls(entry["broker_calls"])
        Path(entry["broker_replies_file"]).write_text(json.dumps(replies))
    if "gateway_call_file" in entry:
        Path(entry["gateway_call_file"]).write_text(json.dumps(gateway_call()))
    if entry.get("comment") is not None:
        run("gh", "pr", "comment", str(branch_pr()), "--body", entry["comment"])


ITEM = re.compile(r"\s+- \[([^\]]+)\]")


def answers(message):
    """An answer per finding and comment the prompt's Input section lists.

    The ids of comment items are database ids, so a scenario cannot name them;
    reading them off the prompt is what a real Session does too.
    """
    prefix = None
    found = []
    for line in message.splitlines():
        if line.startswith("- findings:"):
            prefix = ""
        elif line.startswith("- comments:"):
            prefix = "comment:"
        elif line.startswith("- "):
            prefix = None
        elif prefix is not None and (item := ITEM.match(line)):
            found.append(
                {
                    "to": prefix + item.group(1),
                    "disposition": "fixed",
                    "evidence": "see the commit",
                }
            )
    return found


def gateway_call():
    """Call the model as pi would: by `models.json`, with the Session's token."""
    agent_dir = Path(os.environ["PI_CODING_AGENT_DIR"])
    models = json.loads((agent_dir / "models.json").read_text())
    base_url = models["providers"]["anthropic"]["baseUrl"]
    token = os.environ["ROBOT_MODEL_TOKEN"]
    request = urllib.request.Request(  # noqa: S310
        f"{base_url}/v1/messages",
        data=json.dumps({"model": "m", "messages": []}).encode(),
        headers={"x-api-key": token, "content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as reply:  # noqa: S310
            status, body = reply.status, reply.read().decode()
    except urllib.error.HTTPError as exc:
        status, body = exc.code, exc.read().decode()
    return {
        "env": {
            k: v
            for k, v in os.environ.items()
            if k.startswith(("ROBOT_", "ANTHROPIC_", "PI_"))
        },
        "files": sorted(p.name for p in agent_dir.iterdir()),
        "status": status,
        "body": body,
    }


def broker_calls(calls):
    """Make each `{"tool", "args"}` call over `ROBOT_BROKER_SOCKET`; return replies."""
    sock = socket.socket(socket.AF_UNIX)
    sock.connect(os.environ["ROBOT_BROKER_SOCKET"])
    reader = sock.makefile("rb")
    replies = []
    for number, call in enumerate(calls, 1):
        message = {
            "jsonrpc": "2.0",
            "id": number,
            "method": "tools/call",
            "params": {"name": call["tool"], "arguments": call.get("args", {})},
        }
        sock.sendall(json.dumps(message).encode() + b"\n")
        replies.append(json.loads(reader.readline()))
    sock.close()
    return replies


def resolve(value, message):
    """Replace the `$PR`, `$SHA` and `$ANSWERS` placeholders in an outcome."""
    if value == "$PR":
        return branch_pr()
    if value == "$SHA":
        return run("git", "rev-parse", "HEAD")
    if value == "$ANSWERS":
        return answers(message)
    if isinstance(value, dict):
        return {k: resolve(v, message) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, message) for v in value]
    return value


def await_cancellation(ui_id):
    expected = {"type": "extension_ui_response", "id": ui_id, "cancelled": True}
    answer = read_command()
    if answer != expected:
        sys.stderr.write(f"expected {expected}, got {answer}\n")
        sys.exit(3)


def emit(lines):
    for line in lines:
        send(line)
        record = json.loads(line)
        if (
            record.get("type") == "extension_ui_request"
            and record.get("method") in DIALOG_METHODS
        ):
            await_cancellation(record["id"])


def prompt(command):
    key = kind_key()
    entry = take_entry(key)
    behaviour = entry.get("behaviour", "normal")
    send(
        {
            "id": command.get("id"),
            "type": "response",
            "command": "prompt",
            "success": True,
            "data": {"disposition": "handled" if behaviour == "handled" else "started"},
        }
    )
    if behaviour == "handled":
        return
    send({"type": "agent_start"})
    emit(entry.get("emit", []))
    if behaviour == "crash":
        sys.exit(1)
    if behaviour == "hang":
        return
    act(entry, key)
    outcome_path = Path(os.environ["ROBOT_OUTCOME_PATH"])
    if behaviour == "normal":
        outcome = resolve(entry.get("outcome", DEFAULT_OUTCOME), command["message"])
        outcome_path.write_text(json.dumps(outcome))
    elif behaviour == "bad_json":
        outcome_path.write_text("{not json")
    send({"type": "agent_end", "messages": [], "willRetry": False})
    send({"type": "agent_settled", "aborted": False})


def main():
    send(
        {
            "type": "fake_pi_started",
            "argv": sys.argv[1:],
            "cwd": str(Path.cwd()),
            "robot_env": {
                k: v for k, v in os.environ.items() if k.startswith("ROBOT_")
            },
        }
    )
    while (command := read_command()) is not None:
        match command["type"]:
            case "prompt":
                prompt(command)
            case "get_session_stats":
                send(
                    {
                        "id": command.get("id"),
                        "type": "response",
                        "command": "get_session_stats",
                        "success": True,
                        "data": {"tokens": {"total": TOKENS}, "cost": COST_USD},
                    }
                )
            case "abort":
                send({"type": "response", "command": "abort", "success": True})
                send({"type": "agent_settled", "aborted": True})
            case other:
                send(
                    {
                        "type": "response",
                        "command": other,
                        "success": False,
                        "error": f"fake pi does not support {other}",
                    }
                )


if __name__ == "__main__":
    main()
