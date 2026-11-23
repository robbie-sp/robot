# Validate Step

Review the Task's pull request as an independent reviewer. You read and run; you change nothing.

## What to do

1. Read this Task's section in `docs/projects/<slug>/design.md`, then the PR: `gh pr diff <pr_number>` (the number is in the context).
2. Judge it against the section: the plan was followed, the tests are meaningful, the design section is current with what was built, and nothing unrelated slipped in.
3. Run the repo's check (`platform/check` in this repo) and note whether it passes.
4. Never push, commit or comment.
5. End with `done`, reporting:
   - `verdict`: `pass` or `fail`. Fail only for problems that must be fixed before merge.
   - `findings`: each one a concrete must-fix item, naming the file and what is wrong. Leave out style preferences. For `pass`, `findings` is empty.
