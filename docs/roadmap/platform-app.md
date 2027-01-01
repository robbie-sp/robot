# Platform app and front door

## Outcome

Anything the owner raises that is not addressed to an app is understood: answered, sent to the app that should act, or split into Tasks, with a Note saying which. Items no app claims are triaged. The target is the platform Manager in [principals and the Manager role](../architecture/route.md#principals-and-the-manager-role).

Today the [noticeboard app](../../apps/noticeboard/README.md) forwards every such Note to one app.

## To build

1. `apps/platform/`, taking over the noticeboard's forwarding unchanged. Operations builds on it, so it is first.
2. A named read query listing each app's subject, task types and domain requests, derived from manifests: the only routing table.
3. A front-door task type and Skill that may read that list, publish domain requests and create Tasks, and raise nothing.
4. An agent Manager that starts a Session for each owner Note, with the fixed forwarder as the fallback until eval cases from real Notes pass and after it if the Session fails.
5. Notes for Monitoring breaches and Learnings findings, as fixed code, with one Note while open.
6. A test that the liveness and Monitoring Notes arrive with the agent Manager disabled or failing.
7. Triage of unclaimed items: a Session with the item's trust level and read Tools only, ending in ignore, an Info Note or a proposal.
8. Arbitration between apps, and Views of the owner's open Tasks and of what was routed where.

Keep the fixed-code and agent parts of the Manager as separate declarations, so a change to the agent cannot affect liveness.

## Open decisions

- Whether work spanning apps reaches the owner as one Note or several. Decide from use across at least two apps; each part raising its own is the default.
- How long the agent runs before the fallback stops being the default. Proposed: two weeks.

## Done when

- An owner Note gets a reply or a Note saying where it went, and the receiving app has the Task or request.
- An ambiguous Note asks the owner, and the answer reaches the next Session.
- With the agent stopped, owner Notes still arrive and so do liveness and Monitoring Notes.
- An unclaimed item has a recorded outcome, and an Unknown one can cause no action.
- `apps/noticeboard/` is gone.
