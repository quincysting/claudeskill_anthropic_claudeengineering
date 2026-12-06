---
id: S26
title: Engineer context and memory for an API agent
audience: agent-builder
tags: [context, api, harness, cost]
triggers: [context engineering, my agent's context fills up, compaction API, context editing, memory tool, just-in-time retrieval, tool results bloat the context, agent forgets earlier turns, my API agent forgets past conversations, memory across sessions for my own agent, long conversations in my app, progressive disclosure for my agent, clear_tool_uses, model_context_window_exceeded]
summary: A context plan for an API agent that keeps the always-loaded part small, pulls detail in through tools, and picks compaction, context editing or the memory tool by where the tokens actually go.
official_refs: [eng:effective-context-engineering-for-ai-agents, blog:the-new-rules-of-context-engineering-for-claude-5-generation-models, api:build-with-claude/context-windows, api:agents-and-tools/tool-use/manage-tool-context, api:build-with-claude/compaction, api:build-with-claude/compaction-on-demand, api:build-with-claude/compaction-threshold, api:build-with-claude/context-editing, api:agents-and-tools/tool-use/memory-tool, api:managed-agents/memory, api:about-claude/models/optimizing-for-cost-and-intelligence, api:build-with-claude/prompt-caching, api:build-with-claude/handling-stop-reasons, api:agents-and-tools/tool-use/tool-runner, cc:agent-sdk/agent-loop]
further_reading: [B16 ch.6, B16 ch.9, B04 ch.7]
verified_on: 2026-12-06
---
# Engineer context and memory for an API agent

## You are here when

- "My agent's context fills up halfway through a long task."
- File reads, search hits and API payloads make up most of every request.
- After many turns the agent redoes work, loses a constraint from early on, and each turn gets slower and dearer.
- Conversations in your app run for hours and hit the window.
- "Should I use compaction, context editing or the memory tool?"

## Decide first

1. **Where do the tokens go?** Default: measure before choosing. Stale tool results get context editing; long back-and-forth gets compaction; facts that must outlive a summary or a session get the memory tool; tool definitions get tool search (S22).
2. **Load up front or on demand?** Default: on demand through tools that return identifiers and short results. Pre-load only small, stable material: role, rules, core vocabulary (S03).
3. **Which compaction?** Default: compaction on demand, so your code decides when. Threshold compaction only if you want the API to decide inside ordinary requests.
4. **How long are sessions?** Default: no lifecycle levers until a measured session is long enough to need them.

## Recommended design

Context is a budget, not storage. Recall degrades gradually as tokens pile up, so aim for the smallest set of high-signal tokens that gets the task done [eng:effective-context-engineering-for-ai-agents]. Everything counts toward the window: system prompt, tool definitions, every message including tool results, and the output with its thinking; on current models earlier thinking blocks stay in context by default [api:build-with-claude/context-windows].

- **A small always-loaded layer.** Write the system prompt at the right altitude: concrete heuristics, neither hard-coded if-else logic nor vague goals. Start minimal on a strong model and add text only for failures you observe [eng:effective-context-engineering-for-ai-agents]. Anthropic cut over 80% of Claude Code's system prompt for Claude 5-generation models with no measurable loss on its coding evals, moved tool guidance into tool descriptions and moved occasional procedures into files loaded when needed [blog:the-new-rules-of-context-engineering-for-claude-5-generation-models]. Prompt wording is S40; skills for API agents are S34.
- **Retrieve just in time.** Hand the agent lightweight references (paths, stored queries, links) and tools to load what a step needs; names, folders and timestamps help it choose. It is slower than pre-retrieval and needs good tool heuristics, so a hybrid that pre-loads a little is often right [eng:effective-context-engineering-for-ai-agents]. Knowledge-base retrieval is S27.
- **Pick the lever by where tokens go.** Tool search shrinks definitions, programmatic tool calling removes result round trips, prompt caching cuts the price of repeated tokens but not their space, context editing removes old tool results [api:agents-and-tools/tool-use/manage-tool-context].
- **Compaction for long dialogue.** The server replaces older turns with a summary Claude writes. Use compaction on demand wherever available; it takes the beta header `compact-2026-09-04` and a top-level `"compaction": {"type": "summarize"}`. It can keep recent turns word for word, run in the background, and take your own summary prompt; it is not available with message threads [api:build-with-claude/compaction]. Threshold compaction is a `compact_20260112` edit under `context_management.edits` with header `compact-2026-01-12`; its default trigger is 150,000 input tokens [api:build-with-claude/compaction-threshold].
- **Context editing for stale tool results.** `clear_tool_uses_20250919` (beta header `context-management-2025-06-27`) swaps the oldest tool results for a placeholder once input passes `trigger` (default 100,000 tokens), keeping the last `keep` uses (default 3). `exclude_tools` protects named tools, `clear_tool_inputs` also drops the call parameters, and `clear_thinking_20251015` handles old thinking. It runs server-side; your client keeps the full history [api:build-with-claude/context-editing].
- **The memory tool for what must survive.** `{"type": "memory_20250818", "name": "memory"}` is client-side: Claude asks for view, create, str_replace, insert, delete or rename under `/memories`, and your handler runs them against storage you control. The API adds a memory protocol to the system prompt for you [api:agents-and-tools/tool-use/memory-tool]. With context editing on, Claude is warned near the threshold so it can save results before they are cleared [api:build-with-claude/context-editing]. Pair it with compaction: the summary keeps the window small, memory keeps what a summary may lose [api:agents-and-tools/tool-use/memory-tool]. Managed Agents mount memory stores at `/mnt/memory/<slug>/` instead [api:managed-agents/memory].
- **Levers pay only on long sessions.** In Anthropic's runs on an earlier model, context editing raised cost by 73% on a short run and changed nothing on a long one, while compaction cut the long run by 32% [api:about-claude/models/optimizing-for-cost-and-intelligence]. Each clear invalidates the cache from that point, so clear in a few large batches with `clear_at_least` [api:build-with-claude/context-editing].
- **Never rewrite history yourself on current models.** The cache is a prefix match over tools, system, then messages [api:build-with-claude/prompt-caching]. On the models with preserved thinking (Fable 5.2 and 5.1, Mythos 5.2 and 5.1, Opus 5.5, Sonnet 5.5, Haiku 5.5), rewriting an earlier tool result invalidates every later thinking block and the request may fail [api:about-claude/models/optimizing-for-cost-and-intelligence]; server-side context management never does [api:build-with-claude/context-editing]. Cache layout is S32.

Rejected: client-side pruning or a home-made summarizer as the default; on preserved-thinking models it breaks thinking blocks, and server-side compaction needs no summarization code [api:about-claude/models/optimizing-for-cost-and-intelligence] [api:build-with-claude/compaction].

**When not to use this.** A short or single-turn agent needs only small tool results and caching (S32); stop there. Claude Code sessions are S05, work spread over many sessions with progress files and git is S24, and subagents as context isolation are S25.

## Build it

### With the API or Agent SDK

1. **Measure.** Log per turn `input_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens` and `output_tokens`; all three input fields count toward the window [api:build-with-claude/context-windows]. Note which blocks dominate: tool results, dialogue or definitions.
2. **Trim at the source.** Tools return IDs and the fields a step needs, paginated; heavy work runs in code (S22).
3. **Add context editing with memory** once a session runs long:
   ```python
   response = client.beta.messages.create(
       model=MODEL, max_tokens=64000, messages=messages,
       tools=[*tools, {"type": "memory_20250818", "name": "memory"}],
       betas=["context-management-2025-06-27"],
       context_management={"edits": [{
           "type": "clear_tool_uses_20250919",
           "trigger": {"type": "input_tokens", "value": 100000},
           "keep": {"type": "tool_uses", "value": 3},
           "clear_at_least": {"type": "input_tokens", "value": 20000},
           "exclude_tools": ["memory"]}]})
   ```
   Read `context_management.applied_edits` in each response to see what was cleared [api:build-with-claude/context-editing].
4. **Write the memory handler defensively.** Resolve every path to canonical form and reject anything outside `/memories`, cap file size and `view` output, and expire files nobody reads [api:agents-and-tools/tool-use/memory-tool].
5. **Add compaction on demand** for dialogue-heavy sessions: send the request with the `compaction` parameter, and when `stop_reason` is `compaction`, drop the turns it summarizes and start `messages` with the returned block [api:build-with-claude/compaction-on-demand]. Supply your own summary prompt if the default drops identifiers [api:build-with-claude/compaction]. With the SDK tool runner, call `compact_before_next_turn()`, and keep any `compact_20260112` edit out of that runner's `context_management`: one runner uses one kind [api:agents-and-tools/tool-use/tool-runner].
6. **Branch on `model_context_window_exceeded`.** Treat the response as truncated, not finished [api:build-with-claude/handling-stop-reasons].
7. **Agent SDK.** The loop compacts automatically and emits a `system` message with subtype `compact_boundary` [cc:agent-sdk/agent-loop]; long-run state belongs in files (S24).
8. Record the plan: `python scripts/scaffold.py design-doc --out . --set "title=Context plan for the triage agent"` (the title may not contain `<` or `>`), one Decisions row per lever with the measurement that justified it.

## Verify

- Lint: check the files the agent loads; for an SDK agent, `python scripts/check.py CLAUDE.md .claude/skills`. check.py does not inspect API requests.
- Test: put an order ID in an early tool result, set `trigger` low enough to clear it, then ask for the ID twenty turns later. Pass if `applied_edits` shows the clear and the agent reads the ID from memory instead of rerunning the tool or guessing.
- Eval: replay a frozen set of long real tasks with and without each lever; compare completion rate, cost per completed task and peak input tokens, and keep a lever only where the net effect is positive [api:about-claude/models/optimizing-for-cost-and-intelligence]. Eval design is S30.

## Pitfalls

- **Lever on a short session**: cost goes up after enabling context editing → each clear rewrites the cache and short runs have little stale content → enable it past a measured length, with `clear_at_least` [api:about-claude/models/optimizing-for-cost-and-intelligence] [api:build-with-claude/context-editing].
- **Lost identifier**: after compaction the agent asks again for an ID it was given → the summary paraphrased exact values → custom summary prompt naming what to keep verbatim, or save it to memory first [api:build-with-claude/compaction].
- **Broken thinking chain**: requests fail, or every later thinking block is invalidated, after you trim history → client-side edits to earlier turns on preserved-thinking models → use server-side editing or compaction and send earlier turns back exactly [api:about-claude/models/optimizing-for-cost-and-intelligence] [api:build-with-claude/context-editing].
- **Haiku price cliff**: Haiku 5.5 bills jump fivefold → prompts passed 100,000 tokens while threshold compaction waits for its 150,000 default → set the trigger a little under 100,000 minus your largest growth per turn [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Memory path traversal**: a path like `/memories/../../secrets.env` reaches other files → the handler trusted the path → canonicalize and reject traversal, including URL-encoded forms [api:agents-and-tools/tool-use/memory-tool].
- **Truncation read as success**: the loop stores a half answer → `model_context_window_exceeded` handled like `end_turn` → treat it as truncated and compact before the next request [api:build-with-claude/handling-stop-reasons].

## From practice

- Trim before content enters the window: return the one field you need, not twenty rows; compressing afterwards means you paid for the tokens and the distraction already (B16 ch.6).
- Summaries drop exact values first: IDs, amounts, dates, thresholds, error codes, paths. Keep a small block of verified facts near the top of context, rewritten in place rather than appended (B16 ch.6).
- Unattended runs compact with nobody watching for a dropped identifier, so persist critical facts to files or memory deterministically (B16 ch.6).
- Sort context into four classes (stable instructions, stable reference, session facts, ephemeral tool results) and give each its own handling; every reclamation mechanism has a cost, so match it to the failure you see (B16 ch.9).
- The middle of a long context is used least: put must-follow constraints first or last, and turn superseded material into on-demand notes marked deprecated instead of loading all history (B04 ch.7).

## References

- eng:effective-context-engineering-for-ai-agents: context as a finite budget, right altitude, just-in-time references, hybrid loading, compaction, note-taking.
- blog:the-new-rules-of-context-engineering-for-claude-5-generation-models: the 80% system prompt cut, tool guidance in descriptions, progressive disclosure.
- api:build-with-claude/context-windows: what counts toward the window, usage fields, kept thinking blocks.
- api:agents-and-tools/tool-use/manage-tool-context: the four levers and what each reduces.
- api:build-with-claude/compaction: on-demand versus threshold compaction, header and parameter, options, threads.
- api:build-with-claude/compaction-on-demand: `compaction` stop reason and swapping in the returned block.
- api:build-with-claude/compaction-threshold: `compact_20260112`, header, 150,000 default trigger.
- api:build-with-claude/context-editing: strategies, defaults, server-side history, no thinking-block invalidation on preserved-thinking models, cache interaction, `applied_edits`, memory warning.
- api:agents-and-tools/tool-use/memory-tool: tool type, client-side handler, injected protocol, path safety, pairing with compaction.
- api:managed-agents/memory: memory stores mounted for Managed Agents.
- api:about-claude/models/optimizing-for-cost-and-intelligence: lifecycle levers measured, no client-side pruning on preserved-thinking models, Haiku trigger advice.
- api:build-with-claude/prompt-caching: prefix order and invalidation.
- api:build-with-claude/handling-stop-reasons: `model_context_window_exceeded` means truncated.
- api:agents-and-tools/tool-use/tool-runner: `compact_before_next_turn()` and the no-combine rule.
- cc:agent-sdk/agent-loop: automatic compaction and `compact_boundary` in the SDK.

Links: run python scripts/cite.py S26

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.6 (context management and reliability) and ch.9 (models, prompting and context engineering; context classes and reclamation).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.7 (context engineering).
