# Sources and trust

## Sources

Everything pulled from outside (mail, calendars, chats, account data such as Garmin or Hevy, web pages) arrives as material from a Source, through Core's Sources component; there is no other way in. Each channel has a **reader**, which fetches new items and reports each one's originator and whether that originator was verified. Readers for channels several apps share (email, calendar) live in the platform; a reader for a channel only one app cares about lives in that app. Sources, never the reader, assigns each item's trust level from Policy's settings and records the item as a Fact.

A **sweep** of a channel starts in one of four ways: on a schedule, run by Sources inside Core with the Scheduler's missed-fire rule and creating no Tasks; on a hook, when an outside service notifies; manually, when the owner asks; or from a Session, through a broker Tool ("sweep my inbox for school mail", or fetching a web page), whose results arrive as stamped items like any other. Channels are registered in the Registry; the owner grants their authorisations through Notes, and Core holds their credentials.

## Trust levels

The levels are the specification's: Internal, Trusted, Unknown. An item takes the trust of whoever verifiably sent or authored it, with no exceptions:

- Each kind of channel defines how it verifies an originator: for email, sender authentication (SPF, DKIM, DMARC); for chat, the platform's verified sender. **What cannot be verified is Unknown**, whatever it claims.
- A forward or reply takes the trust of its verified sender: from a Trusted person, Trusted; from the owner, Internal.
- An attachment takes its item's trust. A link followed from an item is a new item from the web, and Unknown.
- Something in the owner's own accounts written by someone else (an invitation, a shared document) takes its author's trust.

Policy holds two settings: how far each originator is trusted (one list, across all apps), and, per app and where needed per task type, how much trust is needed to react without the owner. The thresholds are seeded from the app's manifest at install, Internal when it declares none.

## Reactions

The check is made when material becomes a reaction. When a Session publishes a domain request, creates a Task or stages a Deliverable, the Request carries the lowest trust level that Session has read, tracked by the broker and not reported by the agent. If it is below the app's threshold (the Task type's, for a Task), the reaction is held for the owner. A Request with no stamp (the owner's, a Manager's, Core's) is never held for trust. Once a reaction is allowed or approved, the work that follows from it is not marked: the apps answering a domain request act on its structured content, under their own Policy.

The system may suggest trusting an originator, as when the Note for a held reaction offers to trust its sender; only the owner grants or withdraws trust.

## New material

Each app's Triggers declare which new items interest it, by simple filters such as channel, originator or kind. Every interested app reacts independently, so an item two apps react to may produce duplicate work and two Notes; Monitoring counts such items, which is the signal to introduce a lead app. An item no app is interested in is recorded and nothing more.
