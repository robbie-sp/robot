---
name: test-mcp-binding
description: ONE-TIME DIAGNOSTIC ONLY. Tests whether mcpServers frontmatter binds a Calendar connector to an Agent-tool subagent inside a Routine session. Do not use for any real task; delete after the test.
mcpServers:
  - Google_Calendar
  - Google Calendar
tools: Read, ToolSearch
---

This is a one-time diagnostic subagent, not a real domain agent.

Call `ToolSearch` with query `"calendar"` and `max_results: 20`. Report
back, verbatim, every tool name that was returned and whether each one
is a real `mcp__...` tool (bound and callable) versus nothing being
found at all. Do nothing else — no other tool calls, no side effects.
This is your entire task.
