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
ROLLBACK_UNIT_NAME="robot-core-rollback.service"

export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
uv_bin="$(command -v uv)" || { echo "uv not found" >&2; exit 1; }

gh auth status >/dev/null 2>&1 || { echo "gh is not logged in: run 'gh auth login'" >&2; exit 1; }
gh auth setup-git
[ -d "$HOME/.pi" ] || { echo "~/.pi not found: run pi once to log in" >&2; exit 1; }

if [ ! -d "$CHECKOUT/.git" ]; then
    git clone "$REPO_URL" "$CHECKOUT"
fi
"$CHECKOUT/deploy/update.sh" "$CHECKOUT"
cd "$CHECKOUT"

if [ ! -f "$CONFIG_FILE" ]; then
    mkdir -p "$CONFIG_DIR"
    (umask 077 && cat > "$CONFIG_FILE") <<'CONFIG_EOF'
# Robot Core's configuration. Every setting is commented out at its default:
# uncomment a line and change its value to override it.

# port = 8765
# runtime_dir = "~/.local/share/robot"
# owner_github_login = "robbie-sp"
# max_sessions = 2
# broker_enabled = false
# github_sweep_minutes = 10
# session_sweep_seconds = 60
# trigger_tick_seconds = 30
# trigger_grace_seconds = 120
# session_timeout_minutes = 120
# merge_method = "squash"
# pi_args = ["--no-extensions", "--no-skills", "--no-prompt-templates", "--no-themes", "--no-context-files"]
# pi_model = "anthropic/claude-sonnet-5-6"
# core_repo = "robbie-sp/robot"
# core_ref = "main"
# pi_command = ["pi"]
# Variables for Sessions, which get none of Core's own environment: each one
# adds to or replaces those Core builds (HOME, USER, LOGNAME, SHELL, PATH, LANG).
# A value is used as written (no ~ or $ expansion). A GH_TOKEN or provider API
# key that Sessions need goes here; this file must then be private (chmod 600).
# session_env = {}
# gh_bin = "gh"
# gh_timeout_s = 120
# git_timeout_s = 600
# git_remote_template = "https://github.com/{repo}.git"
# git_user_name = "robot"
# git_user_email = "13321909+robbie-sp@users.noreply.github.com"
# backup_dir = "~/.local/share/robot/backups"  # unset by default: <runtime_dir>/backups
# backup_keep_days = 14
# apps_dir = "~/robot-core/apps"
# checkout_dir = "~/robot-core"
# update_timeout_s = 1200

# Each app's settings, in a table of its own.
# [apps.development]
# repos = ["robbie-sp/robot"]
# validate_max_rounds = 2
# base_branch = "main"
# stack_depth = 2  # Tasks in flight at once, each on the one before; 1 is off
# Per Step kind, over pi_model. Setting it replaces all three entries.
# models = { manage = "anthropic/claude-opus-5-6", design = "anthropic/claude-opus-5-6", plan = "anthropic/claude-opus-5-6" }
# lens_models = {} # per review lens: a mid-tier model, ideally from another
#                  # provider than execute's, e.g. { correctness = "<p>/<m>" }
# setup = { "robbie-sp/robot" = ["platform/setup"] } # per repo: run in every
#                  # Session's worktree before the agent starts

# [apps.noticeboard]
# route_to = "development"
CONFIG_EOF
fi

# Optional environment for the service (GH_TOKEN, provider API keys); keep it private.
# It reaches Core only: what Sessions need goes in session_env in the config file.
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
cp "deploy/$ROLLBACK_UNIT_NAME" "$UNIT_DIR/$ROLLBACK_UNIT_NAME"

systemctl --user daemon-reload
systemctl --user enable robot-core
# A unit that hit its start limit refuses a restart until it is reset.
systemctl --user reset-failed robot-core || true
systemctl --user restart robot-core
systemctl --user enable --now robot-core-backup.timer

if ! systemd-run --user --wait --pipe --quiet gh auth status >/dev/null 2>&1; then
    echo "WARNING: gh cannot read its keyring token from a systemd user service." >&2
    echo "Put GH_TOKEN=<token> in $ENV_FILE, which reaches Core only, and for Sessions" >&2
    echo "add GH_TOKEN to session_env in $CONFIG_FILE (chmod 600 it)." >&2
    echo "Then run: systemctl --user restart robot-core" >&2
fi

echo "Core installed and started."
echo "To keep it running when you are logged out, run: loginctl enable-linger $USER"
