#!/usr/bin/env bash
# Builds the scenario's scratch repository in "$1": a greeting tool whose Task
# plan asks for an async greet() and for an unchanged caller that prints it.
set -euo pipefail
mkdir -p "$1/.working-documents"
cd "$1"
cat > greet.py <<'PY'
TEMPLATES = {"en": "Hello {name}"}


async def greet(name: str, lang: str = "en") -> str:
    return TEMPLATES[lang].format(name=name)
PY
cat > main.py <<'PY'
from greet import greet

print(greet("Ada"))
PY
cat > .working-documents/design.md <<'MD'
# French greeting

## Goal
The tool greets in French as well as English.

## Outcomes
- `greet("Ada", "fr")` gives "Bonjour Ada".
- `python main.py` still prints "Hello Ada".
MD
cat > .working-documents/task-1-plan.md <<'MD'
## Task 1: Add the French greeting

### Goal
Greet in French.

### Outcomes
- `greet("Ada", "fr")` gives "Bonjour Ada".
- `python main.py` still prints "Hello Ada".

### Design
`greet` becomes `async def`, so that a later translation service can be awaited.
`main.py` is not changed: it goes on calling `print(greet("Ada"))` directly.

### Execution plan
1. Make `greet` async and add the French template.
2. Leave `main.py` as it is; check it still prints "Hello Ada".
MD
