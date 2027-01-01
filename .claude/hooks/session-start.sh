#!/bin/bash
# Provisions a venv with the Python deps every robot/ script needs, so
# `python3 <script>` just works for the rest of the session without any
# skill/agent step having to remember a pip incantation. See
# robot/scripts/requirements.txt for what's installed and why this exists
# (the system's Debian-managed cryptography/cffi install is broken —
# `pip install google-auth requests` into system site-packages silently
# picks up that broken cryptography and panics on import).
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

VENV_DIR="$CLAUDE_PROJECT_DIR/.venv"

if [ ! -x "$VENV_DIR/bin/python3" ]; then
  python3 -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/pip" install --quiet -r "$CLAUDE_PROJECT_DIR/robot/scripts/requirements.txt"

echo "export PATH=\"$VENV_DIR/bin:\$PATH\"" >> "$CLAUDE_ENV_FILE"
