---
name: scouting
description: How to hand code searches to scout subagents, which search on a small, cheap model and report paths and lines. Load before searching a repository to find where something is or how it connects.
---

A scout does the searching, so that files you only pass through stay out of your context. This Skill is your authorisation to delegate to `scout`, and to no other agent.

**Send a scout** when you do not yet know which file holds the answer: where something is handled, who calls it, how a feature connects, whether something like it already exists.

**Search yourself** when you already know the file or the exact name and one `read` or `grep` answers it. Without a `subagent` tool, search yourself.

1. **Write one question per scout.** It sees only your task text, so give the names and paths you have and say what to bring back. A question about where to change something asks for the code, and for the tests and test helpers that cover or constrain it.
2. **Call it** with `subagent`: `agent: "scout"`, `task`, `async: false`. Give no `cwd` and no `model`.
3. **Send independent questions together**, in one call, since a second call in the same turn is refused: `workflow: "parallel"`, `async: false`, and in `args.tasks` one `{agent: "scout", task}` per question.
4. **Check what you rely on.** A report is a pointer: read the cited lines before your design or plan states them as fact.
5. **If a scout fails**, search yourself.
