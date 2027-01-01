# Platform

Core, the Python package `core`, and its [web client](ui/README.md). The [architecture](../docs/architecture/README.md) is what it is built towards; the [roadmap](../docs/roadmap/README.md) is what it does not yet do.

## Code map

| Path in `core/` | Holds |
|---|---|
| `route/`, `history/` | Requests, the Fact log, projectors and subscribers |
| `policy/` | Autonomy, capability scope, trust |
| `inbox/` | Notes |
| `work/` | Projects, Tasks, Steps, and Sessions with their runner and pi harness |
| `triggers/`, `sources/` | Standing rules; sweeping channels and assigning trust |
| `registry/` | Loading and installing apps |
| `broker/`, `tools/` | Tools for Sessions; the GitHub Tool |
| `client/`, `notifier/` | The HTTP API and WebSocket |
| `wiring.py` | How the parts are put together |

Each package's docstring says more. `migrations/` holds Core's Alembic branch, and [`check`](check) and [`setup`](setup) are the repository's scripts.

## Decisions

- **State tables change only through projectors**, in the transaction that appends the Fact, so the two cannot disagree. Apps' tables are guarded by SQLite's authorizer, which refuses a write from anything but that app's projectors.
- **Gates are derived, never asserted.** A requester cannot choose which gate its change passes.
- **Core holds no app's terms.** It imports an app only through the manifest's runtime, and reaches optional behaviour through optional protocols.
- **pi over RPC, not its SDK**, and everything pi-specific in `work/sessions/harness/`, so the harness is replaceable.
- **A Session gets none of Core's environment**, and loads only the Skills and extensions its Step names, so it does not vary with the machine.
- **A stopped subscriber stops alone.** Core runs on and shows it, with the option to skip the Fact, rather than losing it silently.
- **A restart is pre-flighted** against a copy of the database before Core exits to take new code.
