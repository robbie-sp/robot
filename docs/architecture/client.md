# Client

## Notes

Each Note stands alone: a one-off, answered or cleared on its own, carrying the context it needs. Related Notes are not threaded together; once the system has taken on a Note the owner raised, what follows arrives as new Notes. A Note's body is markdown, with diagrams and images rendered, plus its typed accepted responses. A Note that needs richer content carries an A2UI surface. A Note offering a design for review shows its HTML mockups in a sandboxed frame.

## Views

Views are **A2UI 1.0** documents, rendered by the official React renderer against a platform catalog of components. A View's data comes from the app's named read queries, so a View is data, not code: it can be authored by an agent, reviewed as a diff and snapshot-tested. Adding a component to the catalog is a platform change.

## Work in progress

The owner can see what is running without waiting for a Note. A **Now** page lists running and queued Sessions, what waits on the owner and the active Tasks by Project. Each Task shows the stage it is at. A Session page follows one Session's log. A Task and a Project each show a timeline of what passed between the Manager, its Sessions and the owner.

## One web app

The Inbox, the Session console and app Views are one TypeScript PWA served by Core and installed from the browser on each device (Chrome or Edge on desktop; Chrome on Android, which installs it as a home-screen app). It updates whenever Core deploys. Any browser on the tailnet works as a fallback.

HTTPS carries commands, each becoming a Request, and reads served directly from the Stores; one WebSocket carries relevant Facts and Attended Session streams. Pydantic models in Core are the single source of truth: TypeScript types are generated from them, and a mismatch fails the build. On reconnect the client re-fetches; offline, it shows its last Inbox read-only.

## Auth

Core listens only behind `tailscale serve`, which provides HTTPS and the caller's tailnet identity; only the owner's devices are on the tailnet, and nothing is exposed to the internet. Granting access (a channel's or Tool's authorisation) additionally requires WebAuthn user presence, a fingerprint or device PIN. OAuth consent is carried by a Note, with the redirect returning to Core over the tailnet.

## Notifications

The Notifier sends Web Push with the Note's kind and summary in an end-to-end-encrypted payload, so the notification shows even if the tailnet is not connected; answering needs it. Quick responses are action buttons on the notification; free-text responses open the app.

## Desktop design

[`desktop-ui.html`](../design/desktop-ui.html) is a clickable prototype of the desktop UI with fake data, and the reference for how it looks. Screen details are not refined. [`seeing-whats-happening.html`](../design/seeing-whats-happening.html) does the same for the [work in progress](#work-in-progress) screens.

- **Mail-client layout:** rail, list, detail, in every section. A triage board was too cramped for answering, and tabs over a pinned inbox too busy.
- **Warm and soft style:** cream background, DM Sans, coloured kind pills, pill buttons, pane corners of about 8–10px, no coloured stripe down the cards. Terracotta accent; Blocked and Always ask use their own red.
- **No dashboard home screen:** it would ask the owner to go and look ([Principle 4](../specification.md#principles)).
