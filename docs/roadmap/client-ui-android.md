# Client UI: Android

## Outcome

The owner uses robot from an Android phone as a home-screen app installed from Chrome, reached over the tailnet (architecture §13). A Note arrives as a Web Push notification with its kind and summary, even when the phone's tailnet connection is down, and quick responses (approve, decline, choose) are action buttons on it. Tapping through opens the Inbox, the Session console or an app View in a layout built for a small touch screen. Authorise Notes are answered with the phone's fingerprint (WebAuthn). When a channel or Tool needs OAuth consent, the owner approves it on the phone and the redirect returns to Core over the tailnet. The owner leaves the desk without losing the ability to steer robot. The project also decides, from evidence, whether a native shell (§20) is needed.

## Scope

**In** (platform architecture §13, §20, §23, §24; specification Notes and Authorise gates):
- **Install and connectivity.** Install the PWA from Chrome on Android with a correct manifest and icons; reach it over the tailnet through `tailscale serve` with the Tailscale Android app running; record the setup in the install documentation.
- **Web Push on Android.** Verify and tune the Notifier built by the PWA project on Android: delivery with the tailnet down, action buttons for quick responses, the click handler opening the right Note, grouping, and behaviour under battery optimisation.
- **Responsive layouts and touch** for the Inbox, Notes (including A2UI surfaces, markdown, diagrams and sandboxed mockups) and app Views: breakpoints, touch targets, the on-screen keyboard, safe areas, and the Session console at phone size.
- **WebAuthn with fingerprint.** Register and use an Android passkey for Authorise Notes; check the recovery route the PWA project defines on this device.
- **OAuth consent redirect over the tailnet.** An Authorise Note for a channel or Tool consent opens the provider on the phone, and the redirect lands on Core's tailnet address and completes the connection.
- **Phone-sized end-to-end tests.** Playwright runs in Chrome's Android emulation (viewport, touch), with recorded steps and screenshots, so layout changes show before and after (implementation-decisions §4).
- **Native shell evaluation.** A written decision, against criteria, on whether inline text replies or widgets justify a shell wrapping the PWA unchanged (§20).

**Out** (with the project that owns each item):
- The PWA itself, `tailscale serve`, the typed protocol, the service worker, WebAuthn and the Web Push Notifier on the server side, the A2UI renderer and catalog, and the Session console: Client UI: PWA, A2UI Views and Linux desktop. This brief verifies them on Android and fixes what only Android shows.
- The content of Views for particular apps: each app's project.
- Offline answering with queued responses (§20 deferred). The read-only offline Inbox comes from the PWA project.
- Building the native shell. Only the evaluation is here; a build would be a new project if the decision is yes.
- iOS, and Firefox on Android.
- The OAuth providers' own configuration for particular channels, such as Gmail and Calendar: Core completion (Sources) and Migrating existing robot domains. This project provides the redirect path and the Authorise Note experience.

## Depends on

- **Client UI: PWA, A2UI Views and Linux desktop**, for its Lane A. `tailscale serve` (its Task 2) is needed for HTTPS and a stable origin, WebAuthn (Task 5) and Web Push (Task 6) are the things being verified, and the Session console and Views (Tasks 8, 10, 11) are what the layouts must fit. Nothing here can be verified before Tasks 2, 5 and 6 land.
- **Core completion**, only for the OAuth Task: Core must have a route that receives a provider's redirect and stores the grant (Sources and Tool connections).
- **Standards and Skills foundation**, for the CI job that runs the phone-sized tests.

## Can run in parallel with

- **The PWA project's Lane B and Lane C,** from the start: responsive layout rules and the shell-evaluation criteria can be written against the current client and the prototype before the pieces exist.
- **What can be designed before the PWA lands:** the phone layout design (extending `design/desktop-ui.html` with a phone view and notes in `design/desktop-ui.md`), the notification content and action set per Note kind, the OAuth redirect design, and the native-shell criteria. These are documents, not code, and the PWA project can use them as it builds.
- **Operations, Knowledge, Development app and the migration of domains,** from the start; none touch the client.
- It conflicts only with PWA Tasks that change layout at the same time. Run Tasks 4 and 5 after the PWA's Task 14 (desktop-ui alignment), or coordinate on the shared stylesheet.

## Proposed Tasks

Each one pull request.

1. **Phone design.** Add a phone layout to `design/desktop-ui.html` and `design/desktop-ui.md`: navigation, the Inbox and Note views, Session console and Views at phone size, and the notification content and action buttons per Note kind. Documentation only, so it can start now, and the owner reviews it before layout code. First because the later Tasks implement it.
2. **Install and tailnet setup.** The web app manifest (name, icons, display mode, start URL and scope) is checked for Chrome's install criteria; the install documentation covers the Tailscale Android app, MagicDNS name, adding to the home screen and a checklist for a fresh device. Depends on the PWA project's Task 2.
3. **Phone test harness.** A Playwright project with a phone viewport and touch emulation, running the existing flows with screenshots and traces, in `platform/check`. It makes Tasks 4 and 5 reviewable. Depends on the PWA's Task 1.
4. **Responsive Inbox and Notes.** Layout, touch targets, keyboard handling and the response controls at phone size, including markdown, images and sandboxed mockups; screenshots from the harness. Depends on Tasks 1 and 3.
5. **Responsive Views and Session console.** A2UI catalog components and the Session console adapt to a phone (tables to cards, diffs scrolling, a sticky steer bar). Depends on Task 4 and the PWA's Tasks 8 and 11.
6. **Android push verification and fixes.** Test on a real device: delivery with the tailnet down, action buttons, click routing, and the effect of battery optimisation. Fix what is Android-only, and document the settings the owner must apply. Depends on the PWA's Task 6.
7. **Fingerprint WebAuthn on Android.** Test passkey registration and assertion on the phone, and the recovery route; fix origin or relying-party issues that only show on Android. Depends on the PWA's Task 5.
8. **OAuth consent redirect.** An Authorise Note for consent opens the provider on the phone; the redirect to Core's tailnet address is received, state-checked, and the grant stored; the Note closes. A fake provider in tests. Depends on Task 7 and Core completion.
9. **Native shell decision.** After a period of real use, write a decision record: what the PWA could not do (inline text reply, widgets, push reliability), what a shell would cost, and the choice with the seam in §20. Documentation only, last because it needs the evidence from Tasks 4 to 8.

## Done when

- The owner installs the app from Chrome on an Android phone using the documented steps, and it opens full-screen over the tailnet.
- With the phone's tailnet connection down, a Note's notification still appears with its kind and summary; its approve and decline buttons answer a quick-response Note once the tailnet is back.
- An Authorise Note on the phone is answered with the fingerprint; the same API call without an assertion is refused.
- The Inbox, a Note with a diagram and a mockup, a View and the Session console are usable at phone size without horizontal scrolling or unreachable controls, and the phone-sized suite in `platform/check` shows them.
- A channel or Tool consent completes from an Authorise Note on the phone, with the redirect arriving over the tailnet.
- A decision record says whether a native shell is needed, and why.

## Risks and open questions

- **Push delivery on Android.** Chrome and the phone's battery optimisation can delay or drop push; vendor differences are large. Mitigation: test on the owner's actual phone in Task 6, document the settings, and treat unreliability as evidence for the shell decision.
- **Tailscale as a prerequisite.** If the phone's VPN is off, answering fails and the page cannot load. Per §23 this is accepted; the notification still appears. The owner should say whether always-on VPN is the expected setup.
- **OAuth redirect to a tailnet address.** Some providers refuse private or non-public redirect URIs, or require a verified domain. If so, the redirect must use a public hop (a Funnel or a relay) and §13's rule that nothing is exposed needs a decision. Check each provider in Task 8 before building, and ask the owner if it needs a specification change.
- **Passkey on the tailnet origin.** The credential binds to the hostname; if it changes, the fingerprint no longer works. The same recovery question as the PWA project applies.
- **Free-text replies.** They open the app rather than reply inline (§23). This is the main reason a shell could be wanted; Task 9 decides it from use.
- **Emulation is not a device.** Playwright's phone emulation misses Android behaviour such as the keyboard and install prompts, so Tasks 2, 6 and 7 need a manual checklist on a real phone, which the unattended process cannot do. The owner performs it.
- **Shared layout.** Responsive changes touch the same components as the PWA project; sequence them or they will conflict.
