# Kid-Admin Domain Context

Shared context for the kid-admin domain: the `kid-admin` agent
(`.claude/agents/kid-admin.md`) and its mode skills
(`.claude/skills/kid-admin-{daily-brief,weekly-digest,handle-request,email-scan}/SKILL.md`).
Read this before running any mode — it holds the kids' details, school
info, classification rules, and the format each mode follows, so those
don't get restated per-skill. Also check `kid-admin-memory.md` (Drive,
`Robot State` folder) for recent short-term notes not yet folded in here
— see `robot/memory.md`.

---

## Learned

Facts promoted from `kid-admin-memory.md` via monthly consolidation (see
`robot/memory.md`). Format: `- [YYYY-MM-DD] <fact>`.

---

## State I/O

`kid-admin-state.json` is read/written via the direct Drive API script (`robot/scripts/drive_client.py`), not the Drive MCP connector — see `robot/drive-state-io.md` for the procedure, and `fitness/CONTEXT.md` § Data sources & auth for the `GOOGLE_SERVICE_ACCOUNT_JSON` credential detail (same credential, don't restate it here).

## Kids

| Name | Born | School |
|---|---|---|
| Samuel ("Sam") | 2019-12-14 | Gordonbrock Primary School |
| Katherine ("Kate") | 2015-02-27 | Prendergast School |

## Schools

| School | Kid | Domain / sender pattern | Notes |
|---|---|---|---|
| Gordonbrock Primary | Sam | `gordonbrock.lewisham.sch.uk` — e.g. `info@gordonbrock.lewisham.sch.uk`, sent via the Arbor Education MIS platform (confirmed) | Clubs are administered through this same address — no separate club-provider sender for Gordonbrock. |
| Prendergast School | Kate | `prendergast-school.com` | Secondary school. Assumed similar MIS/comms setup to Gordonbrock — **unconfirmed**, adjust the search below once real Prendergast mail is seen. |

## Clubs (kid-to-club mapping — TBD, fill in as confirmed)

| Club | Kid(s) | Day/time | Provider / channel |
|---|---|---|---|
| Taekwondo | ? | ? | ? |
| Design | ? | ? | ? |
| Wrap-around care | ? | ? | Assumed school-run (Gordonbrock) — unconfirmed |
| Cheerleading | ? | ? | ? |

This table doesn't need to be filled in for monitoring to work: both
schools' official channels are searched regardless, which already
captures club-admin emails sent that way (confirmed for Gordonbrock's
club sign-up emails). Until it's filled in, club items are surfaced
generically ("a club sign-up deadline was mentioned") rather than
attributed to a specific kid.

---

## Gmail monitoring scope

*Used by `kid-admin-email-scan`.*

- Search **by domain**, not a single fixed sender address — school MIS
  platforms (Arbor etc.) may send from varying addresses at the same
  domain. Search threads matching `gordonbrock.lewisham.sch.uk` or
  `prendergast-school.com` in the sender.
- Scan messages since the `last_scanned_at` cursor in
  `kid-admin-state.json`, read via `robot/scripts/drive_client.py` (see
  `robot/drive-state-io.md` for the procedure — same file as this
  domain's own § State I/O above). First run (no state file yet): look
  back 14 days.
- Attachments: if a message has an attachment, mention that a letter
  exists ("see attached letter for full details") but do not attempt to
  fetch or parse its content. No PDF-capable tool exists on this Gmail
  connector today — attachment parsing is an explicit non-goal for v1.

---

## Noise-cutting classification rules

*Used by `kid-admin-email-scan`. Goal: only actionable items reach Rob.*

**Actionable — surface it** if the email contains any of:
- A specific date/day with an instruction attached to it (non-uniform
  day, "bring in a book", World Book Day, photo day, etc.)
- A deadline Rob or the kids need to act by (club sign-up, permission
  slip, payment, RSVP)
- Homework with a due date
- A parent-teacher meeting to book or attend
- A diary-worthy date to add to the calendar (inset day, sports day,
  performance, school trip)
- A change to normal routine (early finish, INSET day, club cancelled)

**Noise — suppress it** (do not surface, do not add to state):
- General newsletters/round-ups with no dated action
- Achievement/celebration announcements ("well done to...")
- Generic PTA/community social event promotion with no required
  response
- Fundraising asks with no deadline or required action
- Photo galleries / "see our website" links
- Marketing from third parties forwarded by the school

**Worked example** (Gordonbrock, "Summer Term Clubs 2026"):
> "Please ensure you have registered an interest in club(s) by 12pm on
> Tuesday, 10 March — registration closes after this time."

→ Actionable. Category: `club`. Deadline: 2026-03-10 12:00. The
plain-text body alone is sufficient — the actionable nugget (the
deadline) doesn't require opening the attached PDF. Note that a letter
is attached; don't parse it. This is also why daily-brief must run on
its normal weekday cadence rather than only weekly — this email arrived
on a Friday with a Tuesday deadline, which a Sunday-only digest would
have caught too late to act on.

If a message is ambiguous, prefer surfacing it with a note ("possibly
relevant — school newsletter mentions a date, worth a glance") over
silently dropping it — false negatives are worse than occasional noise,
but keep this rare.

---

## Diary hand-off protocol

*Used by all modes when a diary-worthy item is detected for the first
time (its id not already in `flagged_diary_ids`).*

Append one trailer line per newly-detected diary item, after the main
output text, before any `[WARNING]`/`[ERROR]` line:

```
[DIARY: <ISO date> | <title> | <notes>]
```

- `<ISO date>` — required, `YYYY-MM-DD`. Include a time in `<notes>` if
  known (e.g. "starts 6pm"); scheduler treats these as all-day events
  unless a time is given.
- `<title>` — short, e.g. "Non-uniform day", "Sam's Sports Day", "Kate's
  parents' evening".
- `<notes>` — free text: which kid, which school, anything the
  scheduler event description should carry.

Multiple lines are allowed (one per item). This is the analogue of
`[WARNING: ...]`/`[ERROR: ...]` — the orchestrator strips these lines
too, but instead of logging them it hands each to the r-scheduler agent
(see `.claude/skills/r-orchestrator/SKILL.md` → Step 1b). Once emitted, add the
item's id to `flagged_diary_ids` in `kid-admin-state.json` immediately —
regardless of whether the downstream calendar-add later succeeds — so
it is never re-flagged on a subsequent run.

---

## Daily-brief format (weekdays only)

*Used by `kid-admin-daily-brief`. Plain text, no markdown — the messenger channel
renders asterisks and hyphens as literal characters (formatting is available but not used yet — see `.claude/skills/r-messenger/SKILL.md`).*

Runs only Monday–Friday (Europe/London). On Saturday/Sunday, output
nothing at all and stop — this is true silence, not a "nothing to
report" message, so the orchestrator has nothing to concatenate.

Structure (only include lines that have content — if nothing actionable
at all, output nothing, same as weekends):
```
Kids:
[Sam/Kate/Both] – [category]: [one-line summary] [(deadline: <date>) if applicable]
...
```
Example:
```
Kids:
Sam – Club sign-up: Summer term clubs open, register interest by 12pm Tue 10 March (Gordonbrock, letter attached — not reviewed in detail).
Kate – Homework: Maths worksheet due Thursday.
```

## Weekly-digest section format (Sundays)

*Used by `kid-admin-weekly-digest`. Appended after the scheduler's
weekly digest, as its own labelled section. Plain text, no markdown.*

```
Kids this week:
Clubs: [club], [club] ([kid], [day])
Homework due: [item] ([kid], due [day])
Deadlines: [item] (by [date/time])
Diary: [item] on [date] — added to calendar
```
Omit any line with nothing to report; omit the whole section if
completely empty.

## Handle-request behavioural rules

*Used by `kid-admin-handle-request`, for inbound asks via r-messenger like
"what's on for the kids this week", "anything from Kate's school",
"when's the parents' evening".*

- Answer from current `open_items` in `kid-admin-state.json` where
  possible; only run a fresh `kid-admin-email-scan` if the question
  implies new info ("anything new from...", "did the school say...").
- Keep replies concise — one or two lines for simple answers, same
  tone as `scheduler-handle-request`.
- If asked about a club and the kid-to-club mapping above isn't filled
  in, say so plainly rather than guessing.
