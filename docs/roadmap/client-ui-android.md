# Client UI: Android

## Outcome

The owner uses robot from an Android phone as a home-screen app, installed from Chrome and reached over the tailnet, as architecture §13 describes. The Inbox, Notes and app Views are laid out for a small touch screen. A Note arrives as a Web Push notification whose action buttons answer quick responses, even when the tailnet is not connected. Answering an Authorise Note asks for the fingerprint (WebAuthn). OAuth consent carried by an Authorise Note completes on the phone, with the redirect returning to Core over the tailnet. The owner has a recorded decision on whether the PWA's limits justify a native shell (§20); if they do not, none is built.

This project builds little new. The PWA project builds the shell, push, WebAuthn and Views; this one proves them on Android, fixes what is Android-only, and adds phone layouts.

## Scope

**In** (platform architecture §13, §20, §23, §24; specification Notes and the Authorise gate):
- **Phone design.** Phone layouts and touch patterns for the Inbox, Notes, Views and the Session console, as a design note beside `design/desktop-ui.md` and, if the owner wants a prototype, a phone variant of `design/desktop-ui.html`.
- **Install and tailnet connectivity.** Install from Chrome as a home-screen app over the tailnet HTTPS address. Document the Tailscale app setup, including always-on VPN, and what the client shows when the tailnet is down.
- **Phone test harness.** Playwright runs against Chrome's Android device emulation (viewport, touch, installability), reusing the PWA project's harness. The checks that need a real device are a written owner checklist.
- **Responsive layouts and touch.** Inbox, Notes, Views and the Session console usable one-handed: navigation, tap targets, typed response controls, sandboxed mockups and A2UI surfaces on a narrow screen.
- **Web Push on Android.** Verify the PWA's push: delivery with the tailnet off, action buttons for quick responses, free text opening the app, and behaviour under battery optimisation and a dismissed notification. Fix what is Android-only.
- **WebAuthn with fingerprint.** Verify passkey registration and assertion on the phone, with the answer's Request refused without it.
- **OAuth consent redirect.** Verify an Authorise Note's consent flow on the phone with the redirect back to Core over the tailnet, and record which providers accept it.
- **Native shell evaluation.** Decide whether a native Android shell (inline text replies, widgets; §20) is needed, from the evidence above and a period of use. The output is a decision record.

**Out** (with the project that owns each item):
- Building the PWA shell, the `tailscale serve` transport, WebAuthn enforcement in Core, the Web Push Notifier, the offline read-only Inbox, rich Note bodies and the A2UI renderer: Client UI: PWA, A2UI Views and Linux desktop. This brief verifies them on Android and does not duplicate the server side.
- The content of particular apps' Views: the owning app's project.
- The consent flow's server side (Authorise Note, token storage, channel and Tool connection): Core completion. This brief verifies the redirect on the phone.
- Offline answering with queued responses, MCP Apps for Views the catalog cannot express (§20 deferred).
- A native shell build: a new project, only if the decision record says so.
- iOS, and Firefox or other Android browsers as install targets. Any browser on the tailnet remains a fallback (§13).

## Depends on

- **Client UI: PWA, A2UI Views and Linux desktop**, for the checks. Its Task 2 (serve over `tailscale serve`) gives the HTTPS origin Android needs to install the PWA, and Tasks 5 (WebAuthn) and 6 (Web Push) are what Tasks 6 and 7 here verify. Task 4 (offline Inbox) feeds Task 5 below. The layouts need its renderer and Views (Tasks 7, 8 and 10), and the console layout needs Task 11.
- **Core completion**, for the OAuth check only: the consent flow carried by an Authorise Note.
- **Standards and Skills foundation**, only for its CI Task, which runs the phone harness in `platform/check`.

## Can run in parallel with

- **Design first.** Task 1 and the native-shell criteria in Task 9 are documents. They can start now, before the PWA lands, so layout work is not blocked on it.
- **Task 2 onward** can start once the PWA's Task 2 lands. The harness (Task 3) can run against today's localhost client with the viewport set to a phone.
- **The PWA project's lanes.** Layout Tasks 4 and 5 follow its Lane B and can be reviewed as they land. Tasks 6 and 7 wait for its Tasks 5 and 6.
- **Development app, Operations, Knowledge and others.** No conflict. Their Views reach the phone through the same renderer, and the layout Tasks here set how they look.

## Proposed Tasks

Each one pull request, in order.

1. **Phone design.** A design note, and a prototype variant if wanted, for phone navigation, the Inbox, Note reading and answering, Views and the Session console, with touch targets and what the client shows offline or off the tailnet. First, because it needs no code and the layout Tasks follow it.
2. **Install and tailnet setup.** A document on installing the PWA from Chrome and setting up Tailscale on the phone (always-on VPN, the hostname), plus any manifest changes the install needs (icons, `display`, theme colour). After the PWA's Task 2, as installing needs HTTPS and a stable origin.
3. **Phone test harness.** Playwright projects for an Android device profile reusing the PWA harness, with installability checks and screenshots at phone size, in `platform/check`. Before the layouts so each is reviewed through it.
4. **Inbox and Notes on a phone.** Navigation, the Inbox list, Note reading and typed response controls, with markdown, images and sandboxed mockups fitting a narrow screen. Needs Tasks 1 and 3 and the PWA's Task 7.
5. **Views and the Session console on a phone.** A2UI components and the console reflow for touch and a narrow screen; surfaces inside Notes follow. Needs Task 4, the PWA's Tasks 8 and 11, and the offline state from its Task 4.
6. **Push and fingerprint on the device.** An owner checklist and the Android-only fixes it finds: push delivery with the tailnet off, action buttons, free text opening the app, passkey registration and assertion by fingerprint, and the refused request without it. After the PWA's Tasks 5 and 6.
7. **OAuth consent over the tailnet.** The Authorise Note's consent redirect completing on the phone and returning to Core over the tailnet, recorded per provider. After Core completion's consent flow and Task 2.
8. **Phone checklist in the release routine.** The real-device checklist (install, push, fingerprint, OAuth, layouts) becomes a short Skill or document that the owner runs after a UI change and before Task 9. After Tasks 6 and 7.
9. **Native shell decision.** A decision record that sets criteria up front (missed notifications, no inline text reply, widgets, install friction), assesses them against a period of use, and says build or do not build. Last, because it needs evidence from use.

## Done when

- The owner installs the PWA from Chrome on an Android phone at the tailnet HTTPS address and it opens as a home-screen app.
- The Inbox, a Note with a mockup and diagram, an A2UI View and the Session console are usable on the phone at 360 px wide, with screenshots from the harness in `platform/check`.
- With the tailnet disconnected, a Note's notification appears with its kind and summary. With it connected, a quick response from an action button answers the Note; a free-text Note opens the app.
- Answering an Authorise Note on the phone asks for the fingerprint, and a direct API call without a WebAuthn assertion is refused.
- An OAuth consent started from an Authorise Note completes on the phone, with the redirect returning to Core over the tailnet, or the project records which provider does not accept it and what is done instead.
- The owner's real-device checklist is written and has been run once with its results kept.
- A decision record says whether a native shell is built, with the evidence.

## Risks and open questions

- **OAuth redirect over the tailnet.** Some providers refuse a redirect URI that is not public HTTPS or `localhost`. The owner decides, from Task 7, whether a different route is needed; that may change what the specification says about exposure, and is raised then.
- **Always-on VPN.** Web Push works with the tailnet down but answering and Views do not, so the expected setup is always-on VPN. If the owner wants otherwise, Task 2 records what then works.
- **Passkey recovery.** A lost phone needs a recovery route that does not weaken the gate. It is the PWA brief's open question, and the owner's decision there applies here.
- **Android notification behaviour.** Battery optimisation, Doze and notification channels can delay or drop pushes. Task 6 records what the owner must set; a native shell is the fallback and counts towards Task 9.
- **No unattended device test.** An agent cannot run a real phone, so Tasks 6 to 8 end in owner checks. Emulation (Task 3) covers layout and installability, not push, fingerprint or Doze.
- **PWA limits** (§23). Free-text answers open the app and inline replies are not possible; the owner decides in Task 9 whether that is worth a native shell.
- **Layout churn.** The renderer's catalog grows with each app's Views. Keep the phone layouts in the catalog's components, so a new component is checked at phone size in the harness.
