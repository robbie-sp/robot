# MCP binding diagnostic result

**Timestamp (UTC):** 2026-08-09T19:05:51Z

**Was the Agent tool call itself successful (yes/no):** Yes — the Agent tool call to `subagent_type: test-mcp-binding` completed without error and returned a response (agentId `a4dced7d623c384f8`, duration ~5.3s, 0 tool_uses).

**Did the subagent report any real Calendar `mcp__` tool as available (yes/no), and which name matched:** No. The subagent reported it did not even have a `ToolSearch` tool available to call, despite its own frontmatter declaring `tools: Read, ToolSearch`. It could not attempt the calendar lookup at all, so neither the `Google_Calendar` nor the `Google Calendar` name candidate was exercised or confirmed to bind.

**Raw subagent output (verbatim):**

> I attempted to run the requested diagnostic, but I do not have a `ToolSearch` tool available to me. The only tool bound and callable in my current toolset is `Read`. There is no `ToolSearch` function present in my tool list, so I cannot invoke it or discover any `calendar`-related tools through it.
>
> Summary of what happened:
> - Requested action: call `ToolSearch` with query `"calendar"`, `max_results: 20`.
> - Result: not possible — `ToolSearch` is not among the tools bound to this subagent (only `Read` is available).
> - No tool calls were made (other than confirming the absence of `ToolSearch` by inspecting my available function list), and no side effects occurred.
>
> No file paths are relevant to this diagnostic since no calendar-related tools or files were discovered or accessed.

**Conclusion:** In this Routine environment the Agent tool call itself succeeds, but the subagent's declared `tools: Read, ToolSearch` list did not actually grant it `ToolSearch`, so the `mcpServers:` frontmatter (`Google_Calendar` vs `Google Calendar`) was never even reachable for testing — the failure occurred one layer earlier than expected, at basic tool binding rather than at MCP-server-name resolution.
