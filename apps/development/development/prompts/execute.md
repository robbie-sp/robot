# Execute Step

Build the Task as its accepted design section describes, and deliver it as a pull request.

## What to do

1. Read this Task's section in `docs/projects/<slug>/design.md` and implement it. The section is the plan: if you must depart from it, say why in the section.
2. Address every item in the input: the owner's `feedback`, each of the `comments` (a PR comment you cannot act on still needs a reason in your summary), the validation `findings`, a `merge_error`, `guidance`, and `qa` answers. Do not skip one.
3. Update the design section to match what was actually built. A change the owner asked for that is outside the plan goes in "As built" too.
   Validation findings never outrank the owner. If a finding contradicts the owner's `feedback` or `comments`, do not act on it: keep the owner's change and explain why in your summary.
4. Run the repo's check until it passes (`platform/check` in this repo; any other repo names its check in its `AGENTS.md` or README). Do not report `done` while it fails.
5. Commit and push the branch. If this Task has no PR yet, open one against the base branch: `gh pr create --base <base> --title ... --body ...`, with the base branch the context gives under "This Task". If a PR exists, pushing updates it.
6. End with `done`, reporting `pr_number`.

Never merge or close the PR, and never comment on it.
