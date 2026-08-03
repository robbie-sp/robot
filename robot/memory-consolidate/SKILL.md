---
name: memory-consolidate
description: Shared memory-promotion skill, invoked by any domain persona (scheduler, kid-admin, fitness, future domains) for its `memory-consolidate` mode. Reads that domain's short-term MEMORY.md, proposes durable additions to its CONTEXT.md, and prunes MEMORY.md. Not domain-prefixed — one skill, parameterized by domain name, to avoid a near-duplicate copy per domain.
---

# Memory — consolidate

Read before acting:
- Mechanism definition: `robot/memory.md`
- The calling persona passes a `domain` value (e.g. `scheduler`, `fitness`) — everything below is relative to that domain: `<domain>-memory.md` (Drive) and `<domain>/CONTEXT.md` (this repo).

**Step 1 — Read `<domain>-memory.md`** from Drive (see `robot/ARCHITECTURE.md` → Persistent state for the read procedure). No file found (first run for this domain, nothing captured yet) → nothing to propose, skip to Step 4 with an empty result.

**Step 2 — Read `<domain>/CONTEXT.md`**, in full, paying particular attention to the existing `## Learned` section and any other section a note might already be reflected in.

**Step 3 — Classify each note in `<domain>-memory.md`**

For each line:
- Already reflected in `CONTEXT.md` (verbatim or in substance), or superseded by a later note, or no longer relevant → drop it (this is the pruning).
- Durable, not yet reflected anywhere in `CONTEXT.md` → keep as a **proposal**: one `- [YYYY-MM-DD] <fact>` line for `## Learned`, dated with today's date (not the note's original date).
- Genuinely unclear whether it's durable yet (e.g. only mentioned once, might have been a one-off) → leave it in `<domain>-memory.md` unpruned, to be reconsidered next month once there's more signal.

**Step 4 — Write the pruned `<domain>-memory.md`** back to Drive (create-new + read-latest, per `robot/ARCHITECTURE.md` → Persistent state) — containing only the notes carried over per Step 3's third bullet. If nothing was pruned and nothing needs to change, skip the write. If Step 1 found no file, skip this step too.

**Step 5 — Output result**

If there are no proposals: output exactly `No new learnings for <domain> this month.` — the orchestrator treats this as "nothing to do," no PR, no message (see `robot/memory.md` → Monthly consolidation, step 3).

If there are proposals: output them as a plain list, one proposed `## Learned` line per line, nothing else — the orchestrator appends this list verbatim to `<domain>/CONTEXT.md` and uses it as the PR body (see `robot/memory.md` → PR mechanics). Don't add commentary or a summary sentence; the list is the entire output.

If something was degraded but this completed, end with `[WARNING: <detail>]`. If it did not complete, end with `[ERROR: <detail>]` instead. See `robot/logging.md`. This is your final output — stop here.
