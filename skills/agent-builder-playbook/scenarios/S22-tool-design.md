---
id: S22
title: Design tools an agent can use well
audience: agent-builder
tags: [api, mcp, prompting, evals]
triggers: [write tool descriptions, Claude picks the wrong tool, design tools for my agent, tool schema, too many tools, tool error messages, tool_choice, token-efficient tool responses, consolidate tools, build a tool for our API, wrap an API endpoint as a tool for my agent, a tool so my agent can look up records in our system, tool naming, input_examples]
summary: A small set of intent-shaped tools whose descriptions say when to use each and when not, strict schemas where inputs cause side effects, short high-signal responses, instructive errors, and tool search or programmatic calling only where tool count or result size demands it.
official_refs: [api:agents-and-tools/tool-use/define-tools, eng:writing-tools-for-agents, api:agents-and-tools/tool-use/how-tool-use-works, api:agents-and-tools/tool-use/strict-tool-use, api:agents-and-tools/tool-use/handle-tool-calls, api:agents-and-tools/tool-use/troubleshooting-tool-use, eng:advanced-tool-use, api:agents-and-tools/tool-use/tool-search-tool, api:agents-and-tools/tool-use/programmatic-tool-calling, cc:agent-sdk/custom-tools]
further_reading: [B16 ch.3, B13 ch.21, B12 ch.8]
verified_on: 2026-12-06
---
# Design tools an agent can use well

## You are here when

- "Claude calls `orders_search` when it should call `orders_get`."
- I wrapped every endpoint of our API as a tool and the agent flounders.
- Tool calls arrive with `"2"` where the code expects `2`, or with a parameter my schema never had.
- One tool response fills thousands of tokens with IDs and metadata the agent never uses.
- My code forces a call with `tool_choice` and the request now returns 400.
- Past twenty tools, each new tool makes older tasks worse.

## Decide first

1. **How many tools, grouped how?** Default: one tool per user intent, related operations behind an `action` parameter, names prefixed by service. Add tool search only at ten or more tools or over 10k tokens of definitions.
2. **Does Anthropic already publish a schema for this?** Default: use the bash, text editor or memory tool as published instead of a custom lookalike.
3. **Which inputs cause side effects?** Default: `"strict": true` on those tools; leave simple read tools non-strict to stay inside the schema complexity limits (S28).
4. **How large are results?** Default: filter, paginate and trim inside the tool; use programmatic tool calling when the agent fans out over many items.
5. **Which model?** Default: assume forced `tool_choice` is unavailable and steer selection through descriptions and the prompt.

## Recommended design

A tool is a contract: you publish a name, schema and description, Claude decides when to call it, and your code runs it [api:agents-and-tools/tool-use/how-tool-use-works]. Claude sees only that interface and the result you send back, so design both for a reader who cannot open your code.

- **Few tools, shaped by intent.** Put related operations in one tool with an `action` parameter and prefix names with the service, as in `github_list_prs` [api:agents-and-tools/tool-use/define-tools]. Build around the job the agent is doing, not around endpoints: one tool that finds a free slot and books the meeting beats three separate tools the agent must chain [eng:writing-tools-for-agents]. Where Anthropic publishes the schema (bash, text editor, memory), use it; Claude was trained on those exact signatures and calls them more reliably [api:agents-and-tools/tool-use/how-tool-use-works].
- **Descriptions carry most of the weight.** The docs call detail in descriptions "by far the most important factor in tool performance" [api:agents-and-tools/tool-use/define-tools]. Cover the tool's purpose, the situations it fits and the ones it does not, the meaning of every parameter, and what it leaves out of its result, in at least three or four sentences [api:agents-and-tools/tool-use/define-tools]. When two tools get confused, separate them by when to use each, not only by what each does [api:agents-and-tools/tool-use/troubleshooting-tool-use]. Prompt-engineer descriptions as you would a system prompt, and measure each change with your eval [eng:writing-tools-for-agents].
- **Schemas that cannot be misread.** `name` must match `^[a-zA-Z0-9_-]{1,128}$` [api:agents-and-tools/tool-use/define-tools]. Use `enum` for closed sets and `"strict": true` so `input` always follows `input_schema` and the tool name is always valid [api:agents-and-tools/tool-use/strict-tool-use]. Add `input_examples` for nested or format-sensitive inputs; validate each example yourself, because the API sometimes skips the check, and expect about 100 to 200 input tokens per example [api:agents-and-tools/tool-use/define-tools]. If a parameter asks why Claude is calling, ask for a short explanation: a request for its step-by-step reasoning can trigger a `reasoning_extraction` refusal [api:agents-and-tools/tool-use/define-tools].
- **Responses with signal only.** Return stable, meaningful identifiers and only the fields the next step needs [api:agents-and-tools/tool-use/define-tools]. Prefer readable names to opaque IDs, offer a concise or detailed response option, and paginate or truncate with a hint on how to narrow the query [eng:writing-tools-for-agents].
- **Errors that say what to do next.** A failure goes back as a `tool_result` with `is_error: true` and a message naming the cause and the next step, such as how long to wait before retrying; a bare "failed" leaves Claude guessing [api:agents-and-tools/tool-use/handle-tool-calls].
- **Scale features by bottleneck.** Bloated definitions call for tool search, oversized intermediate data for programmatic tool calling, and badly formed calls for input examples [eng:advanced-tool-use]. Tool search fits once there are ten tools or 10k tokens of definitions, with the three to five most used tools kept loaded [api:agents-and-tools/tool-use/tool-search-tool]. Programmatic calling fits fan-out across many items and large results that can be filtered, not chains where every step needs Claude to reason over the last result [api:agents-and-tools/tool-use/programmatic-tool-calling].

Rejected: one tool per API endpoint returning raw payloads; it multiplies selection errors and spends context on fields the agent never reads [eng:writing-tools-for-agents].

**When not to use this.** With three or four tools that Claude already picks correctly, stop at clear descriptions and `strict: true`. Tool search, programmatic calling and response-format options answer measured problems; do not add them by default. If you need a fixed JSON answer rather than an action, use structured outputs (S28). For the loop that runs these tools, see S39.

## Build it

### With the API or Agent SDK

1. List the tasks the agent must finish, then the smallest tool set that covers them. Merge tools that serve the same purpose; split any tool that does two unrelated jobs.
2. Write each definition so the description names its neighbour and the schema closes every open choice:
   ```json
   {"name": "billing_refund",
    "description": "Refunds one paid invoice to the customer's original payment method. Use it when the customer wants money back for a specific invoice. For exchanges or store credit use billing_credit instead. Returns the refund id and status; it never edits the invoice. Safe to retry with the same idempotency_key.",
    "strict": true,
    "input_schema": {"type": "object", "additionalProperties": false,
      "required": ["invoice_id", "reason", "idempotency_key"],
      "properties": {
        "invoice_id": {"type": "string", "description": "Invoice number as the customer sees it, e.g. INV-20431"},
        "reason": {"type": "string", "enum": ["duplicate", "not_delivered", "damaged", "other"]},
        "idempotency_key": {"type": "string", "description": "Unique per refund request; reuse it on retry"}}}}
   ```
3. Shape the result in the handler: drop internal fields, cap list length, and say how to get the next page. Return failures as `{"type": "tool_result", "tool_use_id": "...", "content": "INV-20431 was already refunded (R-881). Do not retry; tell the customer.", "is_error": true}` [api:agents-and-tools/tool-use/handle-tool-calls].
4. Do not force calls on current models. On Claude Fable 5.2, Claude Mythos 5.2, Claude Opus 5.5, Claude Sonnet 5.5, Claude Fable 5.1 and Claude Mythos 5.1, `tool_choice` of `any` or a named `tool` returns 400 whatever the thinking setting; use `auto` with strict tools, or structured outputs for a fixed shape, and steer with the prompt [api:agents-and-tools/tool-use/define-tools]. Where forcing is still accepted (Claude Opus 5 and Claude Haiku 5.5, for example), the forced call skips thinking, and manual extended thinking rejects it [api:agents-and-tools/tool-use/define-tools].
5. At ten or more tools, mark the rarely used ones `"defer_loading": true`, add a tool search tool, keep three to five frequent tools loaded, and name the tool categories in the system prompt [api:agents-and-tools/tool-use/tool-search-tool]. Never defer the search tool itself; a request in which every tool is deferred fails [api:agents-and-tools/tool-use/troubleshooting-tool-use].
6. For fan-out or large filterable results, add `allowed_callers` to those tools so Claude calls them from code and only the final output enters context. It needs code execution `code_execution_20260120` or later and does not combine with `strict: true` on the same tool [api:agents-and-tools/tool-use/programmatic-tool-calling].
7. **Agent SDK:** define tools with `tool()` and wrap them in `createSdkMcpServer` (Python: `@tool`, `create_sdk_mcp_server`). Set `readOnlyHint: true` on tools with no side effects so Claude can run them in parallel; annotations are hints, not enforcement, so keep them true to the handler [cc:agent-sdk/custom-tools]. To serve the same tools to other clients, build an MCP server (S23).

## Verify

- Lint: if the tools ship as an MCP server, `python scripts/check.py .mcp.json` catches literal secrets in its config. check.py does not read tool schemas or handler code, so the test below is the real check.
- Test: write ten prompts, each with the one tool that should answer it, including two near-miss pairs such as refund versus store credit. Log the first tool called, any `is_error` result and any input your code rejects. Pass if the right tool is called every time and no input is rejected; with `strict: true`, schema violations should be zero [api:agents-and-tools/tool-use/strict-tool-use].
- Eval: build realistic tasks that need several tool calls and end in a state you can check; record tool calls, tokens and tool errors per task, read the transcripts, and hold out part of the set so description edits do not overfit [eng:writing-tools-for-agents]. Record each case with `python scripts/scaffold.py eval-case --out . --set name=refund-vs-credit --set "prompt=The blender from invoice INV-20431 arrived broken and I want my money back."`, keep `prompt.md` and `graders/criteria.md` as the case, delete `graders/skill-fired.md` (it applies only to skills), and replay the prompt through your agent.

## Pitfalls

- **Overlapping tools**: Claude picks the near-miss tool → descriptions say what each tool does but not when → add when to use, when not, and the name of the alternative [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **Forced choice on new models**: 400 on every request → `tool_choice` `any` or `tool` on a model that rejects forcing → `auto` plus strict tools or structured outputs [api:agents-and-tools/tool-use/define-tools].
- **Invented parameters**: arguments outside the schema or enum → no strict mode, or an enum too large → `strict: true`, a smaller enum, `input_examples` [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **Payload dumps**: context fills and later steps degrade → the tool returns the raw API response → return only the fields the next step needs, paginated [api:agents-and-tools/tool-use/define-tools].
- **Reasoning parameter**: a `reasoning_extraction` refusal → a parameter asks Claude to write out its reasoning → ask for a short explanation or the evidence instead [api:agents-and-tools/tool-use/define-tools].
- **Orders inside results**: Claude refuses or asks the user to confirm → your own instructions sit inside `tool_result` content, where Claude treats them as untrusted → keep results to data and send instructions in a user turn [api:agents-and-tools/tool-use/troubleshooting-tool-use].

## From practice

- Watch for keyword collision: a phrase in the system prompt that echoes a tool name pulls selection toward that tool. Reword the prompt or rename the tool rather than adding a sterner instruction (B16 ch.3).
- Fix by layer. If Claude picks the wrong tool among tools it should have, rewrite descriptions; if it calls a tool it should never have, remove access. No wording makes an unsafe tool set safe (B16 ch.3).
- A description earns its tokens with what the tool does (verb, object, scope), what it returns including the failure case, its side effects and whether a retry is safe, and any tenant or permission scope. If behaviour varies by input, split the tool (B13 ch.21).
- Give every mutating tool an idempotency key that the server deduplicates, and say in the description whether a retry is safe. Verb-first names (`get`, `list` versus `create`, `charge`, `send`) tell the agent which calls are reads (B13 ch.21).
- Score each tool call in four stages: selection, arguments, execution, use of the result. Selection errors point to descriptions, argument errors to the schema (B12 ch.8).

## References

- api:agents-and-tools/tool-use/define-tools: name pattern, description guidance, `action` consolidation, namespacing, high-signal responses, `input_examples` limits, `reasoning_extraction`, forced `tool_choice` restrictions by model.
- eng:writing-tools-for-agents: tools shaped by task, readable fields, response-format options, truncation with steering, descriptions as prompts, eval with held-out tasks.
- api:agents-and-tools/tool-use/how-tool-use-works: the tool contract; Anthropic-schema tools are trained-in.
- api:agents-and-tools/tool-use/strict-tool-use: `strict: true` guarantees schema-valid inputs and tool names.
- api:agents-and-tools/tool-use/handle-tool-calls: `is_error` results; instructive error messages.
- api:agents-and-tools/tool-use/troubleshooting-tool-use: wrong-tool and invented-parameter fixes, deferred-tool rule, instructions inside tool results.
- eng:advanced-tool-use: choose tool search, programmatic calling or examples by bottleneck.
- api:agents-and-tools/tool-use/tool-search-tool: when to use tool search; tools to keep loaded; category line in the system prompt.
- api:agents-and-tools/tool-use/programmatic-tool-calling: `allowed_callers`, strong and weak fit, code execution version, no strict tools.
- cc:agent-sdk/custom-tools: SDK tool servers and `readOnlyHint`.

Links: run python scripts/cite.py S22

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.3 (tool design and MCP).
- Harness Engineering, Ian Johnson, ch.21 (bounding tools).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.8 (evaluating tool use).
