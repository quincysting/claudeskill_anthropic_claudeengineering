---
id: S39
title: Write the tool-use loop on the Messages API
audience: agent-builder
tags: [api, harness, debugging]
triggers: [call Claude with my functions, tool use loop, agentic loop on the API, stop_reason tool_use, 400 error on tool_result, tool_use ids were found without tool_result blocks, tool runner, parallel tool calls, stream tool use, build an agent without a framework, Messages API agent, pause_turn]
summary: A client-side agent loop that resends the full, append-only message list, answers every `tool_use` with a matching `tool_result` in one message, branches on every `stop_reason`, streams large outputs, and uses the SDK tool runner unless you need approvals, custom logging or conditional execution.
official_refs: [api:agents-and-tools/tool-use/how-tool-use-works, api:agents-and-tools/tool-use/handle-tool-calls, api:agents-and-tools/tool-use/tool-runner, api:build-with-claude/handling-stop-reasons, api:agents-and-tools/tool-use/parallel-tool-use, api:agents-and-tools/tool-use/troubleshooting-tool-use, api:build-with-claude/thinking, api:about-claude/models/optimizing-for-cost-and-intelligence, api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:agents-and-tools/tool-use/build-a-tool-using-agent]
further_reading: [B16 ch.2, B16 ch.3, B16 ch.12]
verified_on: 2026-12-06
---
# Write the tool-use loop on the Messages API

## You are here when

- "I want Claude to call my Python functions without adopting a framework."
- The second request fails with 400: `tool_use ids were found without tool_result blocks immediately after`.
- My loop stops on `end_turn` and occasionally hangs or ships half an answer.
- Claude calls tools one by one even though they are independent.
- With web search on, responses come back with `pause_turn` and I don't know what to send.

## Decide first

1. **Hand-written loop or tool runner?** Default: the SDK tool runner. Write the loop yourself when you need human approval before a call, custom logging or conditional execution.
2. **Who runs each tool?** Default: your code runs your tools; Anthropic runs server tools (web search, web fetch, code execution, tool search), and you never build a `tool_result` for those.
3. **Bounds?** Default: `max_tokens` of 64,000 with streaming, a turn cap as a backstop, and a branch for every stop reason.
4. **Where does state live?** Default: in your code, as one append-only message list sent whole on every call.

## Recommended design

Claude never runs anything itself: it emits a request, your code (or Anthropic's servers) runs it, and the result goes back into the conversation [api:agents-and-tools/tool-use/how-tool-use-works]. For client tools you own the loop: while `stop_reason` is `tool_use`, run the tools, add Claude's reply and your results, and call again [api:agents-and-tools/tool-use/how-tool-use-works].

- **One round, done right.** Run every `tool_use` block in the response. Add the response `content` unchanged as an `assistant` message, then one `user` message that holds a `tool_result` for each `tool_use` (failed calls included), paired through `tool_use_id`, and send the same `tools` again [api:agents-and-tools/tool-use/handle-tool-calls]. Results must come straight after the tool-use message, `tool_result` blocks first; text may follow them only when no server tool is still waiting [api:agents-and-tools/tool-use/handle-tool-calls]. Breaking this is the usual source of the "without tool_result blocks" 400 [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **Parallel calls in one message.** One turn can carry several `tool_use` blocks. Return all results in a single user message; sending them one per turn makes Claude call sequentially [api:agents-and-tools/tool-use/troubleshooting-tool-use]. To allow at most one call per response, send `tool_choice` as `{"type": "auto", "disable_parallel_tool_use": true}`; it is not a top-level parameter [api:agents-and-tools/tool-use/parallel-tool-use].
- **A branch for every stop reason** [api:build-with-claude/handling-stop-reasons]:
  - `tool_use`: run the tools and continue.
  - `end_turn`: use the response.
  - `max_tokens`: raise the limit or continue; if the last block is an unfinished `tool_use`, retry with a higher `max_tokens` and never run it.
  - `pause_turn`: a server-tool loop hit its limit (10 iterations by default). Add the content unchanged and resend with the same `tools` and no new user message.
  - `refusal`: it arrives as HTTP 200; read `stop_details`, and retry on a fallback model if your policy allows.
  - `stop_sequence`: check which sequence fired. `model_context_window_exceeded`: the output is truncated, so change the context strategy (S26).
  HTTP 4xx and 5xx errors are a separate path from stop reasons [api:build-with-claude/handling-stop-reasons].
- **Errors as results.** A failed tool returns `is_error: true` with a message that says what went wrong and what to try. Claude may call again, so cap retries [api:agents-and-tools/tool-use/handle-tool-calls].
- **History is append-only.** Return each assistant turn byte for byte, with its thinking blocks. Fable and Mythos 5.1 and 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5 invalidate every later thinking block when you edit an earlier message or rebuild `system` or `tools` between requests; carry such changes in mid-conversation system messages instead [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Keep untrusted content inside `tool_result` blocks, not in `system` [api:agents-and-tools/tool-use/handle-tool-calls].
- **Size and streaming.** Set `max_tokens` to 64,000 for agentic work and treat a `max_tokens` stop as a failure; lower cost with effort, not a smaller cap [api:about-claude/models/optimizing-for-cost-and-intelligence]. The SDK requires streaming above 21,333 `max_tokens`; use `.stream()` with `get_final_message()` when you do not need the events [api:build-with-claude/thinking]. While streaming, `stop_reason` arrives in `message_delta`, not `message_start` [api:build-with-claude/handling-stop-reasons].
- **Let the SDK run the routine loop.** The tool runner (beta) runs tools, manages the conversation, stops at a reply with no tool call or at `max_iterations`, and returns a raised exception to Claude as an `is_error` result [api:agents-and-tools/tool-use/tool-runner].

Rejected: looping until the reply text says "done", or until `end_turn` alone; truncation, refusals and paused server turns also end a response and need their own handling [api:build-with-claude/handling-stop-reasons].

**When not to use this.** If you want Claude Code's tools, permissions and context management, use the Agent SDK (S33). For long autonomous runs, add the bounds and state files in S24; for failures that must travel between agents, S36. For a single call that must return fixed JSON, you need no loop at all (S28).

## Build it

### With the API

1. **Tool runner (default).** Decorate functions with `@beta_tool` (async: `@beta_async_tool`) so the schema comes from type hints and the docstring, then run `runner = client.beta.messages.tool_runner(model=MODEL, max_tokens=..., tools=[...], messages=[...], max_iterations=20)` and `runner.until_done()` for the final message. TypeScript uses `betaZodTool()` and `client.beta.messages.toolRunner()` [api:agents-and-tools/tool-use/tool-runner]. Tools return a string or content blocks, so encode JSON as a string. `ANTHROPIC_LOG=debug` turns on request and response logging in the Python, TypeScript and Java SDKs; only Python also logs a failed tool's stack trace, so elsewhere log exceptions inside the tool [api:agents-and-tools/tool-use/tool-runner].
2. **Manual loop**, when you need approvals or custom control. `MODEL` is a current model id from the models overview; `run()` executes one block and returns its `tool_result` dict:
   ```python
   messages = [{"role": "user", "content": task}]
   for _ in range(MAX_TURNS):                     # backstop, not the exit test
       with client.messages.stream(model=MODEL, max_tokens=64000, system=SYSTEM,
                                   tools=TOOLS, messages=messages) as stream:
           resp = stream.get_final_message()
       if resp.stop_reason in ("tool_use", "pause_turn"):
           messages.append({"role": "assistant", "content": resp.content})  # unchanged
       if resp.stop_reason == "tool_use":
           calls = [b for b in resp.content if b.type == "tool_use"]
           messages.append({"role": "user", "content": [run(b) for b in calls]})
       elif resp.stop_reason == "end_turn":
           return resp
       elif resp.stop_reason != "pause_turn":       # max_tokens, refusal, stop_sequence, window, unknown
           return handle_stop(resp, messages)
   raise RuntimeError("turn cap reached")
   ```
   Run independent read-only calls concurrently inside `run`, side-effecting ones in order. In `run`, catch every exception and return `{"type": "tool_result", "tool_use_id": b.id, "content": "<cause and next step>", "is_error": True}`. Put an approval check before any call with side effects (S29).
3. When a response includes a `container`, send its id back on the next request; when the waiting block is an `mcp_tool_use`, send the same `mcp_servers` [api:build-with-claude/handling-stop-reasons].
4. To learn the shapes step by step, work through the tutorial's rings: one tool, the loop, parallel calls, error handling, then the tool runner [api:agents-and-tools/tool-use/build-a-tool-using-agent]. Record the loop's bounds and branches with `python scripts/scaffold.py design-doc --out . --set "title=Support agent tool loop"`.

## Verify

- Lint: check.py does not parse request code. If the agent ships an `.mcp.json` or a skill, run `python scripts/check.py .` on its repo for secrets and front matter.
- Test: give a prompt that needs two independent lookups, such as "Compare the weather in Paris and Tokyo". Pass if one response holds two `tool_use` blocks, your next request carries both results in one user message, and the run ends on `end_turn`. Then set `max_tokens` to 100 and confirm the loop takes the `max_tokens` branch and runs no truncated tool call.
- Eval: replay ten recorded tasks and log the `stop_reason` sequence, tool calls, `is_error` count and turns per task; fail the build on any 400, any task ending in an unhandled branch, or a jump in turns. Write each task as a case with `python scripts/scaffold.py eval-case --out . --set name=parallel-lookup --set "prompt=Compare the weather in Paris and Tokyo."`, keep `prompt.md` and `graders/criteria.md`, and delete `graders/skill-fired.md`, which applies only to skills.

## Pitfalls

- **Text before results**: 400 "tool_use ids were found without tool_result blocks immediately after" → a text block precedes the results, or one `tool_use` has no result → one result per id, results first [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **One result per turn**: Claude stops calling in parallel → each result went back in its own user message → batch all results into one message [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **Edited thinking**: 400 "blocks in the latest assistant message cannot be modified" → the loop filtered or rewrote thinking blocks → append the whole assistant content as returned [api:agents-and-tools/tool-use/troubleshooting-tool-use].
- **Waiting server tool**: 400 naming `web_search` → text after the results, or `tools` changed, while a server call had no result → send only `tool_result` blocks with the same `tools` [api:build-with-claude/handling-stop-reasons].
- **Executed truncation**: corrupt arguments reach your code → `max_tokens` cut a `tool_use` block → never run it; retry with a higher `max_tokens` [api:build-with-claude/handling-stop-reasons].
- **Changing parameters mid-session**: every request misses the cache → `tool_choice`, thinking settings or effort vary between calls → hold them constant for the conversation [api:agents-and-tools/tool-use/troubleshooting-tool-use].

## From practice

- Keep looping on `tool_use` alone and give each of the other stop reasons its own exit handler. Never decide the run is done by searching the reply text (B16 ch.2).
- A refusal returned as HTTP 200 looks like success to HTTP monitoring. Log the request id of every response and trend the share of each stop reason; a rising share of `refusal` or `max_tokens` is an early warning (B16 ch.12).
- A result without `is_error` and with empty content tells Claude the call worked and found nothing. Mark real failures, and give a call you skipped an `is_error` result too (B16 ch.3).

## References

- api:agents-and-tools/tool-use/how-tool-use-works: the contract, where tools run, the client loop keyed on `stop_reason`, the server-side loop.
- api:agents-and-tools/tool-use/handle-tool-calls: round-trip steps, formatting rules, `is_error`, retry caps, untrusted content in results.
- api:agents-and-tools/tool-use/tool-runner: runner availability, `@beta_tool`, `max_iterations`, `until_done()`, error wrapping, logging; manual loop for approvals.
- api:build-with-claude/handling-stop-reasons: every stop reason and its handling, incomplete `tool_use`, `pause_turn`, waiting server tools, streaming, stop reasons versus errors.
- api:agents-and-tools/tool-use/parallel-tool-use: `disable_parallel_tool_use` inside `tool_choice`.
- api:agents-and-tools/tool-use/troubleshooting-tool-use: request-time 400s, lost parallelism, modified thinking, cache misses.
- api:build-with-claude/thinking: SDK streaming requirement above 21,333 and `get_final_message()`.
- api:about-claude/models/optimizing-for-cost-and-intelligence: `max_tokens` of 64,000 for agentic work.
- api:build-with-claude/prompt-engineering/claude-prompting-best-practices: append-only history and thinking blocks on current models.
- api:agents-and-tools/tool-use/build-a-tool-using-agent: the step-by-step tutorial.

Links: run python scripts/cite.py S39

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.2 (agentic architecture and the loop), ch.3 (tool results and errors) and ch.12 (diagnosis and monitoring).
