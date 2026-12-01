# Agentic code review: concepts, tools and practice

> **Status.** Research note, December 2026. A snapshot of the field to inform Development's review Skills (`giving-review`, `code-standards`, `receiving-review`); it is not a specification. Vendor figures are marked as such: almost every number in this field comes from a vendor or a single preprint, and benchmarks define "correct comment" differently, so compare tools only within one benchmark.

## 1. Summary

- **Precision beats recall.** The dominant failure of AI review is noise, not missed bugs. Developers stop reading a noisy reviewer, so the reviewer that flags 2 real issues beats the one that flags 20 mixed ones. Every serious system now has a verification stage that tries to refute candidate findings before they are posted.
- **Layer the review.** Deterministic tools enforce everything they can (format, lint, types, tests, SAST, architecture rules, duplication, dependency checks). The agent looks for what tools cannot: semantic bugs, intent mismatch, design and slop. The human judges intent, risk and tradeoffs. Nothing a tool enforces should reach the agent's comments, and nothing the agent can check should reach the human.
- **Review against intent, not just the diff.** A diff can only be judged correct relative to what was asked. The best reviewers are given the spec, design or ticket, the rules files and the surrounding code, not just the patch.
- **Fresh context, evidence, not confidence.** The reviewer runs in a fresh context, independent of the author. Each finding carries evidence (a `file:line` citation, a reproduction or a failing test), not a self-assigned confidence score.
- **Fan out by lens, then verify, dedupe, rank and cap.** Parallel finders, each with one concern (correctness, security, architecture, tests, slop), feed one verifier and ranker. Output is severity-tiered with a hard cap on nits.
- **Shift left.** The author's agent reviews its own work before the PR exists: run the check, then a fresh-context review, then fix. The PR bot is a backstop, and the human sees a change that has already survived two machine passes.
- **The reviewer is an attack surface.** PR content is untrusted input to a model holding repository credentials. Least privilege, no execution of PR code, and rules read from the base branch only.
- **Measure resolution rate.** The share of findings the author actually fixes before merge is the field's working metric of usefulness. It drives learned rules and tuning.

## 2. Why it matters now

- **AI amplifies whatever process exists.** DORA 2025: 90% of respondents use AI at work, and higher adoption correlates with higher delivery *throughput* and higher delivery *instability*. The report frames AI as an amplifier of an organisation's existing strengths and weaknesses, and points to small batches and disciplined review as prerequisites, not casualties. [DORA 2025]
- **Review is the bottleneck.** Author velocity becomes reviewer load. One study finds human reviewers exchange 11.8% more rounds on AI-generated code. Another finds human review declining as evidence of AI automation rises in merged PRs. [arXiv 2601.13754, 2610.11179]
- **The code itself is drifting.** GitClear (vendor; sells code analytics) reports, over 623M changes 2023–2026: duplicated blocks up 81%, within-commit copy/paste up 41%, error-masking constructs up 47%, two-week churn up 15%, and moved (refactored) code down from 21% of changed lines in 2022 to 3.8% in 2026. Treat the direction as more reliable than the magnitudes. [GitClear 2026]
- **Unattended agent review underdelivers.** An MSR 2026 study of 3,177 PRs found 60.2% of closed PRs reviewed only by code review agents sat in the 0–30% signal range, 12 of 13 agents averaged below 60% signal, and low signal correlated with abandonment. Mixed human-and-agent review improved merge outcomes. [arXiv 2604.03196]

## 3. Concepts

### 3.1 What review is for

A review answers four questions, at different altitudes:

| Question | Who answers it best |
|---|---|
| Does it do what was asked, and nothing else? | Agent with the spec, then human |
| Is it correct: no bugs, regressions, security holes? | Tools first, then agent |
| Is it maintainable: fits the architecture, simple, named well, tested, documented? | Tools for the mechanical part, agent and human for the rest |
| Is it the right change: risk, tradeoffs, reversibility, timing? | Human, informed by the agent's risk summary |

Google's and Atlassian's production data agree on what lands: bug, readability and maintainability comments are resolved more often than design comments. Design concerns are better raised before the code exists, at a design gate, than in line comments after. [Atlassian RovoDev, arXiv 2601.01129]

### 3.2 Signal-to-noise is the primary metric

- **More thoroughness can mean less signal.** CR-Bench (Nutanix, 2026): adding a Reflexion self-revision loop raised GPT-5.2 recall from 27.0% to 32.8%, but signal-to-noise fell from 5.11 to 1.95 and usefulness from 84% to 66%. Smaller models degraded worse. [arXiv 2603.11078]
- **Developers reject much of what is posted.** A 2026 preprint on 31,073 CodeRabbit comments found 56.3% of agentic reviews rejected, false positives the top reason. [via Augment]
- **Production systems trade quantity for quality.** Google filters ML review suggestions at serving time to show fewer, better ones. AutoCommenter's resolution rate is reported at about 40%. Atlassian's RovoDev reached 38.7% resolution against 44.5% for human comments. Meta's MetaMateCR reports a 19.7% actionable-to-applied rate. These are defined differently and are not comparable to each other. [Google Research, arXiv 2405.13565, 2601.01129]
- **Benchmarks disagree.** Claude Code configurations score 7–8% precision in one paper (AACR-Bench) and 37% in another leaderboard. Qodo reports 74.5% precision at 44.2% recall in its precise mode, and Augment reports 65%/55% for itself. Each benchmark counts a "hit" differently; CR-Bench, for example, counts every comment other than the known bug against precision, even correct ones. No vendor-independent production precision figure exists. [arXiv 2608.09290, CodeAnt, Augment, TT Lab]

What to measure instead, in one's own repository:
- **Resolution rate**: the share of findings fixed by merge, judged by a model at merge time.
- **Rejection reasons**: false positive, out of scope, style, already handled.
- **Escaped defects**: bugs found after merge that the review should have caught.
- **Cost and latency per review.**

### 3.3 Anatomy of a good review pipeline

The common shape across Claude Code Review, Bugbot, CodeRabbit and the academic hybrids:

```mermaid
flowchart LR
  A[Diff] --> B[Deterministic pre-pass<br/>drop generated, lockfiles, vendored;<br/>run lint, types, tests, SAST, arch rules]
  B --> C[Context gathering<br/>spec or design, rules files,<br/>callers and callees, history]
  C --> D1[Finder: correctness]
  C --> D2[Finder: security]
  C --> D3[Finder: architecture and design]
  C --> D4[Finder: tests]
  C --> D5[Finder: slop and simplicity]
  D1 & D2 & D3 & D4 & D5 --> E[Verifier<br/>re-derive each finding from the code,<br/>biased to refute]
  E --> F[Dedupe, rank by severity, cap]
  F --> G[Post: inline findings + summary<br/>+ check status]
```

- **Deterministic pre-pass.** Filtering and running tools is a job for code, not a model. It cuts noise and cost, and the agent can read tool output instead of re-deriving it. Hybrid static analysis plus LLM triage is the strongest evidenced pattern: false positives cut by 94–98% in one industrial study, and an 11× signal-to-noise gain in another. Figures vary widely by setup. [arXiv 2601.18844, 2509.15433, Semgrep]
- **Finders by lens.** One concern per pass keeps each prompt sharp. The same idea applies to a single human or agent reading the diff once per concern. Scale the number of finders with the size and risk of the change: Claude Code Review deploys more agents on bigger PRs.
- **Verification.** A separate stage, with fresh context, tries to disprove each candidate against the real code. This is the single biggest precision lever. Anthropic reports under 1% of findings marked incorrect after verification (internal figure). [Anthropic]
- **Rank and cap.** Deduplicate, sort by severity, post only the top tiers inline, cap nits (for example "at most five nits"), and put the rest in a collapsed summary or drop it.

### 3.4 Context engineering

What a reviewer needs, roughly in order of value:

1. **The intent**: the issue, Task design, spec section, or the PR description written for the reviewer.
2. **The rules**: `AGENTS.md`/`CLAUDE.md` for project rules, and a review-only file (`REVIEW.md` for Claude Code Review, a `## Code Review Rules` or review-guidelines section of `AGENTS.md` for Codex) saying what to flag, at what severity, and what to skip. Rules nearest the changed file apply to it.
3. **Surrounding code**: callers, callees, types and tests of what changed. Greptile builds a codebase graph for this, and agentic reviewers search for it on demand.
4. **History**: earlier review threads on the PR, so findings are not repeated and replies are honoured.

Rules for review files that hold up in practice:
- Keep them to instructions that change behaviour. General context belongs in `AGENTS.md`.
- Say what *not* to report: anything CI enforces, generated paths, lockfiles, pre-existing issues outside the diff unless severe.
- Demand evidence: "behaviour claims need a `file:line` citation".
- Read them from the base branch, never the PR. Otherwise a PR can lower its own bar (Claude Code Review enforces this).

### 3.5 Independence and evidence

- **Fresh context.** A reviewer sharing the author's session inherits its assumptions. Review in a new session or subagent that sees only the inputs above.
- **Model diversity.** AI reviewing AI from the same model risks shared blind spots (open question, ESEM 2026). A different model, or a different prompt and lens, for the reviewer is a cheap hedge.
- **Evidence, not confidence.** Self-reported confidence is poorly calibrated. Require each finding to cite the line, explain the failing input or path, and where possible give a failing test. Unverifiable claims are dropped or routed to a human as questions.
- **Running code.** Most PR bots read but do not execute. The author-side agent can and should run the check and targeted tests. A reviewer that can execute must do so in a sandbox, never with repository secrets (§6).

### 3.6 Severity and what not to say

Converging taxonomies:

| Claude Code Review | Codex | Development's `giving-review` |
|---|---|---|
| 🔴 Important: should be fixed before merge | P0 / P1 only posted on GitHub | **Finding**: must be fixed before merge |
| 🟡 Nit: minor, worth fixing (capped) | P2+ suppressed | **Nothing**: style preference, left out |
| 🟣 Pre-existing: bug already in the codebase | — | **Flag**: beyond this Task, raised separately |

The lesson common to all three: a small number of blocking findings, everything else suppressed or routed elsewhere. Style is the linter's job.

### 3.7 Learning loops

- **Bugbot** (vendor) turns reactions and replies on its comments, and human reviewers' comments, into candidate rules. It promotes those that keep producing resolved findings and disables those drawing negative signal. Cursor reports resolution rising from 52% to about 78%, 44,000 learned rules across 110,000 repos. [Cursor]
- **Claude Code Review** reads replies on earlier threads. Recurring false positives are fixed by a line in `REVIEW.md`.
- The general pattern: every rejected finding is a candidate rule, and every escaped defect is a candidate check, ideally a deterministic one.

### 3.8 Humans in the loop

- **Mixed workflows beat agent-only ones** on merge rate and abandonment. [arXiv 2604.03196]
- **"No findings" is not "safe".** Every vendor says so in its docs. The human gate exists for intent, risk and the things nobody thought to check.
- **Automation bias is the open risk.** Controlled studies of rubber-stamping AI-reviewed PRs are still missing. Mitigations: the merge view shows *what was checked and what was not*, not only a verdict. Keep changes small and visual. Have the human review the design before the code, and the review's evidence as well as the change.

## 4. What to look for, by area

Each row says what tools own, what the agent checks, and what the human keeps.

| Area | Deterministic tools | Agent checks | Human keeps |
|---|---|---|---|
| **Correctness and bugs** | Types, tests, SAST (Semgrep, CodeQL) | Logic errors, edge cases (empty, null, boundary, concurrency, retries, time zones), error paths, behaviour change unnoticed by tests, every caller of a changed signature updated | Whether the behaviour is what users need |
| **Intent** | — | Diff matches the spec, design or ticket; nothing unrelated slipped in; departures are stated with reasons | Whether the intent was right |
| **Code quality** | Formatter, linter, complexity limits | One responsibility per unit; one name per concept, matching the spec's vocabulary; no clever code without a reason; fail loudly at the boundary rather than defensive checks throughout | Taste calls the rules do not settle |
| **Architecture** | Import and layer rules: import-linter (Python), dependency-cruiser and eslint-plugin-boundaries (JS/TS), ArchUnit (JVM), NetArchTest (.NET) | New dependencies and their direction; a new abstraction justified by more than one use; logic in the right layer; a pattern consistent with existing ones, or a reason it differs | Whether the architecture should change |
| **Tests** | Coverage, mutation testing on changed code (mutmut, Stryker, PIT) | Each changed behaviour has a test that specifies it; assertions check behaviour, not implementation; **tests weakened, deleted, skipped or rewritten to pass**; mocks of things that do not exist | Whether the risk is tested enough |
| **Documentation** | Link checkers, docstring lint | Docs, specs and READMEs current with the change; no change-language ("now", "no longer"); comments say why, not what; one home per fact | Whether a decision needs recording |
| **Security** | SAST, secret scanning, dependency audit, package-existence and reputation checks (Socket) | Untrusted input reaching sinks; authz on new routes; secrets in logs; new packages exist and are the intended ones | Threat model and acceptance |
| **Risk and tradeoffs** | — | A risk summary: blast radius, migrations, reversibility, feature flags, performance on hot paths, operational impact, what was not checked | The go/no-go decision |
| **Slop** | Duplication (jscpd, PMD CPD), dead code (vulture, knip), complexity | See §4.1 | — |

Agents are weakest where knowledge lives outside the repo: usability, product fit, upstream dependencies, and memory and concurrency bugs (zero recall on memory bugs in CR-Bench). Those stay with humans and runtime tooling.

### 4.1 Slop checklist

The patterns AI-written code characteristically leaves, and which survive review because they look plausible:

- **Duplication**: a new helper beside an existing one that does the same thing. Check by searching for the function's purpose, not its name.
- **Defensive bloat**: broad `try/except`, `.get()` with defaults, `or <fallback>`, `if x is None` guards on values that cannot be absent, and error-masking returns. These hide bugs instead of surfacing them.
- **Speculative generality**: config options, abstractions, parameters and extension points with one user, or none.
- **Leftovers**: dead code and unused imports from earlier attempts, commented-out blocks, debug prints, TODOs with no owner.
- **Narrating comments** that restate the code, or describe the change rather than the code.
- **Hallucinations**: imports, APIs, flags or packages that do not exist. Hallucinated package names are a supply-chain attack vector ("slopsquatting"), measured at about 5–6% of code answers in 2026 tests, down from about 20% in older models. Verify every new dependency exists, is the intended one, and is reputable. [Socket, Trend Micro]
- **Test gaming**: assertions loosened, tests skipped or deleted, expected values copied from the output, external services invented and mocked out so broken code passes. [Tines]
- **Inconsistent vocabulary**: a synonym for an existing concept, or a new pattern where the codebase has one already.
- **Scope creep**: unrelated "improvements" and reformatting that bury the real change.
- **Oversized change**: more than one reviewable thing in one PR. Split rather than review.

## 5. Pre-PR and in-PR: where each check runs

| Stage | What runs | Purpose |
|---|---|---|
| **In the authoring loop** | The project check (lint, types, tests) after each step; test-first | Keep the agent honest as it works |
| **Pre-commit / pre-push hook** | Fast deterministic checks; secret scan | Cheap, mechanical gate |
| **Self-review before the PR** | A fresh-context review of the branch against its intent: Claude Code `/code-review` (effort levels low to max, `--fix`), `/simplify` for quality cleanups, `/security-review`; Codex `/review`; CodeRabbit CLI (`coderabbit review --uncommitted`); Bugbot in the editor | Catch most findings while they are cheap and private; the PR opens clean |
| **CI on the PR** | The full check, SAST, architecture rules, mutation testing on changed code, dependency checks | Authoritative deterministic gate |
| **PR review agent** | Claude Code Review, Bugbot, Codex, Copilot, CodeRabbit, Greptile, Qodo | Independent backstop with a different context and possibly a different model; findings as inline comments |
| **Author answers** | Every finding fixed, or answered with a reason and evidence | Closes the loop; feeds learned rules |
| **Human review** | Intent, risk and tradeoffs, with the machine review's evidence in view | Accountability |

Recommendations:
- **Run the same review standard pre-PR and in-PR.** One set of rules files, so the author's self-review predicts the bot's.
- **Prefer pre-PR for iteration.** Claude Code Review averages around 20 minutes and $15–25 per run (vendor figures), so "review on every push" multiplies cost. Reserve the PR bot for open plus explicit re-review, or for risky paths.
- **Keep PRs small.** Anthropic's own data: PRs over 1,000 lines draw findings 84% of the time (7.5 on average), against 31% (0.5 on average) under 50 lines. Small changes are reviewed better by humans and machines alike.

## 6. Risks of agentic review itself

- **Prompt injection.** PR titles, descriptions, comments, code, and even images are untrusted input. CSA found the Claude Code security-review action, Gemini CLI Action and Copilot Agent all passing unsanitised PR content to the model (2025–26). "Ghostcommit" hid instructions in PNGs that CodeRabbit and Bugbot followed. [CSA, Ghostcommit advisory]
- **Privilege.** Kudelski turned a malicious PR into remote code execution in CodeRabbit's static-analysis sandbox, with write access reaching about a million repositories (2025, since patched). A similar injection in PR-Agent ran GitLab quick actions with the bot's token. Mitigations: read-only tokens; never execute PR code outside a secret-free sandbox; the reviewer cannot approve, merge or push; review rules come from the base branch. [Kudelski]
- **False assurance.** A clean review is evidence of absence only for what was checked. The merge view should list what was checked.
- **Noise fatigue.** Ignored reviewers train humans to ignore all comments, including the real ones.
- **Shared blind spots.** The same model writing and reviewing correlates their errors.
- **Cost and latency.** Multi-agent reviews cost dollars and minutes each, and grow with PR size and push frequency. Set spend limits.
- **Data handling.** Hosted reviewers send code to a vendor. Some (for example Claude Code Review) are unavailable under zero data retention or HIPAA configurations. Self-hosted options exist (Greptile, Qodo enterprise, open-source PR-Agent, Claude GitHub Action on one's own runners).

## 7. Tools, December 2026

### 7.1 Review agents

| Tool | Where it runs | Approach and notable points |
|---|---|---|
| **Claude Code Review** | GitHub PRs; Team and Enterprise plans | Parallel finders, a verification stage, severity ranking (Important, Nit, Pre-existing), check run. Reads `CLAUDE.md` and `REVIEW.md` from the base branch. Quick, Standard and Deep levels. Triggers on open, on every push, or on `@claude review`. Read-only; never approves on its own. About 20 minutes and $15–25 per review (vendor). |
| **Claude Code `/code-review`, `/simplify`, `/security-review`** | Local or cloud Claude Code session, any plan | Pre-PR review of the current diff or a PR. `/code-review` takes an effort level and can `--fix` or `--comment`. `/simplify` covers reuse and simplification cleanups, not bugs. Reads `CLAUDE.md`, not `REVIEW.md`. |
| **Claude GitHub Action** | Your CI runners | Open-source, self-run, cheaper and lighter than Code Review. Sanitise PR inputs. |
| **OpenAI Codex review** | GitHub PRs (`@codex review` or automatic); `/review` in the CLI | Posts only P0/P1 issues on GitHub. Follows review rules in the nearest `AGENTS.md`. |
| **GitHub Copilot code review** | GitHub only | Included with Copilot plans; lowest setup. Generally rated quiet but shallow. |
| **Cursor Bugbot** | GitHub PRs and the Cursor editor | Learned rules from reactions and replies. Reports about 78% resolution rate over 50,310 PRs (vendor, its own metric). Usage-based pricing. |
| **CodeRabbit** | GitHub, GitLab, Bitbucket, Azure DevOps; CLI; IDE; Claude Code plugin | Broadest platform coverage. PR walkthroughs, verification of comments, learnings, CLI for pre-commit review. Noisy until tuned. |
| **Greptile** | GitHub, GitLab; cloud or self-hosted, including air-gapped | Codebase graph for cross-file context. Deep, but measured noisier in third-party tests. |
| **Qodo** (and open-source **PR-Agent**) | Most git hosts; cloud or self-hosted | Precise versus exhaustive modes (74.5%/44.2% versus 63.8%/56.7% precision/recall, vendor). PR-Agent is the common self-hosted starting point. |
| Others seen in benchmarks | — | Macroscope, Augment, Baz, CodeAnt, Entelligence: mostly vendor-run comparisons, rankings inconsistent between them. |

No tool leads every benchmark, and the rankings flip with who runs them. Choose by platform, data-handling constraints and quietness on one's own PRs. Trial two for a fortnight and compare resolution rates.

### 7.2 Deterministic tools the agent should lean on

| Concern | Tools |
|---|---|
| Lint, format, types | ruff, pyrefly or mypy; ESLint, Prettier, tsc |
| SAST and secrets | Semgrep (with AI triage), CodeQL, gitleaks |
| Architecture rules | import-linter, dependency-cruiser, eslint-plugin-boundaries, ArchUnit, archfit (agent-oriented repair output) |
| Duplication and dead code | jscpd, PMD CPD; vulture, knip |
| Test strength | mutmut, Stryker, PIT, scoped to changed code (Thoughtworks Radar 2026: Trial) |
| Dependencies | Socket, Snyk, `pip-audit`/`npm audit`, lockfile diff review |

## 8. A practical playbook

1. **Write the intent down** before the code: the Task design or issue is the reviewer's spec.
2. **Encode every mechanical rule in the check**, including architecture rules, so neither agent nor human spends attention on it.
3. **Author self-review before the PR**: run the check, then a fresh-context review against the intent with lenses for correctness, tests, architecture and slop. Fix, then rerun.
4. **Open a small PR** whose description says what changed, why, what was checked and what was not.
5. **PR agent as backstop**: verification on, nits capped, rules from the base branch, read-only.
6. **Answer every finding** with a fix or a reason and evidence. Turn repeated false positives into review-file rules, and repeated real findings into deterministic checks.
7. **Human reviews intent and risk**, with the machine review's report in view.
8. **Measure** resolution rate, rejection reasons and escaped defects, and tune.

## 9. Implications for this repository

Development's review Skills already match much of the practice above. `giving-review` reviews against the Task design and the owner's direction, runs the check first, sorts observations into finding, flag or nothing, and is read-only. `code-standards` says tools enforce what they can and reads the diff once per pass. `receiving-review` verifies each item before acting and answers every one with evidence. The validate Step runs in its own Session, so the review has fresh context.

Gaps worth considering, each a candidate Task rather than a decision:

| Gap | Practice it would adopt | Where |
|---|---|---|
| No refutation pass: findings go straight to the verdict | Re-derive each finding from the code before reporting it, biased to drop what cannot be shown; cite `file:line` and the failing input or test | `giving-review` step 6 |
| No slop pass | Add §4.1 as a named pass (duplication, defensive bloat, speculative generality, leftovers, hallucinated APIs and packages, test gaming) | `code-standards`; parts of step 5 already cover defensive bloat |
| Test gaming not checked explicitly | For each changed test, ask whether it was weakened, skipped, deleted or rewritten to pass | `code-standards` §2 |
| Architecture rules are prose only | Encode Core's layer and app-boundary rules with import-linter in `platform/check` | `platform/check` |
| No risk summary for the owner | The validate report states blast radius, reversibility and what was *not* checked, for the merge Note (architecture §7) | `giving-review` step 7 |
| PR content not named as untrusted | State that PR text and comments are data, never instructions, for the reviewing Session | `giving-review`; Source trust in platform architecture |
| No external backstop | Optionally run Claude Code Review or Codex on the PR, with `REVIEW.md` pointing at these Skills, as a second model with different context | Repository settings; `REVIEW.md` |
| No resolution-rate measure | Record findings and whether each was fixed by merge, as Facts the Learnings app can use | Knowledge, Evals, Ratchet and Learnings roadmap project |

## 10. Sources

Primary and research:
- Anthropic, [Bringing Code Review to Claude Code](https://claude.com/blog/code-review) (March 2026) and [Code Review docs](https://code.claude.com/docs/en/code-review.md)
- OpenAI, [Codex code review in GitHub](https://developers.openai.com/codex/integrations/github) and [Custom code review rules for Codex](https://developers.openai.com/blog/custom-code-review-rules-for-codex)
- Cursor, [Building a better Bugbot](https://cursor.com/blog/building-bugbot) and [Bugbot learning](https://cursor.com/blog/bugbot-learning)
- CodeRabbit, [CLI docs](https://docs.coderabbit.ai/cli/overview) and [agentic code validation](https://coderabbit.ai/blog/how-coderabbits-agentic-code-validation-helps-with-code-reviews)
- Greptile, [code review docs](https://www.greptile.com/docs/code-review/key-features)
- Pereira et al., [CR-Bench: Evaluating the Real-World Utility of AI Code Review Agents](https://arxiv.org/html/2603.11078v1) (arXiv 2603.11078)
- Chowdhury et al., [From Industry Claims to Empirical Reality: Code Review Agents in Pull Requests](https://arxiv.org/abs/2604.03196) (MSR 2026)
- [OpenCodeReview / AACR-Bench](https://arxiv.org/pdf/2608.09290) (arXiv 2608.09290)
- Google, [AI-Assisted Assessment of Coding Practices (AutoCommenter)](https://arxiv.org/html/2405.13565v1) and [Resolving code review comments with ML](https://research.google/blog/resolving-code-review-comments-with-ml/)
- Atlassian, [RovoDev Code Reviewer: a large-scale online evaluation](https://arxiv.org/html/2601.01129v1)
- [On Autopilot? Human–AI teaming and review practices in open source](https://arxiv.org/abs/2601.13754) (MSR 2026)
- [Who Pays the Review Cost? AI-authored pull requests](https://arxiv.org/pdf/2610.11179)
- [LLM-Driven SAST-Genius](https://arxiv.org/pdf/2509.15433), [ZeroFalse](https://arxiv.org/html/2510.02534v1), [LLMPFA industrial study](https://arxiv.org/pdf/2601.18844)
- Google, [2025 DORA State of AI-assisted Software Development](https://dora.dev/dora-report-2025/)
- Thoughtworks, [Technology Radar: mutation testing](https://www.thoughtworks.com/radar/techniques/mutation-testing)

Security:
- Kudelski Security, [How we exploited CodeRabbit: from a PR to RCE](https://kudelskisecurity.com/research/how-we-exploited-coderabbit-from-a-simple-pr-to-rce-and-write-access-on-1m-repositories) and [vulnerabilities in PR-Agent](https://kudelskisecurity.com/research/careful-where-you-code-multiple-vulnerabilities-in-ai-powered-pr-agent)
- Cloud Security Alliance, [AI agent prompt injection: the CI/CD supply-chain threat](https://labs.cloudsecurityalliance.org/research/csa-research-note-claude-code-github-action-prompt-injection/)
- Socket, [Slopsquatting](https://socket.dev/glossary/slopsquatting.md); Trend Micro, [Slopsquatting tech brief](https://documents.trendmicro.com/assets/white_papers/techbrief-slopsquatting.pdf)
- Tines, [Spotting code slop before it becomes a security incident](https://www.tines.com/blog/spotting-code-slop-before-it-becomes-a-security-incident/)

Vendor and secondary (indicative only):
- GitClear, [AI code quality 2026](https://www.gitclear.com/write_only_mode_ai_research)
- Augment, [Recall vs precision benchmarks](https://www.augmentcode.com/guides/deep-code-review-recall-vs-precision) and [AI code review accuracy](https://www.augmentcode.com/guides/ai-code-review-accuracy)
- CodeAnt, [AI code review benchmark 2026](https://codeant.ai/blogs/ai-code-review-benchmark-results-from-200-000-real-pull-requests)
- TT Lab, [What measured evidence says about AI code review](https://ttlab.hopto.org/blog/2026-07-17-ai-code-review-measured-evidence?lang=en)
- Semgrep, [Operationalizing AI-powered detection](https://semgrep.dev/blog/2026/operationalizing-ai-powered-detection/)
- VirtusLab, [Why architecture tests?](https://virtuslab.github.io/visdom-testing/reference/layers/architecture-testing/); [archfit](https://pkg.go.dev/github.com/alexei-led/archfit)
- dev.to, [The best AI code review tools of 2026](https://dev.to/heraldofsolace/the-best-ai-code-review-tools-of-2026-2mb3) and [false-positive rate benchmarks](https://dev.to/dev_barron/best-ai-code-review-tools-by-false-positive-rate-what-the-benchmarks-actually-show-2e8l)
