# Operations: monitoring, ledger, backup, deploy and doctor

## Outcome

Robot tells the owner when it is unwell, and the owner can recover it when it is not. Monitoring measures health, activity, cost and quality and raises a Note when a threshold is crossed. The Ledger shows spend by app, task type and model. A daily liveness Note and an external dead-man's switch mean a dead or stuck platform is noticed without looking (specification Principle 4, Invariant 6). Databases and artifacts are backed up off-site and restores are proven. Deploys run from a timer behind a passing test gate. `doctor` works when Core does not. The red banner is gone, replaced by a Monitoring Note.

## Scope

**In** (platform architecture §14, §15, §17, §18, §24):
- **Monitoring measures.** Computed from Facts and the Stores, not from a separate pipeline:
  - health: Triggers firing, channels being read, Tools usable, authorisations nearing expiry, log subscribers stuck or lagging, and each app's health against its manifest definition;
  - activity: Sessions run, Notes raised, answered and ignored, messages sent, warnings and failures;
  - cost: from the Ledger.
- **Threshold breach as a Fact**, handed by a platform-app Trigger to the platform Manager role (fixed code), which raises the Note (§15). Measures are browsable as a platform-app View.
- **Ledger beyond per-Session cost:** spend by app, task type and model, with the cost tier (specification: Ledger), and a spend-running-hot measure.
- **Liveness delivery:** a daily Info Note at a fixed time, raised by fixed code in the platform Manager role.
- **Dead-man's switch:** Core pings an external check-in service only while every log subscriber keeps up. The service emails the owner when pings stop.
- **Off-site backup and restore:** encrypted `core.db` (and later `state/<app>.db`) and artifacts leave the host. Both repos are pushed to private remotes. A restore procedure is written and exercised.
- **Deploy timer with test gate:** when `main` has a new commit with passing tests, a systemd timer pulls, syncs, copies databases, migrates and restarts Core (§17).
- **`doctor`:** status of Core, Stores, containers and tailnet; rollback; restore a backup.
- **Replacing the red banner** with a Monitoring Note, keeping the option to skip the Fact a subscriber stopped on.

**Out** (with the project that owns each item):
- Eval, learning-loop and quality measures, Knowledge freshness, and the automated restore drill: Knowledge, Evals, Ratchet and Learnings. This brief leaves the measure registry open for them (§20: "a platform Trigger and a Monitoring measure").
- Per-app state files and Triggers as data: Core completion. The model gateway and isolated Sessions: [Session isolation](session-isolation.md). The Ledger Tasks here read the usage the Session runner records, and the gateway's records once it lands.
- The platform app's agent Manager and its front-door behaviour: Platform app and front door. This brief delivers only the fixed-code role that raises Monitoring and liveness Notes.
- Rendering Monitoring Views as A2UI and Web Push delivery of Notes: Client UI briefs. Views here use whatever the client renders today.
- The check script and CI that provide the test gate: Standards and Skills foundation.
- Per-Session cost ceilings and model tiers (§20 deferred).

## Depends on

- **Standards and Skills foundation** (its Task 3): CI that runs `platform/check` is the test gate the deploy timer reads.
- **Core completion**, for some Tasks only:
  - Triggers as data (its Task 8) so Monitoring Triggers are not rebuilt in code;
  - per-app state files (its Task 14) so backup and restore cover every file. Operations backup must be written to enumerate the files, so it works before and after.
- **Platform app and front door**, its Task 1 only: it creates `apps/platform/`, where Task 2 here puts the fixed-code role.
- Nothing from the Development app project.

## Can run in parallel with

- **Development app**, from the start: no shared files beyond `platform/core/` modules that Core completion also orders.
- **Core completion**, with care: Operations Tasks touch the Fact log reader, health view and deploy scripts, not Sessions or Sources. Avoid the same week as Core's state-file move.
- **Client UI projects:** the Monitoring Note is an ordinary Note, so they need not wait.
- Within this project, the backup lane (Tasks 7–8), the deploy and recovery lane (9–12) and the monitoring lane (1–6) are independent.

## Proposed Tasks

Each one pull request. Lane A is monitoring, B is backup, C is deploy and recovery.

**Lane A: Monitoring**

1. **Measure framework and first health measures.** Monitoring subscribes to Facts and reads the Stores to compute named measures with thresholds. A breach is recorded as a Fact. First measures: Triggers firing, log subscribers stuck or lagging, authorisations nearing expiry, channels read. It sits first because every later Task adds a measure to it.
2. **Platform Manager role: Monitoring Notes.** Builds on `apps/platform/`, which [Platform app and front door](platform-app-and-front-door.md) Task 1 creates first (that Task is a refactor of the noticeboard's forwarding and lands early in phase 1). A platform-app Trigger on breach Facts hands them to the fixed-code Manager role, which raises the Note (deduplicated while open, closed when the measure recovers). Needs Task 1.
3. **Replace the red banner.** A stopped log subscriber becomes a Monitoring Note carrying the skip-the-Fact option; the banner goes. The health view keeps sweep status, running Sessions and the pending restart. Needs Task 2.
4. **Ledger by app, task type and model.** Record each model call's app, task type, model and cost tier against its Session. The Ledger's History stays a projection. Record from the pi usage the Session runner reads, through one seam that Session isolation's gateway later feeds. Independent of Tasks 1–3.
5. **Activity and cost measures, with the spend measure.** Sessions run, Notes raised, answered and ignored, failures; spend by app against a configured expectation, raising a Note when running hot. Needs Tasks 1 and 4.
6. **Monitoring View.** A platform-app View of the measures in today's client. Needs Task 5. It is last in the lane as it only displays.

**Lane B: Backup**

7. **Off-site backup.** The nightly backup is encrypted and copied to a remote the owner chooses (decision in Risks); the Secrets file is included only encrypted; both repos are pushed to private remotes. A failed or stale backup is a Monitoring measure. Needs Task 1 for the measure only.
8. **Restore procedure and proof.** A documented restore of databases and artifacts onto a clean host, exercised once, with the result recorded. `doctor` (Task 11) wraps it later. Needs Task 7.

**Lane C: Deploy and recovery**

9. **Liveness delivery.** A daily Info Note at a fixed time from the fixed-code Manager role, with no agent in the path. Needs Task 2.
10. **Dead-man's switch.** Core pings the external service on a schedule only while every log subscriber is keeping up. The service and its email alert are set up and tested by stopping the pings. Independent of Task 9 and cheap; may go first in the lane.
11. **`doctor` CLI.** Status of Core, Stores, containers and tailnet; rollback (checkout previous commit and restore the copied databases); restore a backup. It must run with Core down, so it uses no Core code beyond the config reader. Rollback reuses `deploy/rollback.sh`. Needs Task 8 for restore.
12. **Deploy timer with test gate.** A systemd timer on rob-mini deploys a new `main` commit only if the commit's CI status is green; it replaces the restart-Note path for Core changes, keeping the pre-flight against a database copy and the rollback. Failed deploys are a Monitoring measure. It sits last because it removes the owner's manual restart, so recovery (Tasks 8, 11) and notice (Tasks 3, 10) must exist first.

## Done when

- A stopped log subscriber produces a Monitoring Note with the skip option, and the red banner is no longer in the client.
- The owner can see spend by app, task type and model, and a test overspend raises a Note.
- The liveness Note arrives daily; stopping Core makes the dead-man's switch email the owner within the configured period; wedging a subscriber does the same.
- A backup exists off-site, encrypted, and a restore onto a clean directory has been done and recorded.
- A green commit on `main` deploys without the owner; a red one does not; a deliberately broken Core rolls back and is reported.
- `doctor status` reports correctly with Core stopped, and `doctor` can roll back and restore.
- The §24 items on the banner, deploy, backups and the "not yet built" list for Monitoring, the Ledger, liveness, dead-man's switch and `doctor` can be deleted.

## Risks and open questions

- **The platform Manager role is shared.** The platform app and front door project owns the agent Manager; this brief builds the fixed-code part. The fixed code must stay independent of any agent, so the liveness Note holds (Invariant 6). Make the split explicit in Task 2. [Platform app and front door](platform-app-and-front-door.md) states the same split from its side and owns the agent part.
- **Platform changes never ratchet.** Monitoring, the Ledger and deploy are governing or platform parts (Invariant 2), so each PR is an always-ask merge. That is correct but means this project is owner-review bound.
- **Measures depend on Core's data.** Some health measures (Tools usable, containers) have nothing to read until Core completion and Session isolation land. Mitigation: ship the framework with the measures that exist and add the rest as Core lands, each a small PR.
- **Alert noise.** Too many Notes break Principle 4. Mitigation: deduplicate while open, and fix thresholds conservatively; the Notes' ignored rate is itself a measure (arrives with Learnings).
- **Choice of external services.** The off-site store and the check-in service (healthchecks.io or similar) are left to planning (§21). The owner decides, bearing in mind cost, an encryption key held off the host, and an email address that reaches them. Open question.
- **Encryption key.** If the backup key lives only on rob-mini a total loss defeats the backup. Mitigation: the owner stores it elsewhere; Task 8's restore proof must start from the key alone.
- **Deploy gate source.** Reading CI status needs a GitHub credential and the CI host decision in the Standards brief. If CI is slow or down the deploy waits; that should itself be a measure. Alternative: the timer runs `platform/check` itself on rob-mini, which costs host time while Sessions run.
- **Deploy and running Sessions.** The existing restart waits for Sessions to finish; the timer must keep that rule so it does not kill a Step.
- **`doctor` and containers.** Its container status depends on how Session isolation isolates Sessions; that project adds the check.
- **Automated restore drills** are deferred (§20) and belong with Evals; Task 8 is a manual proof only.
