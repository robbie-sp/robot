#!/usr/bin/env bash
# Install or update Core as a systemd user unit. Safe to re-run.
set -euo pipefail

REPO_URL="https://github.com/robbie-sp/robot.git"
CHECKOUT="$HOME/robot-core"
CONFIG_DIR="$HOME/.config/robot"
CONFIG_FILE="$CONFIG_DIR/config.toml"
UNIT_DIR="$HOME/.config/systemd/user"
ENV_FILE="$CONFIG_DIR/env"
UNIT_NAME="robot-core.service"
BACKUP_UNIT_NAME="robot-core-backup.service"
BACKUP_TIMER_NAME="robot-core-backup.timer"

export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
uv_bin="$(command -v uv)" || { echo "uv not found" >&2; exit 1; }

gh auth status >/dev/null 2>&1 || { echo "gh is not logged in: run 'gh auth login'" >&2; exit 1; }
gh auth setup-git
[ -d "$HOME/.pi" ] || { echo "~/.pi not found: run pi once to log in" >&2; exit 1; }

if [ -d "$CHECKOUT/.git" ]; then
    git -C "$CHECKOUT" pull --ff-only
else
    git clone "$REPO_URL" "$CHECKOUT"
fi

cd "$CHECKOUT"
uv sync --frozen
(cd platform/ui && npm ci && npm run build)

if [ ! -f "$CONFIG_FILE" ]; then
    mkdir -p "$CONFIG_DIR"
    cat > "$CONFIG_FILE" <<'CONFIG_EOF'
port = 8765
runtime_dir = "~/.local/share/robot"
owner_github_login = "robbie-sp"
max_sessions = 2
github_sweep_minutes = 10
session_timeout_minutes = 120
merge_method = "squash"
CONFIG_EOF
fi

# Optional environment for the service (GH_TOKEN, provider API keys); keep it private.
if [ ! -f "$ENV_FILE" ]; then
    mkdir -p "$CONFIG_DIR"
    (umask 077 && : > "$ENV_FILE")
fi

# The units' ExecStart assumes uv at %h/.local/bin/uv; point it at the real one.
mkdir -p "$UNIT_DIR"
for unit in "$UNIT_NAME" "$BACKUP_UNIT_NAME"; do
    sed "s|^ExecStart=%h/.local/bin/uv |ExecStart=$uv_bin |" \
        "deploy/$unit" > "$UNIT_DIR/$unit"
done
cp "deploy/$BACKUP_TIMER_NAME" "$UNIT_DIR/$BACKUP_TIMER_NAME"

systemctl --user daemon-reload
systemctl --user enable robot-core
systemctl --user restart robot-core
systemctl --user enable --now robot-core-backup.timer

if ! systemd-run --user --wait --pipe --quiet gh auth status >/dev/null 2>&1; then
    echo "WARNING: gh cannot read its keyring token from a systemd user service." >&2
    echo "Put GH_TOKEN=<token> in $ENV_FILE and run: systemctl --user restart robot-core" >&2
fi

echo "Core installed and started."
echo "To keep it running when you are logged out, run: loginctl enable-linger $USER"
