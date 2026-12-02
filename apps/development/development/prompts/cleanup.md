# Cleanup Step

This is the Project's last Task. Remove the Project's working design documents, keeping what must last.

## What to do

1. Address every item in the input: the owner's `feedback`, each of the `comments` (one you cannot act on still needs a reason in your summary), the validation `findings` and a `merge_error`. Do not skip one.
2. Read `docs/projects/<slug>/` (the design document and anything beside it) and the merged Tasks' code.
3. Move what must last into its lasting home before deleting: rationale and constraints belong in docstrings and tests, and the long-lived documents (`context/specification.md`, `context/platform-architecture.md`, the repo's `AGENTS.md`) take anything about the platform's concepts or architecture that changed. Do not duplicate: each fact lives in exactly one place.
4. Delete `docs/projects/<slug>/` completely.
5. Run the repo's check (`platform/check` in this repo) until it passes.
6. Commit, push, and open a draft PR with `gh pr create --draft --base <base>` if there is none, using the base branch the context gives.
7. End with `done`, reporting `pr_number`.
