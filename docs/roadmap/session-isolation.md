# Session isolation: containers and model gateway

## Outcome

Gates bind agents, not only the Manager. Each agent Session is isolated with only its workspace, its Skills and in-scope Knowledge, and its network reaches only the broker and the model gateway, plus what its task type adds (§10). The agent's shell holds no credentials. Model calls go through the gateway, which holds the model credential and records each call's model, tokens and cost against the Session.

This closes the §24 shortcut "Sessions on the host" and the gateway item of [platform architecture](../../context/platform-architecture.md). It is last in the roadmap: until it lands, Sessions run on the host and the owner accepts that an agent's shell is not confined.

## Scope

**In:**
- How Sessions are isolated, decided by a spike: a rootless Podman container or a bubblewrap sandbox, with all of pi inside or only its tools.
- How model calls authenticate, and the model gateway if model calls cross the isolation boundary.
- Isolated Sessions behind a per-task-type setting, with the workspace, the Skills of the Session profile and the Knowledge scope mounted, and network only to the broker and gateway.
- The git and GitHub operations an execute Step needs, as broker Tools.
- The cut-over of Development's task types and removal of the host path.

**Out:** (with the project that owns each item)
- The capability broker and trust tracking: Core completion (its Tasks 2 and 3).
- The Session profile: Core completion (its Task 1).
- The Ledger and its cost-by-model view: Operations (its Task 4), which records from the Session runner's pi usage until the gateway lands.
- The Knowledge component that resolves a Session's scope: Knowledge, Evals, Ratchet and Learnings (its Task 10).
- Deferred items of §20: containers for Tool servers and code Tasks, egress proxy per task type, model tiers and cost ceilings, a second harness.

## Depends on

- **Core completion**, Tasks 1–3 (Session profile, broker, trust tracking): isolation mounts the profile and leaves the broker as the only route out.
- **Development app**: a real Development Project is the cut-over trial, and the execute and pull-request Skills change to use broker Tools.
- **Operations**, Task 12 (deploy gate) or a pre-flight test, before Tasks 3 and 4 change how every Step runs.

## Can run in parallel with

- The spike (Task 1) can run at any time; it changes nothing that runs.
- Everything else comes after the projects above.

## Proposed Tasks

1. **Isolation and credential spike.** Try pi in RPC mode inside rootless Podman and inside bubblewrap, and with only pi's tools sandboxed while pi stays outside. Try the model credentials: an Anthropic API key in Core's secrets, or a long-lived subscription token that the gateway swaps for a placeholder the Session holds. Record the decision, and propose any change it needs to §10 (an always-ask change).
2. **Model gateway.** A local service holds the model credential, and Sessions call it, not the provider. It records each call's model, tokens and cost against the Session, and the Ledger's source moves to it from the Session runner. Tiers and ceilings stay deferred. It is needed only if Task 1 keeps model calls crossing the boundary, and it precedes the network lock.
3. **Isolated Session.** Sessions run isolated as Task 1 decided, with network only to the broker and gateway. The runner drives pi over stdio across the boundary, and the broker's per-Session socket is mounted in. It sits behind a per-task-type setting, so the host path still works. `doctor` and Monitoring report the isolation's status.
4. **Cut over and remove the host path.** The git and GitHub operations an execute Step needs (push the branch, open or update the pull request) move behind broker Tools, so the agent shell holds no credentials. Development's task types switch to isolated Sessions. The host path and the "gates bind the Manager but not an agent's shell" caveat are removed. It is last because it changes how every Step runs and needs a real Development Project as the trial.

## Later work

- **Outcome:** a Step fetches what it needs when it needs it. A broker read Tool for a Project's Tasks (for example `read_tasks(project_id)`, giving id, position, state, title and description) replaces the Task descriptions that a Project plan Step's context carries today, so Step contexts hold only what a Step cannot fetch itself.
- **Depends on:** the broker turned on for Development Steps (the runner only sets `ROBOT_BROKER_SOCKET` today), and broker Tools exposed to pi as tools. Both fall within Tasks 3 and 4 above or the Core completion work.
- **Once it lands:** trim Step contexts to match, drop the descriptions from the Project plan Step's context, and update the context line in `context/development/architecture.md` (§ "A Session's context").
- **Out of scope:** choosing which other fields move to pull.

## Done when

- A Development Step runs isolated. Its shell can reach only the workspace, the broker and the gateway, and a test Session cannot change the world except through a staged Deliverable at its gate.
- The agent's shell and environment hold no model, git or GitHub credential.
- Each model call a Session makes is recorded with its model, tokens and cost, including calls pi did not make.
- The §24 "Sessions on the host" and gateway items can be deleted from platform architecture, and §10 describes what was built.

## Risks and open questions

- **Host dependencies pile up until this lands.** Every Skill or Step that uses a host credential (`gh`, `git push`), host caches or paths outside the workspace adds work to Task 4. Mitigation, held by every project before this one: an operation that changes the world goes through a broker Tool; a Session reaches platform resources only through the broker or its workspace; model usage is recorded through one seam whose source can change. A dependency that cannot follow these is listed here.
- **Measures taken before isolation are advisory.** Trust tracking sees only what passes through the broker, so the lowest trust level a Session read can be too high, and the reaction check and the Ratchet decide on it. The owner accepts this until Task 4.
- **The model credential.** The only credential on rob-mini is pi's subscription login, which pi refreshes and sends with its own OAuth headers. A gateway that refreshes that login itself would reproduce pi's OAuth handling, and is rejected. Options are an API key, or a long-lived subscription token swapped by the gateway. The owner decides in Task 1 ([Decision 13](README.md#decisions-for-the-owner)).
- **Podman is unproven on rob-mini.** Rootless networking, pi's RPC over stdio in a container, and image upkeep are untried. Mitigation: Task 1 is a spike and bubblewrap is the alternative; Task 3 sits behind a setting.
- **Execute needs git and GitHub inside the boundary.** Pushing and opening pull requests through broker Tools changes the Development app's Steps, and may make `execute` stage a pull request as a Deliverable (§9). Mitigation: Task 4 is a trial, and the host path remains until it passes.
