# Execute Step

Build the Task as its accepted design section describes, and deliver it as a pull request. Follow the Skills this Session names; they hold the procedure and the standards. `receiving-review` is how you answer the input, `test-first` how you write the code, and `pull-request` how you deliver it.

## This app's facts

- The Task's design section is in `docs/projects/<slug>/design.md`, under the heading the context gives. It is the plan, and it records what was actually built, including an "As built" note for anything the owner asked for outside the plan.
- The input's items are the owner's `feedback`, each of its `comments`, the validation `findings`, a `merge_error`, `guidance` and the `qa` answers. Answer every one of them.
- The repository's check is `platform/check` here; another repository names its own in its `AGENTS.md` or README.
- Open the PR with `gh pr create --base <base>`, taking the base branch from the context under "This Task". If the Task already has a PR, pushing the branch updates it.
- Review your own diff before you push, as `giving-review` says in self-review mode.
