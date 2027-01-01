# Session isolation

## Outcome

Gates bind agents, not only the Manager: each Session is isolated as [architecture: Sessions](../architecture/work-sessions.md#sessions) says, its shell holds no credential, and model calls go through the gateway.

Today pi runs on the host as the owner, in a git worktree per Task. The [capability broker](../../platform/core/broker/) is off by default, is not the only way out, and pi has no bridge that offers its Tools as tools.

## To build

1. **Spike:** pi in RPC mode inside rootless Podman and inside bubblewrap, and with only its tools sandboxed; and how model calls authenticate.
2. **Model gateway**, holding the model credential and recording each call's model, tokens and cost.
3. **Isolated Sessions** behind a per-task-type setting, with the workspace, the Session's Skills and in-scope Knowledge mounted and network only to the broker and gateway.
4. **Cut over:** pushing and opening pull requests become broker Tools, Development switches, and the host path goes.
5. **Fetch when needed:** broker read Tools, such as a Project's Tasks, so a Step's context carries only what it cannot fetch. Items read this way count towards the Session's trust level, which Step inputs do not today.

## Until it lands

- An operation that changes the world goes through a broker Tool.
- A Session reaches platform resources only through the broker or its workspace.
- Model usage is recorded at one seam, whose source can change.

A dependency that cannot follow these is listed here, as it adds work to the cut-over. The trust level measured meanwhile covers only what passes through the broker.

## Open decisions

- The isolation mechanism, from the spike. Podman is untried on rob-mini.
- The model credential: an API key, or a long-lived subscription token the gateway swaps in. A gateway that refreshes pi's own login is rejected, as it would reproduce pi's OAuth handling.

## Done when

- A Development Step runs isolated, reaching only its workspace, the broker and the gateway, and cannot change the world except through a staged Deliverable.
- Its shell and environment hold no model, git or GitHub credential.
- Every model call is recorded with model, tokens and cost.
