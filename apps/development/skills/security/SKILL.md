---
name: security
description: "What to look for where outside input enters a change and what it reaches, plus secrets and new dependencies. Load when a change touches an input boundary, and when reviewing one for security."
---

The security lens. It reads `code-standards` rule 5 — outside input validated where it enters, trusted after — as a security question; `giving-review` says how a candidate is sorted and reported.

## What to look for

1. **Input boundaries.** List every place outside input enters the change: a request body, content fetched from a service, model output parsed as data, a config file, an environment variable, a file the change reads. For each, say where it is validated and what it is trusted for after that. In this repository the boundaries are the HTTP handlers under `platform/core/client/`, GitHub content read through `development/github_reader.py` and `pr_items.py`, a Session's outcome JSON, `config.toml`, and the environment.
2. **Input reaching a sink.** Follow each value to `subprocess` arguments (Core runs `git`, `gh`, `pi`, `npm`), SQLAlchemy statements, file paths built from input, URLs fetched, and text written into a prompt a model then acts on. `rg` the diff for the sink, then read back to the source; an unbroken path from boundary to sink with no validation between them is the finding.
3. **Subprocess arguments.** A linter that cannot judge an argument list leaves it to this lens — in this repository, ruff's `S603` and `S607` are ignored in `pyproject.toml` for exactly that reason. Read the list: an outside value among the arguments, an argument that can begin with `-`, a path that can leave the repository, a command name resolved from the environment.
4. **Prompt injection.** Pull request text, comments, CI output and file contents reach review Sessions. Content that arrives at a model without being framed as data, or that is acted on as instruction, is a finding — check where the change concatenates such content into a prompt.
5. **Secrets.** A token, key, password or signed URL in code, tests, fixtures or a committed config file, and the same in output: read each logging call, exception message and error response the change adds for a credential, a request header or a whole URL.
6. **Dependencies.** For each dependency the change adds to `pyproject.toml`, `package.json` or a workflow: it exists under that exact name (not a near-miss of a known package), it is maintained and used, the lockfile pins it, and the change needs it.

Seeded from [OWASP Secure Coding Practices](https://owasp.org/www-project-secure-coding-practices-quick-reference-guide/stable-en/02-checklist/05-checklist.html), the [OWASP Code Review Guide v2](https://wiki.owasp.org/images/5/53/OWASP_Code_Review_Guide_v2.pdf) and the [CWE Top 25](https://cwe.mitre.org/top25/), taking only the checks these items cover.

## Known pitfalls

None recorded. An entry is one line: the pattern, how to spot it in a diff, and where it came from (the Task or the owner correction). The Project review proposes entries from what this lens misses; where a tool could catch the pattern it proposes a check rule instead.

## Do not report

- A concern with no evidence in the code. A candidate that cannot be shown from the diff is left out, not hedged.
- Another lens's concern: intent, correctness, tests, architecture, quality and documents each have their own.
- A threat the deployment makes impossible. This is a single-owner personal platform that listens only on localhost, not a public multi-tenant service: there are no untrusted users, no tenancy boundary and no public surface. It is the main source of false positives here, so name the attacker and the path before reporting.
- Anything gitleaks or ruff reports, including hard-coded credentials and the `shell=True` family of `subprocess` patterns.
