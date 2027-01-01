# Roadmap

What the target ([specification](../specification.md), [architecture](../architecture/README.md), [Development](../../apps/development/specification.md)) has that the code does not. Nothing else records a gap. Each change keeps it current, in the same pull request:

- what it builds is deleted or shrunk here, and what the code cannot say goes in the README beside the code;
- what it finds out about work not yet built (a constraint, a decision, a new gap) goes into that entry.

## Areas

In order. Each page has the detail, the open decisions and what done means.

| # | Area | Gap | Needs |
|---|---|---|---|
| 1 | [Operations](operations.md) | No Monitoring, Ledger views, liveness, dead-man's switch, `doctor`, off-site backup or test-gated deploy | — |
| 2 | [Client](client.md) | A localhost web page, not a PWA over Tailscale; no push, WebAuthn, Views, Attended or Open Sessions, phone layout | — |
| 3 | [Learning](learning.md) | No eval runner, Ratchet, Knowledge or Learnings app | 1 for measures |
| 4 | [Platform app and front door](platform-app.md) | Owner Notes are forwarded by fixed code, not understood | 1, 3 |
| 5 | [Migration](migration.md) | Scheduler, kid-admin and fitness are not apps | 1–4 in part |
| 6 | [Session isolation](session-isolation.md) | Sessions run on the host, so gates do not bind an agent's shell | last |

Isolation is last: until it lands the owner accepts that an agent's shell is not confined, and every earlier area keeps [these rules](session-isolation.md#until-it-lands).

## Core

Gaps that belong to no area above. Build each when an area first needs it.

| Gap | Today |
|---|---|
| [Domain requests](../architecture/route.md#domain-requests-across-apps) create child Tasks in every app that handles them | One is recorded and nothing acts on it |
| Every Policy decision is a Fact | A denial raises without one, except for a broker Tool call |
| A [staged Deliverable](../architecture/work-sessions.md#gates) is applied when it passes its gate | It is written to a file and never applied |
| Autonomy and capability scope change by Request, and scope follows manifests | Scope is a fixed table in [`scope.py`](../../platform/core/policy/scope.py); only trusting an originator changes Policy |
| Failure rules: Ready, Abandoned or Blocked | Only `retry_once_then_block` |
| Tasks have a performer and a date | Neither; no Tasks for the owner |
| Apps can be Paused and Retired | Nothing sets an app's lifecycle |
| Skills shared across apps | No platform tier |
| Managers are started by their app's Triggers | No app declares a Trigger; Development's code starts its own Steps |
| Sources for mail, calendars, accounts and the web, and sweeps on a hook | GitHub only |

## Development Skills

Gaps against superpowers' Skills, kept as candidates. Test each change as [`skill-writing`](../../apps/development/skills/skill-writing/SKILL.md) says.

| Skill | Missing |
|---|---|
| `giving-review` | For behaviour the plan is silent on, judge by what a reasonable user expects, graded by effect |
| `giving-review` | List each behaviour set aside as outside the plan, with a reason |
| `giving-review` | A lens subagent does not spawn subagents |
| `receiving-review` | For an external reviewer's claim, also check it breaks no existing behaviour, and why the code is as it is (log, blame) |
| `receiving-review` | Answer "do it properly" on code nothing calls by proposing removal |

A second-model external reviewer is optional.

## Deferred

Not planned. Each can be added without reshaping the architecture.

| Deferred | Seam |
|---|---|
| One lead app per item when several react to it | Claims declared with the new-item filters; Monitoring counts multi-app reactions |
| Content forwarded by a Trusted person treated as Unknown | Sources' trust assignment |
| Linking related Notes, or richer context in a Note | Note bodies |
| Trust thresholds per gate (never send mail in response to an Unknown sender) | Policy's decision already receives the gate and the source trust |
| Containers for Tool servers and code Tasks | The Session runner's container support |
| Model tiers per task type and per-Session cost ceilings | Model gateway |
| A second harness | A sibling of the pi module |
| Network allowlists per task type | Container network profiles |
| MCP Apps for Views the catalog cannot express | The catalog and a sandboxed frame |
| Search, describe and call bridge for large Tool catalogs | Broker |
| Automated restore drills | A platform Trigger and a Monitoring measure |
| Offline answering with queued responses | Client protocol |
