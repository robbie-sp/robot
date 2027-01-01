# Documentation

| To | Read |
|---|---|
| Learn the concepts and vocabulary | [Specification](specification.md) |
| Plan any work on the platform's shape | [Architecture](architecture/README.md) (the target) |
| See what is not built | [Roadmap](roadmap/README.md) |
| Set up, run and check the repository | [README](../README.md) |
| Work on Core | [`platform/`](../platform/README.md) |
| Work on the web client | [`platform/ui/`](../platform/ui/README.md) |
| Write or change an app | [`apps/`](../apps/README.md) |
| Understand Development | [Specification](../apps/development/specification.md), [how it works](../apps/development/README.md) |
| Install, update or recover Core | [`deploy/`](../deploy/README.md) |
| Look up how the legacy assistants behaved | [`scheduler/`](../scheduler/CONTEXT.md), [`kid-admin/`](../kid-admin/CONTEXT.md), [`fitness/`](../fitness/CONTEXT.md) (legacy) |

Rules:

1. One home per fact; link to it.
2. `docs/` is the target. How the code works and why is in the README beside it. The gap between them is in the roadmap and nowhere else.
3. What the code can say is left to the code and its docstrings.
4. No history, status notes or dates.
5. Link with relative Markdown links, not section numbers; the check fails on a broken one.

How to write them: [`document-standards`](../apps/development/skills/document-standards/SKILL.md).
