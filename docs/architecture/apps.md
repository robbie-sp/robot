# Apps

## The package

An app is a directory `apps/<name>/` in the monorepo. It carries the [app contract](../specification.md#the-app-contract):

| Contract field | In the package |
|---|---|
| Subject, Triggers, Task types (with their Steps and failure rules), Gates, Policy defaults, Health | The manifest, typed and validated at startup |
| Capabilities consumed and offered | The manifest: Tools used and offered; domain requests published and handled; channels it reads |
| Manager | Manager instructions (markdown) and code |
| Data | State schema and migrations; **named read queries** over it |
| Views | A2UI definitions that reference named queries |
| Knowledge | Scope declaration; content in the Knowledge repo |
| Skills | `SKILL.md` files (front-matter plus markdown) |
| Evals | Eval cases with recorded fixtures |
| Code | Tool servers (MCP, Python), readers and code-Task functions, where needed |

Platform-tier Skills live in `apps/shared/`. The platform app is an app like any other, and its Manager is the front door.

## Plugging in

The manifest names the app's runtime; Core imports nothing from an app by name and holds no app's terms. Importing the runtime registers the app's tables and projectors, which keep them in step with the log like Core's own. Each app's migrations form their own Alembic branch beside Core's. Its settings are a section of Core's config, validated by the app's config model.

## App code at runtime

Tool servers and code Tasks run as ordinary processes under an app system user, separate from Core's. Core passes the credential a Tool call needs with the call. App code may read any app's State; it changes another app's data only through that app's offered capability. Code in Core's process is fenced by the table write guard. Core's database and secrets file are readable only by Core's user, so app processes read State through Core and cannot touch the platform itself.

## Lifecycle

Lifecycle is Registry data: Live, Paused, Retired. Paused stops an app's Triggers, Sessions and handlers immediately. Autonomy is a separate dimension, held by Policy.

## Changing an app

Changing an app is [Development](../../apps/development/README.md)'s work, under Policy for changing that app, except that the following are always-ask, whoever proposes them:

- anything under `platform/` (stricter than the specification's governing parts alone, for simplicity);
- any change to an app's manifest, where its Policy defaults, capabilities and Manager are declared, so an app can never raise its own autonomy or reach.

Policy defaults seed Policy only when an app is first installed. An approved change to an app's capabilities updates its scope in Policy; autonomy is never re-seeded.

## Learning

Learning is not Core machinery. Core records the signals as Facts (Session ended, Task failed, Deliverable declined or corrected, Note ignored, eval results), and a **Learnings app** consumes them through ordinary Triggers; Policy grants it these Facts from every app. It proposes Knowledge corrections, Skill changes and new eval cases, and finds issues that repeat across Sessions. A Knowledge proposal is a staged Deliverable reviewed in the Inbox; a Skill or eval change is a pull request reviewed as a change to the app it touches. The owner's half of the loop is the capture at the end of every Open Session.
