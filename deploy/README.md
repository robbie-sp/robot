# Deploy

Core runs as a systemd user unit from its own checkout, `~/robot-core`.

## Installing

```sh
deploy/install.sh
```

It needs `uv`, Node.js and npm, `gh` logged in and pi logged in, and is safe to re-run. It writes `~/.config/robot/config.toml` with every setting commented at its default, and `~/.config/robot/env` for variables Core needs. Sessions get none of Core's environment: what they need goes in `session_env` in the config file. Run `loginctl enable-linger $USER` to keep it running when logged out.

## Updating

After a merge that changes Core, a Note offers a restart: now, or when no Session is running. The new code is pre-flighted against a copy of the database before Core exits. Nothing deploys by itself.

## Rollback

If Core keeps failing to start, systemd runs [`rollback.sh`](rollback.sh), which returns to the last commit it started on and restores the database copy if a migration ran since. The script documents itself.

## Backups

A nightly timer writes `core.db` and the artifacts to `backup_dir`, by default inside the runtime directory, and prunes those older than `backup_keep_days`. They are local: point `backup_dir` at a synced folder to get them off the machine.
