# Desktop UI prototype — design

## Intent

A single clickable HTML file showing the complete target-state desktop UI for the platform in `context/specification.md` and `context/platform-architecture.md` (PR #7). Fake data, shallow interactivity. Its purpose is for Rob to walk through the whole UI and react to it. Rob accepted it as the reference design. The screen details haven't been refined; that's for later.

- **Goals:** every surface the spec and architecture imply has a screen; navigation works; each Note kind shows its own way of being answered.
- **Non-goals:** real behaviour, the mobile layout, accessibility polish, a final component catalog.
- **Anti-goals:** a dashboard-first home screen (works against Principle 4); detail work that should wait for later rounds.

## Decisions (Rob's)

- **Layout A — mail client:** rail · list · detail. Every section uses list-and-detail.
- **Style:** "Warm & soft" (cream `#fbf6f1`, DM Sans, coloured kind pills, pill buttons). Panes use D's tighter radius (~8–10px, not 16–20px). No coloured stripe down the cards.
- **Accent:** terracotta `#b5573b` (replaced the original orange). Decide pills moved to blue so they don't echo the accent; Blocked and Always ask use their own red.

## Approaches considered

Layout: A mail client (chosen), B triage board (cramped for answering), C pinned inbox with tabs (busy). Style: calm paper, dense dark, bright & friendly → variations B–E; C chosen with tweaks.

## Screens (my proposal)

**Rail:** Inbox · Open session · Apps (Scheduler, Kid admin, Fitness, Learnings, each with a health dot) · Work (Tasks, Projects, Sessions) · Platform (Policy, Sources & trust, Registry, Ledger, Monitoring, History, Knowledge, Evals). The Platform section is the platform app's own Views (the spec makes the platform an app). ⌘K opens search, or raises a Note from anywhere.

1. **Inbox:** the list is grouped *Needs you / For information* and can be filtered by kind and app. The detail pane changes with the Note kind:
   - Decide — choose an option
   - Review — staged Deliverable, with approve / edit / decline
   - Steer — free text plus suggested answers
   - Authorise — grant, with a WebAuthn prompt
   - Do — done or snooze
   - Info — acknowledge

   Every Note shows its provenance and trust. Any Note can be opened into a thread. Special cases: a held reaction to an Unknown sender ("approve once / approve and trust sender"), and a cross-app Note answered part by part.
2. **Raise a Note:** compose, addressed to the front door or to a named app.
3. **Open session:** a chat that ends in the required capture step: Project/Task, Knowledge, Policy, or nothing.
4. **Sessions:** running / held / done list; console with live stream, steer box, cost.
5. **Tasks:** across all apps, filtered by state, performer, app and date. Task detail shows state, what it's blocked on, staged Deliverables, its Sessions and its History.
6. **Projects:** goal, Tasks, last activity, a "gone quiet" flag.
7. **App page:** tabs for Views · Tasks · Triggers · Policy · Health · Knowledge. Views are mocked app Views: the Scheduler week, Kid admin deadlines, Fitness training trend, the Learnings proposals queue.
8. **Platform:**
   - Policy — autonomy grid of apps × task types, with ratchet history
   - Sources & trust — channels and the originator trust list
   - Registry — lifecycle, capabilities, health
   - Ledger — spend
   - Monitoring — health, activity, cost, learning, quality
   - History — log you can query
   - Knowledge — wiki pages, with scope, freshness and provenance
   - Evals — pass rate per app

## Left to the builder

- Single file, vanilla HTML/CSS/JS, hash routing. Fake data held in one JS object.
- Buttons that would act show a toast ("would approve…").
- Charts as inline SVG.
- Output at `design/desktop-ui.html`.
