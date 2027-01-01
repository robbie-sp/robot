# Development: Task graph and plan check

## Outcome

A Project's Tasks form a dependency graph, not a line. The Manager judges which Tasks depend on which, independent Tasks run at the same time, and the owner sees the graph. After each Task merges, a light Project-level check asks whether anything unfinished should change because of it, and proposes the change through the existing Project plan gate.

A Task is named by its id and title wherever the owner reads it.

```mermaid
flowchart LR
  A["Task A"] --> C["Task C"]
  B["Task B"] --> C
  A -. "one unmerged dependency: stack" .-> D["Task D"]
  M(("merge")) --> P["Plan check"]
  P -->|"no change"| Q(("silent"))
  P -->|"plan change"| G{{"change_project_plan"}}
```

## Scope

**In:**
- **Dependencies between a Project's Tasks.** An edge says one Task must finish before another starts. It may be a code dependency or a logical one, such as a later Task that relies on a decision an earlier one makes. The Project plan Step proposes the edges and the Manager judges them. Core rejects a cycle.
- **Scheduling by the graph.** A Task is Ready when everything it depends on is done. Independent Tasks of one Project run together, within `max_sessions`. A Task with no unmerged dependencies starts before a Task that would stack. Today a Project runs one Task at a time, in position order ([`schedule.py`](../../apps/development/development/manager/schedule.py)).
- **Stacking follows the edges.** A Task with one unmerged dependency stacks on it; a Task with several waits for their merges. Today the stack is the previous Task in position ([stacking](../../apps/development/README.md)).
- **The plan check after a merge.** A Project plan Step, started by the merge, reads what the Task changed and learned, and answers "does any unfinished Task need to change, or is a new Task needed?". It is not a full replan. Its result is no change, which raises nothing, or a plan change that goes to the existing `change_project_plan` gate.
- **Task identity.** Notes, the plan rendering and the Skills refer to a Task by id and title, with a link. A Task's position in a Project is its order for display and stops being how anyone refers to it.
- **The graph in the client.** A Project page shows the Tasks and edges by state, with the current Step of each.

**Out:** (with the project that owns each item)
- Project priority and pausing: built ([Project rank](../../platform/core/work/sessions/priority.py)).
- Policy for any gate, including `change_project_plan`: other projects own Policy and the Ratchet ([Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md)). Every plan change asks first.
- The structure of Notes, and threading and deduplicating them, a flag's effect on a pull request's merge Note, and a feedback capture: not yet in any brief.
- Live views of Sessions and of messages between them: the Session console in [Client UI: PWA, A2UI Views and Linux desktop](client-ui-pwa-views-linux.md) holds one Session's log only.
- Projects for work not yet started. A brief stays here until the owner starts it as a Project.

## Depends on

- Nothing in the roadmap. It changes `platform/core/` (Task state, the plan change, the runner's one-Step-per-Project rule), so every pull request is always-ask (Invariant 2) and counts as a heavy use of Core in the [lanes](README.md#parallel-lanes).

## Can run in parallel with

- Projects that leave `platform/core/work/` alone: Operations, Knowledge, Session isolation's spike.

## Proposed Tasks

Each one pull request, in order.

1. **Dependency edges in Core.** A Task may depend on other Tasks of its Project. Core rejects a cycle and a dependency on a Task of another Project, and a plan change can create, change and remove edges. Nothing reads them yet.
2. **Plan rendering shows the graph.** The plan-change Note and the Project page draw the graph (Mermaid), with each Task named by id and title. The Project plan Skill proposes edges.
3. **Scheduling by the graph.** A Task is Ready when its dependencies are done, and independent Tasks of one Project run together. A Task with no unmerged dependencies takes priority over one that would stack. The per-Project busy rule (`project_busy`) becomes a per-Task one. Needs Task 1.
4. **Stacking by dependency.** A Task stacks on its only unmerged dependency. Abandoning a dependency goes to the Manager as abandoning a Task beneath does. Needs Task 3.
5. **Plan check after a merge.** A merge starts the Project plan Step in check mode. Its prompt and Skill change to say it is a check, not a replan, and an empty result raises no Note. Any Task it may edit is settled in the open questions below. Needs Task 2.
6. **Task identity.** Notes, Step contexts and Skills stop using positions. The Project page shows the id beside each title.
7. **Eval cases.** Cases for the plan check: a merge that changes a later Task's need, and one that does not. The check's gate is `change_project_plan`, which a case must cover before it can ratchet.

## Done when

- A Project with two independent Tasks runs both at once, and a third that depends on both starts only after both merge.
- A Task with one unmerged dependency stacks on it, and a Task with two waits.
- A Task whose merge changes what a later Task needs produces a plan change for that Task. A merge that changes nothing produces no Note.
- No Note or Skill names a Task by position.

## Risks and open questions

- **Which Tasks a plan change may edit.** It may edit only Ready Tasks today ([`plan_change.py`](../../platform/core/work/plan_change.py)). A Task waiting at its merge or blocked on the owner has a pull request or a question in flight, so editing its description does not change the work. Decide whether the check may edit those, and what happens to a stacked Task whose dependency is edited. The owner decides in Task 5.
- **Parallel Tasks multiply pull requests.** Owner review is the limit ([cross-cutting risks](README.md#cross-cutting-risks)), and two parallel Tasks can touch the same files. Mitigation: `max_sessions` bounds the parallelism, and the Manager keeps two Tasks that would collide apart by an edge.
- **Edges a Session cannot see.** A logical dependency is a judgement and can be wrong or missing. Mitigation: the owner sees the graph at the plan gate, and the plan check repairs it as work lands.
- **Cost of a check on every merge.** Mitigation: the check starts with what the merged Task changed and reads little more.
