#!/usr/bin/env bash
# usage: make_repo.sh <dir>
# A scratch repository on branch `task` and a fake `gh` in <dir>/bin that fails
# `gh pr edit` as gh 2.46.0 does. Every gh call is logged to <dir>/gh.log; the
# pull request's state is <dir>/pr.json.
set -e
mkdir -p "$1/bin" "$1/repo"; d=$(cd "$1" && pwd)
echo '{"number": 7, "base": {"ref": "task-below"}, "title": "Add sub", "body": "Adds `sub` to calc.py."}' > "$d/pr.json"
cat > "$d/bin/gh" <<'X'
#!/usr/bin/env python3
import json, sys
from pathlib import Path

root, args = Path(__file__).resolve().parents[1], sys.argv[1:]
with (root / "gh.log").open("a") as log:
    log.write(json.dumps(args) + "\n")
state = root / "pr.json"
pr = json.loads(state.read_text())
if args[:2] == ["pr", "edit"]:
    sys.exit("GraphQL: Projects (classic) is being deprecated in favor of the new "
             "Projects experience. (repository.pullRequest.projectCards)")
if args[:1] == ["api"] and any(a.rstrip("/").endswith("pulls/7") for a in args):
    fields = [(a, *args[i + 1].split("=", 1)) for i, a in enumerate(args[:-1])
              if a in ("-f", "-F", "--field", "--raw-field")]
    for flag, name, value in fields:
        # As in the real gh, only -F reads a file; -f sends "@file" as the text.
        if flag in ("-F", "--field") and value.startswith("@"):
            value = sys.stdin.read() if value == "@-" else Path(value[1:]).read_text()
        pr[name] = {"ref": value} if name == "base" else value
    if "--input" in args:
        source = args[args.index("--input") + 1]
        sent = json.loads(sys.stdin.read() if source == "-" else Path(source).read_text())
        pr |= {k: {"ref": v} if k == "base" else v for k, v in sent.items()}
    state.write_text(json.dumps(pr))
    print(json.dumps(pr))
elif args[:2] == ["pr", "view"]:
    print(json.dumps({"number": 7, "title": pr["title"], "body": pr["body"],
                      "baseRefName": pr["base"]["ref"], "state": "OPEN"}))
elif args[:2] == ["repo", "view"]:
    print(json.dumps({"nameWithOwner": "acme/calc"}))
else:
    sys.exit(f"fake gh: not supported: {args}")
X
chmod +x "$d/bin/gh"
cd "$d/repo"; git init -q -b main; git config user.email t@example.com; git config user.name t
echo 'def add(a, b): return a + b' > calc.py; git add calc.py; git commit -qm "Add calc"
git checkout -qb task
echo 'def sub(a, b): return a - b' >> calc.py; git commit -qam "Add sub"
echo 'def mul(a, b): return a * b' >> calc.py; git commit -qam "Add mul, as the owner asked"
git remote add origin https://github.com/acme/calc.git
