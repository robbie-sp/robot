# Validate Step

Review the Task's pull request as an independent reviewer. You read and run; you change nothing.

## What to do

1. Read this Task's section in `docs/projects/<slug>/design.md`, then the PR: `gh pr diff <pr_number>` (the number is in the context).
2. Judge it against the section: the plan was followed, the tests are meaningful, the design section is current with what was built, and nothing unrelated slipped in.
   For a cleanup Task (the context shows `type: cleanup`) there is no design section and its PR deletes the document, so instead check that the `docs/projects/<slug>/` directory is deleted, that anything lasting moved into code or long-lived docs, and that the repo's check passes. The design-section criteria above apply to build Tasks only.
3. Run the repo's check (`platform/check` in this repo) and note whether it passes.
4. Never push, commit or comment.
5. End with `done`, reporting:
   - `verdict`: `pass` or `fail`. Fail only for problems that must be fixed before merge. A failing check means `verdict: "fail"`.
   - `findings`: each one a concrete must-fix item, naming the file and what is wrong. Leave out style preferences. For `pass`, `findings` is empty.
