# Platform Specification

> **Scope of this document.** It defines the concepts and the domain language of the platform — *what things are and how they relate*. It deliberately says nothing about how anything is built, hosted, stored, scheduled, or executed, nor in what order it is delivered. Any sentence describing a mechanism belongs in a different document.
>
> This is the source of truth for vocabulary. Terms defined here are used consistently everywhere else; synonyms are not introduced.
>
> **Nothing here is permanent.** This document is expected to be refined as the system is built, and a later session is welcome to question anything it says and to propose something better.

---

## Purpose

A single-owner platform on which AI agents carry out work across several areas of life and work — software development among them, but not privileged among them.

## The governing idea

Agent capacity is abundant and getting cheaper. What is scarce is **the owner's attention, and the owner's ability to verify work they did not produce.**

The platform is therefore not best understood as a system for getting work done. It is an **attention-allocation system staffed by agents**. The product is the entire platform and the apps on top of it; the Inbox is its focal point. Everything else either feeds the Inbox or earns the right to bypass it.

Every concept below is shaped by that: work carries a declared cost of verification, autonomy is earned rather than granted, and the system's success is measured by how little of the owner's attention it needs to spend while quality remains high.

## Principles

1. **The system heals and learns.** Not as an aspiration but as a mechanism: a failure becomes a test case, a correction becomes a change to durable knowledge, and both pass through review. Progress is observable as growth and pass rate of the verification set — never asserted.
2. **The owner contributes only where required.** "Required" is defined by an evolving Policy and shrinks over time, through earned autonomy and low-friction resolution.
3. **Apps own their domain; the platform owns governance.** An app knows its subject completely. It does not decide when work happens, who approves it, or what counts as failure.
4. **Nothing requires the owner to go and look.** Anything that matters arrives at the Inbox. Surfaces the owner must remember to visit are surfaces that will be forgotten, and in a system acting on the owner's behalf the worst failure is a silent one.
5. **Single owner.** Not a constraint to be designed around later — a defining property.

## Shape

Four layers and one role:

- **Platform** — governance. Inbox, Policy, Registry, Ledger, Monitoring.
- **Apps** — domains. Each owns its subject entirely.
- **Work** — Triggers, Tasks, Projects, Sessions.
- **Stores** — Knowledge, State, History, Evals.
- **Manager** — the judgement role standing between work and the owner's attention.

---

## Platform

The platform holds no domain knowledge and no domain logic. It governs, and it provides the surface on which the owner meets the system.

### Inbox

The single place where matters awaiting the owner sit, and where the owner raises anything of their own. The owner's interface to everything the system is doing, and the only channel by which the system asks for anything.

A **Note** in the Inbox is of one kind:

- **Info** — something the owner should know, requiring nothing.
- **Question** — something only the owner can say, answered in their own words: a preference, a direction, a fact.
- **Decide** — a choice only the owner can make, including granting permission or access.
- **Review** — work done, offered for confirmation and feedback.

Every Note carries: its originating app, a priority, and the provenance of anything it asserts.

A Note is answered in place. It carries the responses it will accept: a quick one such as approve or decline, or an open thread where a quick answer will not do. The owner may also start a Note of their own, and that is how anything the owner raises reaches the system.

### Policy

What the system is permitted to do, expressed per app. Three dimensions:

- **Autonomy** — one of: always ask · propose then act · act and report · act silently. Autonomy is held per **gate** ([Capabilities](#capabilities)): the same app may send email only with approval while adding calendar entries on its own.
- **Capability scope** — which capabilities may be used, and whether for reading or for changing things.
- **Content trust** — how far each originator is trusted ([Capabilities](#capabilities)), and how much trust work in each app needs before it may react to material without surfacing it first.

Policy **ratchets**. A gate earns promotion after a run of sound outcomes and is demoted on a bad one. This is the mechanism by which Principle 2 is delivered; without it, the owner either approves everything forever or grants blanket trust once and lives with the consequences.

### Registry

What exists and whether it is well. Apps, their lifecycle state, the capabilities each offers and consumes, and the health of each. The Registry is bidirectional: apps appear in it both as consumers of capability and as providers of it.

### Ledger

What the system is spending, per app and per task type, and at what cost tier. Cost is a governed resource, not a byproduct.

### History

The immutable record of what the system has done. Written by the system, queried rather than read, never relied upon as the home of anything the system needs to remember — that is Knowledge's job.

### Monitoring

The measurement of how the system is doing, read from Registry, History, Ledger and Evals together: are triggers firing, are capabilities still usable, is work failing, is spend tracking, are evals passing, how is the learning loop progressing, and how good is the work as the owner judges it.

Its output is **Inbox Notes**, raised through the platform app's Manager. A lapsed authorisation, a trigger that has gone quiet, a stalled project, a regression in the verification set, spend running hot — each reaches the owner as a Note. Its measures may also be browsed as a View, but consistent with Principle 4, nothing relies on the owner consulting it.

One regular delivery is relied upon as the system's liveness signal: its **absence** is meaningful to the owner.

---

## Apps

An **App** is a domain. It owns its subject completely and owns nothing about governance.

**An app owns:** what it knows; the reasoning and logic particular to its subject; the data it holds; the surfaces on which it presents that subject to the owner; the capabilities it offers to other apps; and its own Manager.

**An app does not own:** when work happens, who approves what, what counts as a failure, how the owner's attention is spent, or any private notion of any of these. Eight apps each inventing governance is precisely what makes a single Inbox impossible.

**The platform is itself an app.** It has knowledge, data, surfaces, triggers, health and a Manager like any other. The system observing and improving itself therefore needs no special machinery.

### App lifecycle

**Live** → **Paused** → **Retired**.

Lifecycle and autonomy are separate dimensions. An app is never born trusted: every one of its gates starts at the autonomy floor, its output reaches the Inbox for confirmation, and it rises only by the ordinary operation of the ratchet. **Paused** is always available to the owner, for any app, at any time. An app that is only an idea is not yet in the Registry; building it is ordinary work.

### The app contract

Every app declares the following. This list is the platform's only interface to a domain, and it is what makes "build a new app" a tractable piece of work rather than a bespoke one.

| Declared | Meaning |
|---|---|
| **Subject** | What domain this app covers, and what falls outside it |
| **Knowledge** | What it durably knows, and at what scope that knowledge applies |
| **Data** | The domain data it holds and is responsible for |
| **Views** | The surfaces on which the owner may browse this subject |
| **Capabilities consumed** | What it needs to be able to do, and whether for reading or changing |
| **Capabilities offered** | What it exposes for other apps to use |
| **Triggers** | The standing rules by which work in this domain arises |
| **Task types** | For each: its deliverable, the Steps it moves through, its cost of verification, and what should happen when it fails |
| **Gates** | The points at which Policy decides whether a change waits for the owner: a change to the world, or to the app's own plan |
| **Policy defaults** | Starting autonomy per gate, and content-trust posture |
| **Manager** | The judgement this app applies before spending the owner's attention |
| **Evals** | The verification set, which must exist before any of the app's gates rises above the autonomy floor |
| **Health** | What "this app is working" means, observably |

### Views

Apps offer two kinds of relationship with the owner, and both are necessary: **Inbox Notes** are where the owner and an app answer each other, and **Views** are places the owner goes to look. A domain whose value is in being browsed — a position, a trend, a board — needs a View; it is not well served by notes arriving.

---

## Manager

The **Manager** is a role, one per app, and it is the judgement layer between work and the owner's attention.

A Manager:

- maintains the plan, so that what remains to be done may change without ceremony
- determines what is next and what is blocked
- notices work that has gone quiet, and proposes abandoning it
- judges whether a goal has been met, and proposes closing it
- **decides what reaches the Inbox and what it absorbs itself**

That last responsibility is the Manager's reason for existing, and the governing rule of the whole design follows from it:

> **Only Managers place Notes in the Inbox** — besides the owner, who may always raise one. Triggers, Tasks and Sessions never do so directly.

Without that rule, every app independently decides it deserves the owner's attention, and the Inbox becomes something the owner stops reading.

A Manager operates under Policy like anything else. It holds no privileged standing outside the model. Being a role, it may be held by fixed logic where no judgement is needed — a liveness delivery should not depend on an agent being available.

**The platform app's Manager is the front door.** Anything the owner raises that is not addressed to a particular app arrives there, to be answered, routed, or decomposed across several apps.

**Work that spans two apps is owned by both.** Each answers for its own part under its own Policy. The app that started the work leads it and raises the Note, so the owner sees one matter and not two. The platform app's Manager arbitrates where the two cannot agree, and escalates where neither should decide alone.

**Absorption is deferred.** A Manager is the right place for the judgement of what to absorb, but it has nothing yet to judge against. For now every Note a Manager raises reaches the Inbox, and what should have been absorbed is learnt by watching which Notes the owner ignores. Tuning follows observation rather than preceding it.

**A Note asks only for a real decision.** Where there is nothing only the owner can decide, it tells the owner what happened and asks for no answer. Where there is, the owner is asked once: the Manager settles what to propose, and asks for approval of the change itself.

---

## Work

### Trigger

A standing rule, owned by an app, by which work arises: on a schedule, on an event, or at the owner's request. A Trigger is not work and never completes; it creates Tasks or starts Steps.

A Trigger is always standing, so a one-off future obligation is not one. Something due on a date — a payment, an item to bring on the day — is a Task carrying that date, and a standing Trigger sweeps for what is coming due. Held that way it shows up in a View and it lasts, which a one-off rule would not.

### Task

The single unit of work. It completes, and it produces a **Deliverable**:

- a proposed change to a codebase
- a change to the owner's commitments or records
- a message
- a document
- a change to data
- a set of **proposals or findings** — work whose outcome is other work, rather than a change to the world
- nothing

A Task also carries its **cost of verification** — how expensive it is for the owner to confirm the work was done well. This is declared, because it determines what may be batched, what may be automated, and what should never be.

A Task is the continuity container for its own work: it persists across however many Sessions are needed.

A Task is work to be done, whoever does it, and it says which: the system or the owner. Some work only the owner can do — packing a lunch on the morning of a trip — but what the platform can reach grows over time, so the performer of a given kind of work may change while the work itself does not. It belongs in the same list either way. A Task also carries the date by which it must be done, where it has one.

A Task is in one of five states:

- **Ready** — not started, with nothing stopping it.
- **Active** — being worked.
- **Blocked** — waiting on the owner, another app, or the world.
- **Done** — its deliverable produced.
- **Abandoned** — closed without one.

A Blocked Task always names what it waits on, which is what lets a Manager tell work that is waiting properly from work that has been forgotten.

### Project

An optional grouping of Tasks sharing a goal. The goal is the stable element; the set of Tasks is expected to evolve, and a changed breakdown is the normal case rather than an event requiring ceremony.

Active Projects compete for the same capacity to work, so each has a **rank**: its place in one order across all apps, which only the owner sets. Work on a higher-ranked Project starts before work on a lower-ranked one. Rank decides what starts next; it stops nothing under way, and a Project that is waiting holds up none below it.

The owner may **pause** an active Project. Work under way finishes and its result is kept, but no Step or Task of the Project starts until the owner unpauses it. It keeps its rank and its plan, and may still be edited, ranked or abandoned.

Most apps never have a Project. Where work is recurring with occasional exceptions, imposing one produces empty containers.

A Project's characteristic failure is not collapse but **silence**. One that has gone quiet should be raised for a decision: continue, or abandon.

### Step

A piece of work on a Task or a Project, of one **kind** — planning, carrying out, checking. A Task's type declares the kinds of Step it moves through, in order, and a kind may recur: more work follows feedback, and another plan follows a request for changes. A Project has plan Steps: one when it is created, and another whenever its breakdown should be revisited.

Planning within a Task or a Project is a Step, never a Task of its own. A Task whose Deliverable is proposals is still a Task.

A Step whose result needs approval is **held** at its gate ([Capabilities](#capabilities)), and its Task is Blocked on the owner until the gate is passed.

### Session

One bounded engagement with an agent — a single exchange or many, with the owner present or not. It is where agent work happens, and it carries the outcome and the cost. Except when Open, a Session works on a Step of a Task or Project. Its internal unit is a turn; turns are not a domain concept.

Three modes:

- **Unattended** — nobody present. Most work.
- **Attended** — the owner may watch and steer.
- **Open** — the owner is present, there is no Task, and no deliverable is contracted.

### Open Sessions

An **Open Session** is exploratory: settling a design, framing a goal, asking something, thinking aloud.

Open Sessions are where Projects, Knowledge and Policy are **born**, which makes the way out of them load-bearing. Each ends by deliberately capturing its outcome into one of four destinations:

1. a new Project or Task
2. durable Knowledge
3. a change to Policy
4. nothing

This is the human half of Principle 1. Failures teach the system through evals; the owner's judgement becomes durable through capture. Uncaptured, it is re-argued from scratch the following month.

---

## Capabilities

A **Capability** is something an app can use that it does not itself provide. Two kinds, kept distinct because they fail differently:

- **Tool** — the ability to reach or act on something outside the app. Has an authorisation, a scope, and a health: it can become **unavailable**.
- **Skill** — a procedure the system knows how to carry out. Has a version and a verification set: it can be **wrong**, but never unavailable.

The changes a Tool can make to the world are simply its calls — send an email, add a calendar entry, merge a change. Where Policy decides whether a change waits for the owner, its app declares a **gate** in front of it. A gate may equally stand in front of a change to the app's own plan, such as accepting a Task's plan. Reading passes no gate. A Task is broader: one piece of work may pass several gates, and Policy governs each gate separately.

Both exist at two tiers:

- **Platform tier** — the shared repertoire available across apps.
- **App tier** — particular to one domain.

The tier describes where a capability is defined and maintained, not who may use it: Policy governs use independently, and a shared tool is not unrestricted merely because it is shared.

**Apps are themselves providers.** An app offers capability to other apps, retaining ownership of its own subject. Where one domain uncovers something belonging to another, it uses that app's offered capability; an app may read another's data but never changes it directly, and no app learns another's subject.

### Sources

A **Source** is where material comes from. It has two levels: the **channel** through which material arrives — a mailbox, a calendar, a chat, an account, the web — and the **originator** of each item within it, such as the sender of an email.

Every item carries the **trust level** of its originator:

- **Internal** — the owner and the system itself, including what the owner's own accounts and devices produce.
- **Trusted** — originators the owner has named.
- **Unknown** — everything else, and anything whose originator cannot be verified.

Trust is granted and withdrawn only by the owner. The system may suggest trusting an originator; it never raises a trust level itself.

---

## Stores

Four, each with one owner and a stated lifetime.

| Store | Holds | Character |
|---|---|---|
| **Knowledge** | What the system durably knows | Reviewed before it lands; carries its scope, its provenance, and how fresh it is |
| **State** | What apps and the system hold and carry between occurrences of work — operational working state, and each app's domain data | Owned by the app that holds it; operational state is replaceable, domain data is durable |
| **History** | What has happened | Immutable, queried, never the home of anything that must be remembered |
| **Evals** | The verification set | The substrate of learning; grows from every failure and every correction |

**Knowledge scope** is explicit: platform-wide, app, project, or the particular subject a project acts upon. A standard that applies to one target is not a fact about the world.

The dominant failure of long-lived knowledge is not absence but confident staleness, which is why freshness and provenance are properties of the store rather than afterthoughts.

---

## Invariants

1. **Only Managers place Notes in the Inbox**, besides the owner.
2. **Changes to the platform never ratchet.** Autonomy for them remains at "always ask", permanently, because a platform fault can disable the means by which the owner would be told of it. A system that can promote its own autonomy has no autonomy model. The platform here means the governing parts: the Inbox, Policy, the Registry, the Ledger and these invariants. An app's own domain logic, knowledge and skills are not the platform, and they ratchet like any other work.
3. **No gate rises above the autonomy floor without a verification set covering it.** Otherwise there is nothing to distinguish learning from drift.
4. **Work that takes in material from outside the owner's control does not also act on the world.** Taking in and acting are separate, with the owner between them, unless Policy has explicitly said otherwise for that gate or the material comes from an originator trusted enough for it.
5. **Apps change one another's data only through offered capability.** An app may read another's data; it never changes it directly.
6. **One regular delivery is relied upon as the liveness signal**, so that its absence is informative.

---

## Boundaries

- **Single owner.** Notes have one recipient and requests have one source. The moment work requires coordination between people — review by others, requests from others — it does not belong here.
- **The platform does not define how work is carried out.** It governs work; it does not specify the manner of its execution.
- **Diagnosing a failed platform is out of band** and not a platform concern.

---

## Open questions

- **The Inbox's note kinds.** The four kinds have been tested against few real cases, and none of them yet fits a Task the owner performs.
- **The attention budget.** Deferred by decision, not unresolved: every Note a Manager raises reaches the Inbox until there is evidence of what should not. The question it leaves open is what a Manager would eventually weigh one domain's claim against another's with.
- **Order of adoption.** Which domains come first. Value concentrates where work is frequent and verification is cheap.
- **Conflicting Policy across apps.** Where two apps own a piece of work and their Policies differ, something has to settle it. One idea: the stricter applies. Another, proposed by the architecture: each part of the work is applied under the Policy of the app that owns that part, and the leading app gathers every part into one Note.
- **Review of shared capability.** A regression in a platform-tier capability degrades several domains at once. One idea: a higher verification bar, and a stricter standard of review for change, than app-tier capabilities carry.
- **"Propose then act".** It could mean the plan is approved and the work then proceeds without further asks, or that the system acts after a notice period unless the owner objects.
- **The ratchet's signal for silent work.** A "run of sound outcomes" is observable where the owner reviews or is told; for work that acts silently there is no owner signal to count.
