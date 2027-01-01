# Client

## Outcome

The owner uses robot from the desktop and an Android phone through one installed PWA over the tailnet. The target is [architecture: client](../architecture/client.md).

Today it is a web page on localhost with browser notifications. It renders Markdown, diagrams and screenshots, typed responses, a Session log and each app's Project and Task details.

## To build

**Transport and auth**
- Serve behind `tailscale serve`, reject requests without a tailnet identity, and adjust the origin and WebSocket host checks. It comes first: WebAuthn and push need HTTPS and a stable origin.
- WebSocket frames as Pydantic models with generated types, as REST has.
- Offline read-only Inbox from a service worker.
- WebAuthn: passkey registration and assertion checked in Core, and the Request refused without it.
- Web Push, with browser notifications as the fallback.

**Views**
- HTML mockups drawn in a sandboxed frame; today they show as code.
- The A2UI renderer and a first catalog (list, table, detail, status, diff, link to a Note or Session), with surfaces inside Notes.
- Named read queries in the manifest, checked against Policy so one cannot reach another app's State.
- Development's Project and Task details become Views.

**Sessions**
- A live console, then steering an Attended Session (what steering means mid-Step depends on pi's RPC mode), then Open Sessions ending in a capture.

**Desktop design**
- Bring the layout in line with the [prototype](../design/desktop-ui.html).

**Phone**
- Layouts usable one-handed at 360 px wide, checked with an Android device profile in the Playwright suite.
- Setup notes for installing from Chrome and running Tailscale as an always-on VPN.
- A checklist on a real device: push with the tailnet off, action buttons, fingerprint, and an OAuth consent returning to Core.
- A recorded decision on a native shell, judged against criteria set first: missed notifications, no inline reply, no widgets, install friction.

## Open decisions

- How to recover a lost passkey without weakening the gate. Proposed: a second enrolled authenticator and an offline recovery code.

## Risks

- Passkeys bind to the origin, so the tailnet hostname must stay stable.
- A2UI is young: pin it and keep it behind the renderer and catalog.
- Push goes through the browser vendor: the payload is encrypted, its timing is not. Desktop notifications need the browser running, Firefox on desktop cannot install the PWA, and Android battery optimisation can delay them.
- Some OAuth providers refuse a redirect that is not public HTTPS or `localhost`.

## Done when

- The PWA installs from the tailnet address on desktop and phone, and a request from outside the tailnet is refused.
- A grant of access cannot be answered without a WebAuthn assertion.
- With the tailnet down a Note's notification still appears; a quick response answers it once connected.
- A protocol model changed without regenerating types fails the check.
- Development's details are Views, and another app's View needs no client code.
- The owner watches and steers a Session and ends an Open Session with a capture.
- The real-device checklist has been run once, and the native-shell decision is recorded.
