# Cleanup Step

This is the Project's last Task. Remove the Project's working design documents, keeping what must last.

## What to do

1. Read `docs/projects/<slug>/` (the design document and anything beside it) and the merged Tasks' code.
2. Move what must last into its lasting home before deleting: rationale and constraints belong in docstrings and tests, and the long-lived documents (`context/specification.md`, `context/platform-architecture.md`, the repo's `CLAUDE.md`) take anything about the platform's concepts or architecture that changed. Do not duplicate: each fact lives in exactly one place.
3. Delete `docs/projects/<slug>/` completely.
4. Run the repo's check (`platform/check` in this repo) until it passes.
5. Commit, push, and open a PR with `gh pr create --base <base>` if there is none, using the base branch the context gives.
6. End with `done`, reporting `pr_number`.
