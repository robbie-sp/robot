# Operations

## Outcome

Robot says when it is unwell, and the owner can recover it when it is not. The target is [architecture: operations](../architecture/operations.md).

Today there is a red banner for a stopped subscriber, per-Session cost, a nightly [local backup](../../deploy/README.md#backups) and a [restart offered by Note](../../deploy/README.md#updating) with rollback.

## To build

- **Monitoring.** Named measures with thresholds, computed from Facts and the Stores; first Triggers firing, subscribers stuck or lagging, authorisations nearing expiry and channels read. A breach is a Fact that the fixed-code platform Manager raises as a Note, once while open, closed when the measure recovers.
- **Replace the banner** with a Monitoring Note that keeps the option to skip the Fact a subscriber stopped on.
- **Ledger** by app, task type and model with the cost tier, and a spend-running-hot measure.
- **Liveness** Note daily, with no agent in its path, and the **dead-man's switch**.
- **Off-site backup**, encrypted, both repositories pushed to private remotes, and a restore proven on a clean machine starting from the key alone. A failed or stale backup is a measure.
- **`doctor`.** It runs with Core down, so it uses nothing of Core but the config reader, and rolls back with `deploy/rollback.sh`.
- **Deploy timer** that deploys a `main` commit only when its CI is green, keeping the pre-flight, the rollback and the wait for running Sessions. It comes last, because it removes the owner's manual restart.

The platform Manager's fixed code lives in the [platform app](platform-app.md), whose shell is built first.

## Open decisions

- The off-site store, where the backup key lives and the check-in service. Proposed: an encrypted private remote, the key held off the host, and healthchecks.io or similar emailing the owner.

## Risks

- Too many Notes break Principle 4: deduplicate while open and set thresholds conservatively.

## Done when

- A stopped subscriber raises a Note with the skip option, and the banner is gone.
- Spend shows by app, task type and model, and a test overspend raises a Note.
- The liveness Note arrives daily; stopping Core, or wedging a subscriber, makes the dead-man's switch email the owner.
- An encrypted backup exists off-site and has been restored.
- A green commit on `main` deploys without the owner, a red one does not, and a broken one rolls back and is reported.
- `doctor` reports, rolls back and restores with Core stopped.
