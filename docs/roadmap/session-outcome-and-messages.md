# Session outcome: deliverable, messages and questions

## Outcome

Every Session, in every app, reports one outcome of the same shape. What a Step produced is its **deliverable**, what it wants anyone to know is a list of **messages**, and what it needs answered is a list of **questions**. Core checks a deliverable only where a gate or a state change reads it. A new kind of Step adds a deliverable kind when Core must act on a new result, and otherwise needs no new outcome type.

Messages are free text. They are read from History, by Task and Project, so a Step sees what earlier Steps said, the merge Note shows what is open on its Task, and the owner can follow what Sessions and the Manager said to each other.

```mermaid
flowchart LR
  S["Session"] -->|"outcome"| C["Core"]
  C -->|"deliverable: checked by kind"| G{{"gate"}}
  C -->|"questions: block, raise a Note"| N["Note"]
  C -->|"messages: recorded in History"| H[("History")]
  H -->|"open messages of the Task and Project"| X["next Step's context"]
  H -->|"open messages of the Task"| N
  H -->|"feed"| O["Owner"]
```

The outcome:

```
status:       done | needs_input | failed
summary:      text for the owner
deliverable:  { kind, ...fields Core checks for that kind }
messages:     [ { id, text, re? } ]
questions:    [ { id, text } ]
error:        text, required when failed
```

`re` names an earlier message or question that this one follows up, so a reply, a correction or a closing remark points at what it answers. Core assigns ids, and nothing else in a message is structured.

## Scope

**In:**
- **One outcome envelope in Core.** `status`, `summary`, `deliverable`, `messages`, `questions` and `error`, for every app's Sessions. An app declares its deliverable kinds and what Core checks for each.
- **Deliverable kinds for Development.** A pull request (with the answers to the findings it was given), a verdict with its findings and the full check, a spike's answer with its evidence, a document, a Project plan change, and none. Validate's findings are its deliverable.
- **Messages replace flags.** A flag, a "No plan change" note, a review's pitfalls and a Step's remark are all messages. What routes a message to the owner, a Task or a Project is the Manager's judgement of its text.
- **Questions.** A `needs_input` outcome carries one or more questions, each answered by id. A question blocks and raises a Note. A message never blocks.
- **Open and closed, by reading History.** A message is open until a later Fact closes it: an owner's answer or dismissal, a Task created from it, or a later message whose `re` names it. No separate store.
- **Messages in context.** A Step's context holds the open messages of its Task and Project. The merge Note lists the open messages of its Task beside the approve action.
- **An outcome log across robot.** The outcome of every Step is queryable by session, project, task, step type and step id.

**Out:** (with the project that owns each item)
- Live views of Sessions, of messages between them and of each Task's current Step: [Client UI: PWA, A2UI Views and Linux desktop](client-ui-pwa-views-linux.md) holds one Session's log only, so these views are not yet in any brief. They read the outcome log.
- The structure of Notes, threading and deduplicating them: not yet in any brief.
- Policy for any gate and the Ratchet's use of outcomes: [Knowledge, Evals, Ratchet and Learnings](knowledge-evals-ratchet-learnings.md).
- Cost, which the Ledger records ([Operations](operations.md)). The outcome log holds what Sessions reported and is a different record.

## Depends on

- Nothing in the roadmap. It changes `platform/core/work/sessions/` and every Step Skill's outcome contract, so every pull request is always-ask (Invariant 2) and counts as a heavy use of Core in the [lanes](README.md#parallel-lanes).
- [Development: Task graph and plan check](development-task-graph.md) changes what a plan Step reports and how Notes name Tasks. Doing this project first gives them the new outcome to build on.

## Can run in parallel with

- Projects that leave `platform/core/work/` alone: Operations, Knowledge, Session isolation's spike.

## Done when

- Execute, Validate, a spike, a document Step and a plan Step each report through the one envelope, and Core rejects a malformed verdict or a pass over a failing check.
- A Step that has a remark and no flag-shaped finding reports it as a message, and the owner sees it without a separate Note type.
- A message raised by an execute Step about its own pull request appears in that pull request's merge Note.
- A later Step's context holds a message an earlier Step of its Task left, and not one the owner has closed.
- A `needs_input` outcome with two questions raises a Note that answers both, and the rerun holds both answers.
- The outcome of any Step can be read back by its session, project, task, step type or step id.
- Eval cases cover Validate's verdict deliverable (a pass over a failing check is rejected) and a message reaching the merge Note, so those gates can ratchet.

## Risks and open questions

- **Routing by reading text.** Without a kind, an urgency or an addressee, whether a message reaches the right reader depends on the Manager's judgement and the scope of the Task and Project. A lost message is found only by reading the feed. Mitigation: eval cases for the Manager's routing, and the merge Note's list of open messages on its Task.
- **An unbounded feed.** A Step's context grows with every open message, and nothing filters noise. Decide whether a limit is needed after measuring real Projects.
- **A breaking change to the outcome contract.** It touches the outcome models, the Step Skills, the Manager's routing, the Note raisers and the eval cases. Mitigation: the envelope can land first with Development's outcomes unchanged, then move one Step kind at a time.
- **Closing by reading.** A fold over History is rebuilt on each read. If it is slow, a projection is a cache and not a second source.
- **The name.** "Messages" is broad on purpose and collides with no term in the [specification](../specification.md), but a Message between Sessions is a record and not a channel: nothing is delivered, and Sessions still never talk to each other directly.
