# Seeing what's happening

## Outcome

The owner sees in the client what robot is doing: every active Task across Projects and the stage it is at, each running Session and what it is doing, and what passed between the Manager, its Sessions and the owner. The screens are in the [UI design](../design/seeing-whats-happening.html), and what the client shows is in [architecture: client](../architecture/client.md#work-in-progress).

## Scope

**In:**
- **Stage strip.** Each Task on the Tasks, Task and Project pages shows its stages and their states. The stages are the ones its task type declares for a Note's header.
- **Now page.** Running and queued Sessions with their Project, Task and Step, what waits on the owner, and the active Tasks grouped by Project in rank order. The Inbox stays the landing page.
- **Session page.** One Session's log, following it while it runs, read only. Now and the Task page show each running Session's last tool call.
- **Timeline.** Step inputs and results, gate answers, flags and pull request items in time order on the Task page, and the Project's own Steps on the Project page.
- **Core reads** for the above: each Task's stages and states, what each running Session belongs to, and its last tool call. No new store, Fact or Session behaviour.

**Out:** (with the project that owns each item)
- Steering, Attended Sessions, streamed session frames and A2UI Views: [Client UI: PWA, A2UI Views and Linux desktop](client-ui-pwa-views-linux.md).
- Task dependencies and the graph on the Project page: [Development: Task graph and plan check](development-task-graph.md).
- Messages, the one outcome shape and the outcome log: [Session outcome](session-outcome-and-messages.md). The timeline shows messages once Sessions report them.
- The cost of a running Session, which Core records only when it ends.
- The structure of Notes, and a feedback capture: not yet in any brief.

## Depends on

- Nothing in the roadmap. Until [Session outcome](session-outcome-and-messages.md) lands, the timeline is built from Step inputs and results, Requests and Facts, which the Task and Project reads already hold.

## Can run in parallel with

- Every project. It changes Core's client reads and `platform/ui/`, and shares the Project page with [Task graph](development-task-graph.md) and the Task and Project pages with the [PWA](client-ui-pwa-views-linux.md)'s Views.

## Done when

- With Sessions running on two Projects, Now lists both with their Project, Task, Step and latest tool call, and lists the queued Steps.
- A Task held at a gate shows the stage as waiting on the owner, and links to the Note.
- An open Session page shows new log lines within 5 seconds, with no reload.
- A Task that had feedback or a failed check shows, in order, what was sent back and what the next Session answered.

## Risks and open questions

- **Rework.** The PWA replaces the Task and Project panels with Views. Keep the strip and the timeline as separate components fed by Core reads.
- **Following a log.** A Fact or a health change is what makes the client refetch ([Notifier](../../platform/core/notifier/hub.py)), and a Session's tool calls are mostly neither. Fetching again every few seconds while a Session runs is enough until the PWA's streamed frames. Each fetch reads the whole `events.jsonl`, so measure it on a long Session.
- **Project stages.** A task type declares its stages, but a Project has only `project_steps`, which includes `manage`. Decide what the Project strip shows; the design shows design, plan and review.
- **Last tool call.** It may say little about what a Session is doing. A status line the Session reports would say more and changes every prompt.
