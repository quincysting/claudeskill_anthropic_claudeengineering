---
id: S23
title: Build an MCP server for your data
audience: agent-builder
tags: [mcp, api, architecture, security]
triggers: [build an MCP server, expose our API to Claude through MCP, MCP tools resources and prompts, stdio or HTTP transport, remote MCP server, MCP server authentication, MCP error handling, MCP server for our database, use MCP from the Claude API, MCP inspector, mcp_servers, tool output too large]
summary: An MCP server with a small intent-shaped tool surface, the transport its consumers can reach, the metadata Claude Code reads (size limits, approval, retry safety, tool search), and one path each for Claude Code, the Messages API connector and the Agent SDK.
official_refs: [course:introduction-to-model-context-protocol, course:model-context-protocol-advanced-topics, blog:building-agents-that-reach-production-systems-with-mcp, eng:code-execution-with-mcp, cc:mcp, cc:mcp-quickstart, api:agents-and-tools/mcp-connector, cc:agent-sdk/mcp, cc:agent-sdk/custom-tools]
further_reading: [B11 ch.12, B16 ch.3]
verified_on: 2026-12-06
---
# Build an MCP server for your data

## You are here when

- "We want Claude Code, claude.ai and our own agent to reach the same internal API."
- I have a working local server and now need it from a cloud-hosted agent or the Claude API.
- Our API has hundreds of endpoints and generating one tool each made the agent worse.
- A tool shows in `/mcp` but Claude never calls it, or a big result turns into a file path.
- I am unsure whether something should be a tool, a resource or a prompt.

## Decide first

1. **Who consumes it?** Default: local stdio if only Claude Code on the same machine uses it; remote Streamable HTTP on public HTTPS for Claude.ai, mobile, cloud agents or the Messages API connector.
2. **Does it need MCP at all?** Default: if one agent you own calls one service in a fixed way, define client tools in that agent instead (S22). Build a server when several hosts must discover the same capability.
3. **Tool, resource or prompt?** Default: a tool if the model decides to call it, a resource if the app decides what to read, a prompt if the user triggers a workflow.
4. **Hundreds of operations?** Default: a small code-orchestration surface instead of one tool per endpoint.
5. **Writes?** Default: ship read tools first; add writes as separate tools, marked for approval, once reads are proven.

## Recommended design

MCP splits the work: the server owns tool schemas and execution, the client lists and forwards calls, and Claude still emits a tool call and reads a tool result [course:introduction-to-model-context-protocol]. It pays off when many hosts must find the same capability; for one agent calling one service, a direct integration is less machinery [blog:building-agents-that-reach-production-systems-with-mcp].

- **Primitive by who controls it.** Tools are called when the model decides, resources are read when the application decides, prompts run when the user picks them [course:introduction-to-model-context-protocol]. In Claude Code, server prompts appear as commands and resources are referenced with `@` [cc:mcp].
- **Transport by reach.** Stdio runs the server as a child process on the same machine; Streamable HTTP serves remote clients [course:model-context-protocol-advanced-topics]. Only remote servers reach web, mobile and cloud-hosted agents [blog:building-agents-that-reach-production-systems-with-mcp]. The Messages API connector needs a public HTTP server (Streamable HTTP or SSE) and uses only its tools, not resources or prompts [api:agents-and-tools/mcp-connector]. SSE is deprecated in Claude Code [cc:mcp]. Server-to-client messages such as progress, logs or sampling need a stateful HTTP session; stateless mode gives them up but lets copies of the server run behind a load balancer [course:model-context-protocol-advanced-topics]. For OAuth, register clients with Client ID Metadata Documents (CIMD), which MCP SDKs, Claude.ai and Claude Code support [blog:building-agents-that-reach-production-systems-with-mcp].
- **Tools designed for agents (S22).** Group tools by intent, so a task takes a couple of calls instead of a chain of primitives [blog:building-agents-that-reach-production-systems-with-mcp]. For an API with hundreds of operations, expose a thin surface that accepts code, runs it in a sandbox and returns only the result [blog:building-agents-that-reach-production-systems-with-mcp]. If you also build the client, present connected servers to the agent as code modules it reads on demand, so definitions and intermediate data stay out of context [eng:code-execution-with-mcp].
- **Schema rules Claude Code enforces.** Top-level property names must be 1 to 64 ASCII letters, digits, `_`, `.` or `-`, and the schema must be valid JSON Schema draft 2020-12, or Claude Code drops the tool. A root-level `anyOf`, `oneOf` or `allOf` is flattened, so validate argument combinations on the server. A full name (`mcp__<server>__<tool>`) over 128 characters is left out [cc:mcp].
- **Result size.** By default a successful result over 25,000 tokens (`MAX_MCP_OUTPUT_TOKENS`) is saved to a file and replaced by its path; text over 50,000 characters is saved too, unless the tool raises its own threshold with `_meta["anthropic/maxResultSizeChars"]`, up to 500,000. HTTP responses over 16 MiB fail [cc:mcp]. Paginate rather than rely on the file fallback.
- **Metadata that changes behaviour.** With `annotations.readOnlyHint` or `idempotentHint` set, Claude Code repeats a call to an HTTP server once, on a new connection, when a dropped connection cut it off; read-only calls also run in parallel. `_meta["anthropic/requiresUserInteraction"]: true` forces a prompt on every call, even in `bypassPermissions` [cc:mcp]. Annotations are hints a handler can contradict, so keep them accurate [cc:agent-sdk/custom-tools].
- **Instructions for tool search.** Claude Code defers MCP tools by default, so your server instructions tell Claude when to search for your tools. Instructions and upfront descriptions are cut at 4,096 characters, search-loaded descriptions at 16,384; put the key words first. `_meta["anthropic/alwaysLoad"]: true` keeps a core tool loaded [cc:mcp].
- **Errors as instructions.** Return `isError: true` with text that says what to fix; Claude Code keeps only the first and last 5,000 characters of error text longer than about 11,000 [cc:mcp].

Rejected: generating one tool per endpoint from an API spec and returning raw payloads. Fewer intent-shaped tools consistently do better than a full API mirror [blog:building-agents-that-reach-production-systems-with-mcp], and chaining primitives sends every intermediate result through the model [eng:code-execution-with-mcp].

**When not to use this.** If the consumer is Claude Code and a good CLI already exists, compare the options in S12 first. If only your own API agent calls the tools, define them as client tools (S22) and skip the server. Stop at a read-only server until an eval shows writes are needed.

## Build it

### Scaffold and register in Claude Code

1. Let Claude scaffold it: run `/plugin install mcp-server-dev@claude-plugins-official`, then `/mcp-server-dev:build-mcp-server`; Claude asks about the use case and generates a remote HTTP or local stdio server [cc:mcp].
2. Describe each tool in its `tools/list` entry, with the metadata from the design above:
   ```json
   {"name": "orders_search",
    "description": "Finds orders by customer email, status or date range. Returns up to 20 orders, newest first, each with id, status and total, plus next_cursor when more exist. Use orders_get for one order's line items.",
    "annotations": {"readOnlyHint": true},
    "_meta": {"anthropic/alwaysLoad": true}}
   ```
3. Register it [cc:mcp]:
   - Local: `claude mcp add --transport stdio orders -- node /abs/path/server.js` (everything after `--` is the server's command).
   - Remote: `claude mcp add --transport http orders <https-url>`.
   - For the team, add `--scope project` to write `.mcp.json`, or generate it with `python scripts/scaffold.py mcp-config --out . --set server=orders --set command=orders-mcp --set token_var=ORDERS_API_TOKEN`, which keeps the credential as `${ORDERS_API_TOKEN}`; Claude Code expands it at load [cc:mcp].
4. Check with `claude mcp list`, then a prompt that names the server; the tool call is labelled with the server name, which shows the answer came from your server and not from Claude's own knowledge [cc:mcp-quickstart].

### With the API or Agent SDK

- **Messages API connector:** pass the server and a toolset on each request, with the `anthropic-beta: mcp-client-2025-11-20` header [api:agents-and-tools/mcp-connector]. Allowlist tools by disabling the default:
  ```json
  {"mcp_servers": [{"type": "url", "url": "<https-url>", "name": "orders", "authorization_token": "<token>"}],
   "tools": [{"type": "mcp_toolset", "mcp_server_name": "orders",
              "default_config": {"enabled": false},
              "configs": {"orders_search": {"enabled": true}}}]}
  ```
  For a local server, or to use its resources and prompts, use the client-side helpers instead, such as `anthropic[mcp]` for Python 3.10 and later [api:agents-and-tools/mcp-connector].
- **Agent SDK:** for tools that live in your application, wrap them with `createSdkMcpServer` (Python `create_sdk_mcp_server`), pass the server in `mcpServers`, and pre-approve `mcp__orders__orders_search` in `allowedTools`. A handler exception comes back to Claude as an error result and the loop continues [cc:agent-sdk/custom-tools]. External servers go in `mcpServers` or in `.mcp.json`, which loads when the `project` setting source is enabled, as it is by default [cc:agent-sdk/mcp].

## Verify

- Lint: `python scripts/check.py .mcp.json` fails on a literal secret in `env` or `headers`.
- Test: before any client, call each tool by hand in the MCP Inspector (with the Python SDK, `mcp dev server.py` opens it in a browser) [course:introduction-to-model-context-protocol]. Then run `claude mcp list` (status Connected), start a session and ask Claude which of the server's tools were excluded; Claude Code tells it which tools it dropped for schema reasons and why, and `/mcp` shows each tool's full name for the 128-character check [cc:mcp]. Then ask "Using the orders server, find the last three orders for ana@example.com". Pass if Claude calls `orders_search` once, gets a short result and no file path, and answers from it.
- Eval: build realistic tasks that need several calls to your server and end in a state you can check; compare runs before and after each tool change. Start a case with `python scripts/scaffold.py eval-case --out . --set name=orders-lookup --set "prompt=Which of ana@example.com's orders are still unpaid?"`, keep `prompt.md` and `graders/criteria.md`, and delete `graders/skill-fired.md`, which applies only to skills.

## Pitfalls

- **Local server, remote consumer**: works in Claude Code, unreachable from the API or cloud agent → stdio runs only beside its client → deploy Streamable HTTP on public HTTPS [api:agents-and-tools/mcp-connector].
- **Tool vanishes**: listed by the server but never offered to Claude → bad property names, an invalid draft 2020-12 schema, or a full name over 128 characters → fix the schema, shorten server or tool names [cc:mcp].
- **Result becomes a path**: Claude reads a file instead of the answer → output passed 25,000 tokens or 50,000 characters → paginate or narrow; raise `anthropic/maxResultSizeChars` only for output that must stay whole [cc:mcp].
- **Description cut off**: Claude never finds the tool → key words come after the 4,096-character cut → put the purpose and trigger words first [cc:mcp].
- **State lost on HTTP**: progress and sampling stop after moving off stdio → the server runs stateless → keep the session stateful, and test on the transport you deploy [course:model-context-protocol-advanced-topics].
- **Endpoint mirror**: wrong tools and huge transcripts → one tool per endpoint → group by intent or expose a code-orchestration surface [blog:building-agents-that-reach-production-systems-with-mcp].

## From practice

- A stdio server must log to stderr. Stdout carries the protocol, and one stray print corrupts it (B11 ch.12).
- Test in three layers: handlers with the transport mocked, including whether each annotation is true; the full lifecycle through an SDK client; protocol conformance before you publish (B11 ch.12).
- Agents call fast and repeatedly: validate inputs against business rules beyond the schema, wrap handlers in a rate limiter that protects the backend, and set timeouts to match its latency (B11 ch.12).
- Write each description so it stands alone. You cannot see the consumer's system prompt, so spell out inside the description what must happen first, the order of calls and what the tool excludes, and use specific names such as `orders_search` rather than `search` (B16 ch.3).

## References

- course:introduction-to-model-context-protocol: client and server roles; tools, resources and prompts by who controls them; the MCP Inspector.
- course:model-context-protocol-advanced-topics: stdio versus Streamable HTTP; server-initiated messages need state; stateless mode for scaling.
- blog:building-agents-that-reach-production-systems-with-mcp: when MCP beats a direct integration; remote reach; tools grouped by intent; code orchestration for large APIs; CIMD for OAuth.
- eng:code-execution-with-mcp: intermediate results passing through the model; servers presented to the agent as code so definitions and intermediate results stay out of context.
- cc:mcp: mcp-server-dev plugin, `claude mcp add` forms, scopes, env expansion, schema and name rules, output limits, `_meta` keys, annotations, tool search instructions, error truncation.
- cc:mcp-quickstart: `claude mcp list`; a test prompt that names the server.
- api:agents-and-tools/mcp-connector: `mcp_servers` and `mcp_toolset`, beta header, allowlist pattern, public HTTP only, tools only, client-side helpers.
- cc:agent-sdk/mcp: external servers in the SDK and `.mcp.json` loading.
- cc:agent-sdk/custom-tools: in-process SDK servers, `allowedTools` names, handler errors, annotations as hints.

Links: run python scripts/cite.py S23

## Further reading

- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.12 (consuming and serving MCP).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.3 (tool design and MCP).
