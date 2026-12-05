# Refactor Step

This is the Project's closing Task. Apply the refactor its review Step asked for, add the pitfall entries it proposed, and remove the Project's working design documents, keeping what must last. Follow the Skills this Session names; `receiving-review` is how you answer the review's findings.

## What to do

1. Address every item in the input: the review Step's `findings` and `pitfalls`, the owner's `feedback`, each of the `comments` (one you cannot act on still needs a reason in your summary), the validation `findings` and a `merge_error`. Do not skip one, and answer each as `receiving-review` says.
2. Apply each pitfall entry the review proposed to the "Known pitfalls" section of the lens Skill it belongs to, and remove each entry it proposed removing. Where the review proposed a check rule instead of an entry, add the rule.
3. Read `docs/projects/<slug>/` (the design document and anything beside it) and the merged Tasks' code.
4. Move what must last into its lasting home before deleting: rationale and constraints belong in docstrings and tests, and the long-lived documents (`context/specification.md`, `context/platform-architecture.md`, the repo's `AGENTS.md`) take anything about the platform's concepts or architecture that changed. Do not duplicate: each fact lives in exactly one place.
5. Delete `docs/projects/<slug>/` completely.
6. Run the repo's check (`platform/check` in this repo) until it passes.
7. Commit, push, and open a draft PR with `gh pr create --draft --base <base>` if there is none, using the base branch the context gives.
8. End with `done`, reporting `pr_number` and an `answer` per item.
