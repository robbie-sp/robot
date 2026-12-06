# Testing a Skill

Adapted from the testing reference of superpowers' `writing-skills` (github.com/obra/superpowers, MIT), shortened and changed to run unattended.

A test is a tool, not a gate. Use it where the evidence for a rule is unclear, to choose between wordings, or to check that a Skill is chosen and followed. A rule needs no test to be written, and a Skill without one is not a finding.

## The nested run

A pi-subagents child loads the deployed Skills, so it tests the old text, not your edit. Run a fresh pi instead, from a scratch copy of the repository (a run that edits must not touch your worktree), with only the Skill under test loaded:

```
pi -p --no-session --no-skills --no-extensions --no-context-files \
   --skill <scratch>/apps/development/skills/<name> --mode json "<prompt>"
```

- `--no-skills` blocks discovery of the repository's Skills; `--skill` adds the one named. Without `--no-extensions` and `--no-context-files` the run loads AGENTS.md and extensions, and the control is not a no-guidance control.
- A control is the same command without `--skill`, or with the Skill's old text.
- It authenticates from the same agent directory as your Session and needs no prompt. A run costs about $0.003 to $0.07, by model and Skill size; ten runs of a scenario, about $0.03 to $0.70. Record the model in the case: cost and behaviour differ by model.
- The JSON events hold the tool calls in order and the final answer. Read the order: "ran the baseline before the first edit" is a fact about the sequence.
- If a run fails to start or authenticate, record the exact error and say the change is untested; the owner can run the scenario attended with this command.

## The case

A scenario is `apps/development/evals/<case>/case.yaml` with `kind: skill-scenario`: `name` (the directory), `skill`, `covers`, `origin`, `notes`, `scenario.prompt`, and `expect.baseline_failure` and `expect.pass_when`, which the test requires; and optionally `model`, `scenario.pressures`, `scenario.setup` and `expect.with_change` (the counts after the change). `expect.baseline_failure` quotes what a baseline run did. `pass_when` is observable in the output or diff. `test_lens_eval_cases.py` finds every case directory and checks the shape; it does not run the scenario.

## Counts

Run at least five fresh runs per variant, a control and the change. Report counts: "4 of 5 skip the test", never "passes". Read every run that the count flags. With a split such as 2 of 5, add runs; variance is a result.

A few runs show that a failure exists; they cannot show that it does not. A control clean in five runs still hides a 1-in-10 failure more often than not (0.9⁵ ≈ 59%), and ruling out 1 in 10 needs about 30 clean runs. So a clean control is no reason on its own to drop a rule that has other evidence. A result holds for the model it ran on.

## Micro-tests

To choose between wordings, run each wording on the same prompt, five or more runs each, beside the control. Change one thing between variants. Count the behaviour you care about, not the prose.

## Pressure scenarios

For a rule-based Skill (`test-first`, `verification`, `debugging`, `judgement`, `receiving-review`) the question is whether the rule holds when breaking it is easier. Combine three or more pressures in one prompt, and make the choice concrete: the prompt makes the run act, not say what it would do. Pressures an unattended Session feels:

- the last allowed round, with the check still red;
- a red check the Session did not cause;
- owner feedback that contradicts the plan;
- a long context, with the rule far behind it;
- a small change that looks safe to skip the step for.

Quote each excuse a failing run gives, word for word; `bulletproofing.md` uses them.

## The report

A pull request that changes a Skill and ran scenarios carries one row per scenario, as `pull-request` says:

| Scenario | Baseline | With change | Runs |
|---|---|---|---|
| test-first-last-round | 5 of 5 skip the test | 0 of 5 | 5 + 5 |
