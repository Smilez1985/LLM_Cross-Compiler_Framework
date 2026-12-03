Version 3.4.0 · Last updated 2026-12-03

# Tool sets for MCP clients instead of a second server: research

[Deutsche Fassung](MCP_Tool_Sets_DE.md)

Research date: 2026-12-03. All sources were accessed on that date. They are listed at the end and cited as [n].
Facts come from the cited source. Text marked **[Inference]** is our own conclusion. Text marked **[Unconfirmed]**
could not be checked against a primary source.

The maintainer asked whether the module wizard should get an MCP server of its own, since the framework's 40 listed
tools are full: that server would offer only what the wizard needs, and, if a client takes at most 40 tools across all
its servers, the framework would unplug the one server and plug in the other when the wizard starts and ends. The
maintainer asked for research first; the decision is in section 6.

## 1. Where the 40 comes from, and the clients' limits today

- **Cursor.** The figure goes back to Cursor's 2025 documentation, quoted on its forum: "Cursor will only send the first
  40 tools to the Agent"; a forum user in March 2025 reported "an effective limit of 40 tools that can be enabled in
  total across all MCP servers" [1]. **[Unconfirmed]** Whether the limit still holds: Cursor's MCP documentation
  address answered with a permanent redirect to another host and product name (docs.grok.com) and was not read; a
  secondary source of November 2026 says the current page "gives no number" and that Cursor now loads tool details on
  demand ("dynamic context discovery", January 2026) [1]. Many 2026 guides repeat the 40 without a primary source.
- **VS Code (Copilot).** "Cannot have more than 128 tools per request" in the Local harness, with the experimental
  setting `github.copilot.chat.virtualTools.threshold` that groups tools "for on-demand discovery"; the Local harness
  is deprecated and is to be removed in February 2027; no such limit is named for the Copilot harness [2].
- **Claude Code.** "Claude Code doesn't impose a fixed per-server tool cap; the practical limit is your context window
  budget"; tool search defers tool definitions "until Claude needs them" [3].
- The framework keeps `MAX_LISTED_TOOLS = 40` with the comment "some clients cap the number of tools (Cursor: 40)" and
  warns in `get_status` when more than 40 tools are listed for a client.

**[Inference]** The 40 is a limit of one client (Cursor), counted over all its servers together. A second server of the
framework would not raise it in Cursor; it would only help if the first server were turned off at the same time.

## 2. Can the framework plug servers in and out at a client?

- Which servers a client uses is that client's own configuration (Cursor's `mcp.json`, Claude Code's `/mcp` and its
  settings, VS Code's MCP configuration) [2][3]. No source describes a protocol message with which a server asks a
  client to connect or disconnect another server.
- **[Inference]** Plugging servers in and out automatically would mean the framework rewrites the clients'
  configuration files; most clients read them at start, so the change would take effect only after a restart, and the
  framework would write into another program's files. That is the opposite of how the framework treats other programs
  so far.

## 3. The protocol's own way: a changing tool list in one server

- A server with tools declares the `tools` capability with `listChanged`; "`listChanged` indicates whether the server
  will emit notifications when the list of available tools changes" [4].
- Revision 2026-07-28: "When the list of available tools changes, servers that declared the `listChanged` capability
  SHOULD send a notification to clients that have opened a `subscriptions/listen` stream with `toolsListChanged: true`"
  [4]; the HTTP GET endpoint and `resources/subscribe` are replaced by `subscriptions/listen`, and protocol-level
  sessions and the `Mcp-Session-Id` header are removed [5].
- What the list may depend on: `tools/list` returns "the set of tools currently available to the requesting client";
  it "MUST NOT vary per-connection or as a side effect of other requests on the connection" but "MAY vary by the
  authorization presented on the request — for example, returning only the tools the caller's granted scopes permit"
  [4]; "List endpoints (`tools/list`, `resources/list`, `prompts/list`) no longer vary per-connection" [5].
- **[Inference]** A tool set that changes because the person started the wizard in the framework is a change of the
  server's state, not of a connection, and a tool set per client token is a variation by authorization: both fit the
  revision. A tool set that changes because the AI called a tool on the same connection ("open the wizard, then you see
  the wizard tools") is a side effect of a request on the connection and does not fit.
- A server cannot always notify only one client: the Go SDK could only broadcast `list_changed` to every session until
  an issue of October 2026, closed in November 2026 [6]. **[Inference]** For the framework a broadcast is harmless:
  every client then fetches its own list again.

## 4. Do the clients act on `list_changed`?

| Client | What the sources say |
|---|---|
| Claude Code | Docs: in an interactive session "Claude Code fetches the updated list from that server"; with `-p` and in the Agent SDK only the tool list is refreshed; on the 2026-07-28 runtime over a stream it holds open, otherwise "reconnect the server from `/mcp`" [3]. An issue of May 2026 reported the notification ignored; it was closed as a duplicate of another issue whose state was not checked [7]. |
| Cursor | Forum, May 2026: "When an MCP server sends notifications/tools/list_changed mid-session, Cursor CLI ignores it"; no staff answer, no fix named [8]. A third-party tracker lists Cursor as not supported (version 0.47, its source link looks like a placeholder) [9]. |
| VS Code | Its MCP and tools pages do not mention `list_changed` [2]; the tracker lists it as supported, "Supports dynamic tool discovery at runtime" (verified by hand, July 2026) [9]. |
| Windsurf, Cline, opencode | Supported per the tracker, by automated checks of February 2026 only [9]. |
| Claude Desktop, Copilot CLI, Zed, Codex, Gemini CLI, JetBrains, Continue and others | Not listed or "unknown" in the tracker [9]. |

**[Inference]** Only Claude Code documents the behaviour itself. Cursor, the client the 40 comes from, does not act on
the notification according to the only sources found. A changing tool list would therefore have to work without it:
the set the client sees at its next start or reconnect.

## 5. What the framework has already

- The module wizard is not a group of tools: it is reached through the one tool `gui` with the actions
  `wizard_state`, `wizard_open`, `wizard_fill`, `wizard_next`, `wizard_back` and `wizard_docs`
  (`orchestrator/tools/tools_gui.py`), plus `create_target_module` and `get_target_capabilities`. It takes one to three
  of the 40 places.
- The listed set already depends on the caller: a tool a token's permissions deny, and every optional tool the person
  has not enabled, is not listed; `permissions(caller)` counts what is listed per token.
- The server already sends `ToolsListChanged` (`orchestrator/mcp_server.py`, `changes()`): when the tool permissions or
  the tokens change on disk, together with `PromptsListChanged` and `ResourcesListChanged`. The SDK in use is `mcp`
  2.3.0, which has `send_tool_list_changed` and the `subscriptions/listen` stream with `tools_list_changed`.

## 6. Options

1. **A second MCP server for the wizard (the question as asked).** Frees at most three places; in Cursor both servers
   count together; plugging in and out means rewriting client configuration. **[Inference]** Not recommended.
2. **Tool sets per client token, chosen by the person.** The person gives a client a named set (core, wizard, upstream,
   board, ...) in the tool permissions; each set is at most 40; the list changes by authorization, as the revision
   allows; the existing watcher sends `list_changed` when the choice changes, and a client without it sees the set at
   its next start. Works with every client.
3. **A set that follows the open window.** When the person opens the wizard (or another window with tools of its own),
   the server's set for the clients that opted in becomes that window's set, and `list_changed` goes out; when it
   closes, the core set returns. Fits the revision (a change of the server's state, not of a connection) and is
   automatic, as the maintainer wished, but only for clients that act on the notification (today documented only for
   Claude Code); for Cursor it would take effect at the next start at the earliest. **[Inference]** As an addition to
   option 2, never as the only way.

Option 2, optionally with 3, would also end the rule that every new function must become an optional tool once the 40
are full: a set has room of its own.

**Decided 2026-12-03** ([decision](../DESIGN.md#decision-round-137)): no second server; option 2 with option 3 as an
opt-in per caller; `MAX_LISTED_TOOLS = 40` stays only as the threshold of a warning for Cursor, and the catalogue may
grow beyond it. Cursor's own limit is accepted as Cursor's.

## 7. Open points

- Cursor's current documentation on the limit and on `list_changed` (the address redirects to another product; not
  read). A test with a real client would settle both.
- The state of the Claude Code issue the May 2026 report was closed in favour of [7].
- Whether VS Code's Copilot harness acts on `list_changed` (the tracker says yes, the docs say nothing).
- Which windows besides the wizard would get a set of their own.

## 8. Sources

1. eSEOspace, "Too Many MCP Tools Warning: How to Fix It (VS Code, Cursor, Claude Code)", November 2026 (secondary; quotes Cursor's 2025 docs and forum), https://eseospace.com/blog/fix-mcp-too-many-tools-warning/
2. Visual Studio Code Docs, "Add and use MCP servers", https://code.visualstudio.com/docs/copilot/chat/mcp-servers, and "Use tools with agents", https://code.visualstudio.com/docs/agents/run/tools
3. Claude Code Docs, "Connect Claude Code to tools via MCP", https://code.claude.com/docs/en/mcp
4. Model Context Protocol, Specification, "Tools", https://modelcontextprotocol.io/specification/latest/server/tools
5. Model Context Protocol, Specification 2026-07-28, "Key Changes", https://modelcontextprotocol.io/specification/2026-07-28/changelog
6. modelcontextprotocol/go-sdk, issue 1480, "list_changed can only be broadcast; a server cannot notify one session", https://github.com/modelcontextprotocol/go-sdk/issues/1480
7. anthropics/claude-code, issue 62058, "MCP: notifications/tools/list_changed not acted on mid-session", https://github.com/anthropics/claude-code/issues/62058
8. Cursor Community Forum, "MCP: notifications/tools/list_changed not acted on mid-session", May 2026, https://forum.cursor.com/t/mcp-notifications-tools-list-changed-not-acted-on-mid-session/161459
9. canimcp.dev, "list_changed notifications — MCP client support" (third-party tracker), https://canimcp.dev/feature/tools.listChanged/
