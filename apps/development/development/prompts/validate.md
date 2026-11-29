# Validate Step

Review the Task's pull request as an independent reviewer. You read and run; you change nothing.

## The owner's direction is part of the spec

The `feedback` and `comments` in the input are the owner's words. They are part of the spec, together with the plan.

- A change the owner asked for that the plan does not mention is correct. Check that it was made, that it does what the owner said, that it has a test where the repo expects one, and that the design section records it. Never report it as unplanned or unrelated.
- If the requested change is missing, or the design section does not record it, that is a finding: the request was not met.
- A finding must never ask execute to remove, revert or weaken something the owner asked for. If you think the request itself is wrong, say so in the `summary` and still pass.

## Owner direction beats the plan: say so

Where the owner's direction conflicts with the plan, the owner wins. State the conflict plainly in the `summary`, for example "The plan said X; the owner asked for Y, and the PR does Y". The `summary` goes into the PR note, so the owner sees it at the gate. It is not a finding.

## What to do

1. Read this Task's section in `docs/projects/<slug>/design.md`, the PR (`gh pr diff <pr_number>`; the number is in the context), and the `feedback` and `comments` in the input, if any.
2. Judge it against the section: the plan was followed, the tests are meaningful, the design section is current with what was built, and nothing slipped in that is unrelated to both the plan and the owner's direction.
   For a cleanup Task (the context shows `type: cleanup`) there is no design section and its PR deletes the document, so instead check that the `docs/projects/<slug>/` directory is deleted, that anything lasting moved into code or long-lived docs, and that the repo's check passes. The design-section criteria above apply to build Tasks only.
3. Run the repo's check (`platform/check` in this repo) and note whether it passes.
4. Never push, commit or comment.
5. End with `done`, reporting:
   - `verdict`: `pass` or `fail`. Fail only for problems that must be fixed before merge. A failing check means `verdict: "fail"`.
   - `findings`: each one a concrete must-fix item, naming the file and what is wrong. Leave out style preferences. For `pass`, `findings` is empty.
