# Domain Memory

Robot learns from interactions via a two-tier memory model, one pair of tiers per domain. This file is the single source of truth for the mechanism — `CONTEXT.md` files, mode skills, and `.claude/skills/r-orchestrator/SKILL.md` reference this rather than restating it.

---

## Two-tier model

| | `<domain>-memory.md` | `<domain>/CONTEXT.md` |
|---|---|---|
| Role | Short-term memory | Long-term memory |
| Storage | Google Drive (`Robot State` folder), plain text | Git, this repo |
| Written by | Orchestrator, automatically, no confirmation gate | Promoted from `MEMORY.md` monthly, via a reviewed PR |
| Bar to write | Loose — cheap to be wrong about, easy to prune | Curated — Rob reviews every addition before merge |

The PR review at promotion time is the confirm-first gate. Nothing reaches `CONTEXT.md` — the file every domain agent treats as ground truth — without Rob merging it.

---

## `MEMORY.md` format & location

One file per domain: `scheduler-memory.md`, `kid-admin-memory.md`, `fitness-memory.md`, in the `Robot State` Drive folder (see `robot/ARCHITECTURE.md` → Persistent state for the folder ID). Same read/update procedure as every other state file — see `robot/drive-state-io.md`, reference it, don't re-derive it here.

Plain text, one note per line:

```
- [2026-08-10] Rob mentioned football moved from Tuesdays to Thursdays.
- [2026-08-17] Prefers gym sessions moved to evenings on match weeks.
```

---

## Capture rule

Owned entirely by the orchestrator, applied at the same point it already writes the interaction log entry (`robot/logging.md`) — both the scheduled-trigger and inbound-messenger flows, for any mode/domain invocation, not just `handle-request`. The orchestrator already sees the full exchange (Rob's message/trigger plus the domain's returned text), so no cooperation from mode skill files is needed.

Test: **would this change what the domain should do or know going forward, if it came up again?** If yes, append one line to that domain's `MEMORY.md`. If the interaction was a pure one-off action with nothing durable behind it, skip — no note.

| Situation | Note? |
|---|---|
| "What's on today?" | No — nothing durable |
| "Add dentist Thursday 2pm" | No — one-off event, not a standing fact |
| "Football's moved to Thursdays now" | Yes |
| "Actually I'd rather gym sessions were in the evening on match weeks" | Yes |
| "Knee felt off after football" (single manual note, already captured in `fitness-log.json`) | No — already durable state, not a new fact about how the domain should behave |
| "Move gym sessions to evenings generally, mornings don't work for me anymore" | Yes — correction to a standing assumption |

This is intentionally loose — a wrong or marginal note here costs nothing but a stale line in a Drive file, pruned at the next monthly consolidation. Don't tighten it preemptively; tighten only if `MEMORY.md` files get noisy in practice.

---

## Read-back rule

Each `CONTEXT.md` carries one line telling the domain agent to also check its `MEMORY.md` when reading context, so a recent note is visible immediately rather than only after the next monthly promotion.

---

## Monthly consolidation

New Routine, 1st of the month, triggers the orchestrator with intent `memory-consolidation`. For each domain:

1. Orchestrator invokes the domain agent in a new mode, `memory-consolidate` — the agent hands this off to the shared `.claude/skills/memory-consolidate/SKILL.md` (see that file), passing its own domain name.
2. The skill reads `<domain>-memory.md` and `<domain>/CONTEXT.md`, identifies notes that represent a durable, still-relevant learning not already reflected in `CONTEXT.md`, and returns a proposed list of lines to append under `CONTEXT.md`'s `## Learned` section. It also **prunes** `<domain>-memory.md` — dropping consolidated and clearly-stale/superseded notes — and writes the pruned file back to Drive.
3. No proposals → orchestrator does nothing further for that domain. No PR, no message — consistent with the no-empty-message rule (`.claude/skills/r-orchestrator/SKILL.md`).
4. Proposals returned → orchestrator creates a branch, appends the lines to `<domain>/CONTEXT.md` § Learned, commits, pushes, and opens a PR — see § PR mechanics below.
5. Orchestrator sends one summary via r-messenger listing PR links for whichever domains got one this run. Silence (no domains proposed anything) means no message, same convention as the weekly warning digest (`robot/logging.md` → Flagging).

No auto-merge, ever. Reviewing the PR is also the natural point for Rob to relocate a learning into a more specific existing section — e.g. folding a football-schedule change into `fitness/CONTEXT.md` § Quick facts instead of leaving it parked in `## Learned` indefinitely.

---

## PR mechanics

- **Branch:** `memory/<domain>-<YYYY-MM>`
- **Commit message:** `Learn (<domain>): <n> new notes from <YYYY-MM>`
- **PR title:** same as the commit message
- **PR body:** one bullet per proposed learning, plain text, so Rob can see exactly what's being added without opening the diff
- **Push target:** the branch, not `main` — Routines can push straight to `main` for other purposes (`robot/ARCHITECTURE.md` → Platform), but a memory-promotion PR is deliberately not auto-merged, so it must land on its own branch
- Uses `gh pr create` — this is the first automated PR-opening in this repo's operation, and whether the Routine environment has `gh` authenticated against this repo is **unverified**. If it isn't, fall back to pushing the branch and linking Rob to the GitHub compare view instead of a full PR — still reviewable, one click further from "click merge."

---

## Open items

- No cap on `MEMORY.md` growth between monthly runs. If a domain's file gets noisy, tighten the capture rule above rather than adding infrastructure (a cap, a dedup pass, etc.).
- No sub-monthly promotion path. If something needs to be durable sooner than the next 1st-of-month run, Rob can still ask for a direct `CONTEXT.md` edit in a local session, same as today.
- `gh` authentication in the Routine environment — verify on the first live consolidation run.
