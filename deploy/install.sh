#!/usr/bin/env bash
# Install or update Core as a systemd user unit. Safe to re-run.
set -euo pipefail

REPO_URL="https://github.com/robbie-sp/robot.git"
CHECKOUT="$HOME/robot-core"
CONFIG_DIR="$HOME/.config/robot"
CONFIG_FILE="$CONFIG_DIR/config.toml"
UNIT_DIR="$HOME/.config/systemd/user"
UNIT_NAME="robot-core.service"

export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
uv_bin="$(command -v uv)"

if [ ! -d "$CHECKOUT/.git" ]; then
    git clone "$REPO_URL" "$CHECKOUT"
fi

cd "$CHECKOUT"
uv sync --all-packages
(cd platform/ui && npm ci && npm run build)

if [ ! -f "$CONFIG_FILE" ]; then
    mkdir -p "$CONFIG_DIR"
    cat > "$CONFIG_FILE" <<'CONFIG_EOF'
port = 8765
runtime_dir = "~/.local/share/robot"
owner_github_login = "robbie-sp"
repos = ["robbie-sp/robot"]
max_sessions = 2
github_sweep_minutes = 10
session_timeout_minutes = 120
validate_max_rounds = 2
merge_method = "squash"
pi_args = []
CONFIG_EOF
fi

# The unit's ExecStart assumes uv at %h/.local/bin/uv; point it at the real one.
mkdir -p "$UNIT_DIR"
sed "s|^ExecStart=%h/.local/bin/uv |ExecStart=$uv_bin |" \
    "deploy/$UNIT_NAME" > "$UNIT_DIR/$UNIT_NAME"

systemctl --user daemon-reload
systemctl --user enable --now robot-core

echo "Core installed and started."
echo "To keep it running when you are logged out, run: loginctl enable-linger $USER"
