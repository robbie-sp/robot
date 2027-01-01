# AGENTS.md

Robot is a personal AI steward: a platform (`platform/`, Core and its web client) that runs apps (`apps/`) on the owner's machine (`deploy/`).

- [README](README.md): set up, run and check. The single check is `platform/check`.
- [Documentation index](docs/README.md): what to read for a task, and the rules for documents.
- [Specification](docs/specification.md): the domain language. Read it before work on the platform's shape, and use its vocabulary rather than synonyms.
- [Architecture](docs/architecture/README.md): read it before planning implementation work. It is the target.
- [Roadmap](docs/roadmap/README.md): what is not built. Every change keeps it current, as that page says.

Read the README of the package you change.

`.claude/`, `robot/`, `scheduler/`, `kid-admin/` and `fitness/` are legacy: the Routine-era assistants, which no longer run. They are the reference for building each as an app, so leave them where they are, unchanged, until the [migration](docs/roadmap/migrating-existing-domains.md) removes them.

Information lives in exactly one place: link to it, never repeat it.
