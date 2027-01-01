# Operations

## Stores

| Store | Medium |
|---|---|
| **State (system)**: Inbox, Tasks, Projects, Triggers, Policy and trust settings, Registry, Ledger, Session metadata, and the History log | `core.db` (SQLite). History is an append-only table: the database rejects update and delete; the other tables are projections of it, in the same file, so both commit together |
| **State (apps)**: each app's operational state and durable domain data | Tables in `core.db`, projected from the log like Core's; schema and migrations in the app package. Written only by the app's projectors, read by anyone |
| **Knowledge** | Separate private git repo of markdown |
| **Evals** | Cases in the monorepo with their app; results in `core.db` |
| **Artifacts**: transcripts, staged Deliverables, and documents apps keep as records | Filesystem |
| **Secrets** | A file readable only by Core's user; included in backups only encrypted |

**Migrations** are Alembic revisions, Core's and one branch per app, applied at startup after a backup of the database file. They are forward-only: rollback restores that copy.

**Knowledge** is markdown pages organised by scope (platform, app, project, subject) and cross-linked like an LLM-maintained wiki. Front-matter carries scope, provenance (the Sessions and Notes it came from), when it was last confirmed, and status: active, or archived with a reason. A proposal the owner declines is recorded as declined so it is not proposed again. A change is an ordinary staged Deliverable, reviewed in the Inbox and committed by the Knowledge component with its provenance. It is kept apart from the monorepo because it is personal data that changes constantly and should not trigger tests or deploys.

**Backup.** SQLite files and artifacts are backed up off-site; both repos are pushed to private remotes.

## Monitoring

Monitoring has one responsibility: **measurement**. It subscribes to Facts and reads the Stores to compute:

- **health**: each app's current health against its manifest's definition; Triggers firing; channels being read; Tools usable; authorisations nearing expiry; log subscribers stuck or lagging;
- **activity**: Sessions run, Notes raised, answered and ignored, messages sent, warnings and failures, items more than one app reacted to;
- **cost**: spend by app, task type and model;
- **learning loop**: verification-set size and pass rate per app, Knowledge proposals accepted and declined, Knowledge past its freshness;
- **quality**: first-time approval rate, owner corrections and declines, edits made to Deliverables before approval.

A threshold breach is recorded as a Fact; a platform-app Trigger hands it to the platform Manager role, which raises the Note. Measures are browsable as a platform-app View; nothing relies on the owner looking.

## Deploy

When `main` has a new commit with passing tests, a systemd timer on rob-mini runs the deploy script: pull, sync dependencies, copy the databases, migrate, restart Core. If Core fails to come up, the owner rolls back by checking out the previous commit and restoring the copies, by hand or with `doctor`. Invariant 2 is satisfied at merge, where the owner reviews every platform change; deploying is mechanical.

## Out of band

Diagnosing a failed platform is [out of band](../specification.md#boundaries). The architecture provides three things for it:

- **Liveness delivery:** a daily Info Note at a fixed time, raised by fixed code in the platform app's Manager role (Invariant 6).
- **Dead-man's switch:** Core pings an external check-in service on a schedule, only while every log subscriber is keeping up; if the pings stop, that service emails the owner. A dead process and a stuck pipeline are both noticed without the owner looking.
- **`doctor`:** a command-line tool on rob-mini that works when Core does not: status of Core, Stores, containers and tailnet; rollback; restoring a backup.
