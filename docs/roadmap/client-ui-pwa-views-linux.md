# Client UI: PWA, A2UI Views and Linux desktop

## Outcome

The owner uses robot from the Linux desktop through one installed PWA, reached over the tailnet, as architecture §13 describes. The Inbox, the Session console and app Views are served by Core behind `tailscale serve`. Authorise Notes need a fingerprint or PIN (WebAuthn). A Note arrives as a Web Push notification even when the tailnet is down, and the last Inbox can be read offline. Note bodies render markdown, diagrams, images, sandboxed HTML mockups and A2UI surfaces. Apps show their state as A2UI Views drawn from their read queries, so a View is data that an agent can author and a reviewer can diff. The owner can watch and steer an Attended Session and start an Open Session from the client. The UI is checked by end-to-end tests that record screenshots and traces, so a UI change shows its behaviour before and after.

## Scope

**In** (platform architecture §12, §13, §20, §24; specification Sessions; implementation-decisions §4, §5):
- **Shell and transport.**
  - Serve the PWA from Core behind `tailscale serve`; trust the caller's tailnet identity and drop the localhost-only assumption.
  - Install from Chrome or Edge on desktop.
  - Pydantic models are the single source for the typed protocol. The TypeScript types are already generated from Core's OpenAPI (`gen-api --check`); extend that to the WebSocket Facts and Attended Session frames, so a mismatch fails the build.
  - On reconnect, re-fetch; while offline, show the last Inbox read-only (service-worker cache).
- **Auth.** WebAuthn user presence on answers to Authorise Notes: passkey registration, assertion checked in Core, and the answer's Request refused without it.
- **Web Push Notifier.** Core's Notifier sends Web Push with the Note's kind and summary, end-to-end encrypted. Quick responses (approve, decline, choose) are action buttons. Free text opens the app. Today the Notifier drives browser notifications only.
- **Rich Note bodies.** Markdown with diagrams and images, typed response controls, and HTML mockups in a sandboxed frame.
- **A2UI Views.**
  - The official React renderer inside the PWA.
  - The platform catalog's first components.
  - App read queries: named queries in the manifest, served by Core from the Stores, with their access checked.
  - A2UI surfaces inside Notes.
  - Snapshot tests.
  - Replace the per-Project and per-Task detail panels with Views (§24 "A localhost client").
- **Session console, Attended and Open Sessions.**
  - A live view of a running Session's log.
  - The owner watches and steers an Attended Session.
  - The owner starts an Open Session and ends it by capturing its outcome into one of the four destinations (specification Open Sessions).
- **Desktop-ui alignment.**
  - Bring the UI in line with `design/desktop-ui.html`.
  - The design notes live in `design/desktop-ui.md`, and §13 links to it.
- **Visual and end-to-end testing** (implementation-decisions §4): a Playwright suite with recorded steps and traces, whose screenshots feed pull-request before-and-after images.

**Out** (with the project that owns each item):
- Android install and its checks, and the Android-specific notification and layout behaviour: Client UI: Android. The PWA built here must work there unchanged; that project verifies it.
- Offline answering with queued responses, a native Android shell, and MCP Apps for Views the catalog cannot express (§20 deferred).
- The content of Views for particular apps: Development app (its Project, Task and Step Views), Operations (Monitoring and Ledger Views), Knowledge, Evals, Ratchet and Learnings (Knowledge pages, proposals), Platform app and front door (platform-app Views). This brief delivers the catalog, the renderer and the query mechanism they use.
- The capability broker behind Sessions, and the Attended Session's server side beyond streaming and steering: Core completion. Isolated Sessions: [Session isolation](session-isolation.md).
- The agent that authors Views, and the platform app's front-door behaviour: Platform app and front door.
- Firefox on desktop (cannot install the PWA, §23).

## Depends on

- **Standards and Skills foundation**: its CI Task 3, which runs the UI tests, and its Task 12, the minimal Playwright harness and visual-record convention that Task 1 here extends.
- **Core completion**, for some Tasks only:
  - Attended and Open Session support in the runner and broker, for the Session console Tasks;
  - Tasks without Projects, which the redesigned lists should show.
- Nothing else. The shell, transport and auth Tasks need no new Core concept.

## Can run in parallel with

- **Two lanes inside this project.** Lane A (shell, transport and auth) and Lane B (A2UI Views) touch different parts: Lane A the server's serving, auth and Notifier; Lane B the catalog, the renderer and read queries. Lane B starts as soon as the test harness (Task 1) exists and can render in today's localhost client. Lane C (Sessions) needs Lane A's protocol work and Core completion.
- **Development app, Operations, Knowledge and others** from the start. They define View content in whatever the client renders today and move to A2UI after Task 8.
- **Client UI: Android** can begin once Lane A's Tasks 2 to 4 land, because it verifies the same PWA over the tailnet.

## Proposed Tasks

Each one pull request.

**Foundations**

1. **UI test harness.** Extends the minimal Playwright harness from [Standards and Skills](standards-and-skills-foundation.md) Task 12 (same config and storage convention; it does not start a second one). Confirm with the owner that `platform/ui` is its home, and decide whether `publish.sh`, which prints URLs only for a github.com remote, needs other remotes. A Playwright suite that drives the built UI against a Core with fixture apps, recording steps and traces, with screenshot capture for pull requests, wired into `platform/check`. First because every later UI Task is reviewed through it.

**Lane A: shell, transport and auth**

2. **Serve over `tailscale serve`.** Core listens behind it, reads the caller's tailnet identity and rejects requests without it; the origin and WebSocket host checks follow; the install and `deploy/` change to publish it. First of the lane because WebAuthn and Web Push require HTTPS and a stable origin.
3. **Typed protocol.** WebSocket Fact and session-stream frames are Pydantic models, with TypeScript types generated and checked in the build, as REST is today. Reconnect re-fetches state. Precedes Lane C and the offline Inbox.
4. **Offline read-only Inbox.** A service worker caches the shell and the last Inbox read; the UI shows an offline state and disables responses. Depends on Task 3.
5. **WebAuthn for Authorise Notes.** Passkey registration, assertion verification and enforcement in Core, with a fallback for recovery (see risks). Depends on Task 2.
6. **Web Push Notifier.** Subscription storage, end-to-end encrypted sends carrying kind and summary, action buttons for quick responses, and a service-worker click handler. Depends on Task 2. Browser notifications remain as the fallback.

**Lane B: A2UI Views**

7. **Rich Note bodies.** Markdown with diagrams and images, typed response controls, and mockups in a sandboxed frame. It stands alone and gives the Development app's review Notes immediate value.
8. **A2UI renderer and platform catalog.** The official React renderer, the first catalog components (list, table, detail, status, diff, link to a Note or Session) and snapshot tests. Includes the A2UI surface inside a Note.
9. **App read queries.** A manifest declares named read queries. Core serves each from the app's Stores and checks them against Policy. A View binds to a query. Depends on Task 8 for the binding and on the manifest schema.
10. **Views replace the Project and Task detail panels.** Development's Project and Task details become A2UI Views over read queries, and the old panels go. This proves the pipeline end to end and lets other apps add Views without client code.

**Lane C: Sessions**

11. **Session console.** The live log of a running Session in the client, with the Step, its outcome and its cost. Depends on Task 3.
12. **Attended Sessions.** The owner watches and steers a running Session, with the steering recorded as Facts. Depends on Task 11 and Core completion.
13. **Open Sessions.** Start an exploratory Session from the client, and end it by capturing its outcome (Project, Knowledge, Policy or discard). Depends on Task 12.

**Finish**

14. **Desktop-ui alignment.** Layout, navigation and states are brought to `design/desktop-ui.html`, with screenshots from the harness, and gaps against the prototype are recorded. Last, so it applies to the finished pieces.

## Done when

- On the Linux desktop the owner installs the PWA from Chrome or Edge at the tailnet HTTPS address, and a request from outside the tailnet is refused.
- An Authorise Note cannot be answered without a WebAuthn assertion; a direct API call without one is refused.
- With the tailnet disconnected, a Note's notification still appears with its kind and summary. Reconnecting restores answering, and the last Inbox is readable offline but not answerable.
- A change to a Pydantic protocol model without regenerating the TypeScript types fails `platform/check`.
- A Note shows markdown, a diagram, an image, a sandboxed mockup and an A2UI surface.
- Development's Project and Task details are A2UI Views over manifest read queries, with snapshot tests, and another app's View needs no client code.
- The owner starts an Open Session, ends it with a captured outcome, and watches and steers an Attended Session, from the client.
- The Playwright suite runs in `platform/check`; its traces and screenshots show each flow, and a UI pull request carries before and after images.
- The client matches the reviewed `design/desktop-ui.html`, and `design/desktop-ui.md` is kept in step with it.

## Risks and open questions

- **WebAuthn over `tailscale serve`.** Passkeys bind to the origin, so the tailnet hostname must stay stable. A lost device or authenticator needs a recovery route that does not weaken the gate. The owner decides it.
- **Web Push libraries and delivery.** Push goes through the browser vendor's service, which is outside the tailnet; the payload is encrypted but its timing is not. Desktop notifications need the browser running in the background (§23). Library choice is left to planning (§21).
- **A2UI is young.** It has just reached 1.0 (§23). Keep it behind the renderer and the catalog, and pin its version. If the renderer lags, Tasks 8 to 10 slip but Lane A is unaffected.
- **Catalog size.** Each new component is a platform change that ratchets under the pinned `platform/` merge (§23). Start with the few components Development needs, and let other briefs request more.
- **Read-query access.** A read query is served without a Request, so it must be checked against the app's Policy and cannot reach another app's State. Define this in Task 9 and tell the owner if it needs a specification change.
- **Steering an Attended Session.** What steering means mid-Step (an inserted message, a pause, a stop) depends on pi's RPC mode. Decide it in Task 12 with Core completion, so it holds across Session isolation's boundary.
- **Screenshot stability.** Pull-request screenshots must not flake: fixed fixtures, a pinned browser and a fixed clock.
- **Prototype versus implementation.** `desktop-ui.html` uses fake data and may need updating; whichever the owner prefers is the reference when they differ.
