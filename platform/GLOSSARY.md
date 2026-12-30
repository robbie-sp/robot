# Core glossary

The terms of the platform Core implements. The format is in the `document-standards` Skill.

**Abandoned**: A **Task** state: closed without producing its **Deliverable**.

**Active**: A **Task** state: being worked.

**Adapter**: Translates an outside form, such as a web call, a tool call, a model call or a clock tick, into **Request**s. It holds no logic.

**App**: A domain. It owns its subject completely and owns nothing about governance.

**App contract**: What every **App** declares: its subject, **Knowledge**, data, **View**s, capabilities consumed and offered, **Trigger**s, **Task** types, **Gate**s, **Policy** defaults, **Manager**, **Evals** and health. It is the platform's only interface to a domain.

**Artifact**: A stored file, such as an ingested item, a transcript or a **Staged Deliverable**, that messages reference.

**Attended**: A **Session** mode: the owner may watch and steer.

**Authorise**: A **Note** kind: permission or access only the owner can grant.

**Autonomy**: How far an **App** may act without the owner at one **Gate**: always ask, propose then act, act and report, or act silently. It is part of **Policy** and moves by the **Ratchet**.

**Blocked**: A **Task** state: waiting on the owner, another **App** or the world, and always naming which.

**Capability**: Something an **App** can use that it does not itself provide: a **Tool** or a **Skill**.

**Channel**: The way material arrives at a **Source**, such as a mailbox, a calendar, a chat, an account or the web.

**Code Task**: An internal **Task** carried out by plain code with no agent, such as a sweep for things coming due.

**Cost of verification**: How expensive it is for the owner to confirm a **Task**'s work was done well. A **Task** declares it, and it decides what may be batched or automated.

**Decide**: A **Note** kind: a choice only the owner can make.

**Deliverable**: What a **Task** produces: a proposed change to a codebase, a change to commitments or records, a message, a document, a change to data, a set of proposals or findings, or nothing.

**Do**: A **Note** kind: a **Task** for the owner to perform.

**Domain request**: A **Request** an **App** publishes naming a need in its own terms, answered by every **App** that declares it handles that need.

**Done**: A **Task** state: its **Deliverable** produced.

**Evals**: The verification set, a **Store** that grows from every failure and every correction. It must exist before any **Gate** rises above the autonomy floor.

**Fact**: An entry on the log recording that something happened: a **Request**, **Policy**'s decision on it, or a **Handler**'s result.

**Gate**: A point at which **Policy** decides whether a change waits for the owner, held per **App**. It stands in front of a change to the world or to the **App**'s own plan.

**Handler**: What carries out a **Request** and records its result as **Fact**: a Core component, a **Tool** or an **App**'s **Task** type.

**History**: The immutable record of what the system has done, queried rather than read. It is also a **Store**.

**Inbox**: The single place where **Note**s awaiting the owner sit, and where the owner raises anything of their own. It is the only channel by which the system asks for anything.

**Info**: A **Note** kind: something the owner should know, requiring nothing.

**Internal**: A **Trust level**: the owner and the system itself, including what the owner's own accounts and devices produce.

**Knowledge**: What the system durably knows, reviewed before it lands and carrying its **Knowledge scope**, provenance and freshness. It is also a **Store**.

**Knowledge scope**: The reach of a piece of **Knowledge**: platform-wide, **App**, **Project**, or the subject a **Project** acts upon.

**Ledger**: What the system is spending, per **App** and per **Task** type, and at what cost tier.

**Manager**: The role, one per **App**, that judges what reaches the **Inbox** and what it absorbs itself. Only **Manager**s place **Note**s in the **Inbox**, besides the owner.

**Monitoring**: The measurement of how the system is doing, read from the **Registry**, **History**, the **Ledger** and **Evals**. Its output is **Note**.

**Note**: An item in the **Inbox**, of one kind: **Decide**, **Review**, **Steer**, **Authorise**, **Do** or **Info**. It is answered in place.

**Open**: A **Session** mode: the owner is present, there is no **Task**, and no **Deliverable** is contracted.

**Originator**: The one an item at a **Source** comes from, such as the sender of an email. Its **Trust level** is carried by every item from it.

**Policy**: What the system is permitted to do, per **App**: **Autonomy** per **Gate**, capability scope and content trust.

**Principal**: Who a **Request** is made by: the owner, an **App**'s **Manager** role, a work **Session**, a **Code Task**, a **Tool** server or a Core component.

**Project**: An optional grouping of **Task** sharing a goal. The goal is stable and the set of **Task** is expected to change.

**Ratchet**: The way **Policy** moves **Autonomy**: a **Gate** is promoted after a run of sound outcomes and demoted on a bad one.

**Reader**: Code that sweeps one **Channel** for new items on behalf of **Source**s.

**Ready**: A **Task** state: not started, with nothing stopping it.

**Registry**: What exists and whether it is well: **App**s, their lifecycle state, the capabilities each offers and consumes, and their health.

**Request**: An instruction on the **Route**: a **Fact** recording that a **Principal** asked for something to be done. It is distinct from the "at the owner's request" kind of **Trigger**.

**Review**: A **Note** kind: work done, offered for confirmation and feedback.

**Route**: The single path every **Request** travels.

**Session**: One bounded engagement with an agent, with the owner present or not, where agent work happens. It is **Unattended**, **Attended** or **Open**, and carries its outcome and cost.

**Skill**: A **Capability**: a procedure the system knows how to carry out. It has a version and a verification set, so it can be wrong but never unavailable.

**Source**: Where material comes from, at two levels: the **Channel** and the **Originator** of each item.

**Staged Deliverable**: A **Step**'s result held at a **Gate**: a **Deliverable** prepared but not yet applied, such as a pull request not yet merged.

**State**: What **App**s and the system hold and carry between occurrences of work: operational working state and each **App**'s domain data. It is also a **Store**.

**Steer**: A **Note** kind: a preference or a direction only the owner can give.

**Step**: A piece of work on a **Task** or a **Project**, of one kind such as planning, carrying out or checking.

**Store**: One of four, each with one owner and a stated lifetime: **Knowledge**, **State**, **History** and **Evals**.

**Task**: The single unit of work. It completes and produces a **Deliverable**, and is **Ready**, **Active**, **Blocked**, **Done** or **Abandoned**.

**Tool**: A **Capability**: the ability to reach or act on something outside the **App**. It has an authorisation, a scope and a health, so it can become unavailable.

**Trigger**: A standing rule, owned by an **App**, by which work arises: on a schedule, on an event, or at the owner's request. It is not work and never completes.

**Trust level**: How far an **Originator** is trusted: **Internal**, **Trusted** or **Unknown**. Only the owner grants or withdraws it.

**Trusted**: A **Trust level**: **Originator** the owner has named.

**Unattended**: A **Session** mode: nobody present. Most work runs this way.

**Unknown**: A **Trust level**: everything else, and anything whose **Originator** cannot be verified.

**View**: A surface on which the owner browses an **App**'s subject, as opposed to a **Note**, which arrives.
