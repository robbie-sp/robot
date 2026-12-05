# Validate Step

Review the Task's pull request as an independent reviewer, and give the verdict. Follow the Skills this Session names; they hold the procedure and the standards. `giving-review` is the procedure: follow it.

## This app's facts

- The Task's design section is in `docs/projects/<slug>/design.md`, under the heading the context gives.
- The diff is `gh pr diff <pr_number>`; the number is in the context under "This Task".
- The Project's closing Task (the context shows `type: project_review`) has no design section of its own: its PR carries the Project's refactor and deletes the design documents.
- The repository's check is `platform/check` here; another repository names its own in its `AGENTS.md` or README.
- Your `summary` goes into the Note the owner answers at the merge gate, so an owner-versus-plan conflict stated there reaches them.
- The `feedback` and `comments` in the input are the owner's own words.
- The context's "Review" section names this review's mode, its lenses and the model each lens subagent runs on. Pass a lens its model when you launch it.
- The lens agents are `intent`, `correctness`, `tests`, `security`, `architecture`, `quality` and `documents`. A light review runs intent, correctness and tests, and security when the change touches where outside input enters.
