---
id: S32
title: Cut cost and latency
audience: agent-builder
tags: [cost, api, harness]
triggers: [reduce API cost, prompt caching, low cache hit rate, Message Batches API, agent latency, cheaper agent runs, 1-hour cache, token counting, process documents overnight, cost per task, cache_read_input_tokens, time to first token]
summary: Prompt caching on a stable prefix with the right duration, batches for work nobody waits on, shorter outputs and fewer turns, all judged as cost and time per completed task.
official_refs: [api:about-claude/models/optimizing-for-cost-and-intelligence, api:build-with-claude/prompt-caching, blog:lessons-from-building-claude-code-prompt-caching-is-everything, api:build-with-claude/batch-processing, api:test-and-evaluate/strengthen-guardrails/reduce-latency, api:build-with-claude/token-counting, api:api/rate-limits, cc:skills]
further_reading: [B16 ch.9, B16 ch.12, B16 ch.15, B12 ch.12]
verified_on: 2026-12-06
---
# Cut cost and latency

## You are here when

- "Our API bill doubled and traffic didn't."
- `cache_read_input_tokens` is near zero, or the hit rate dropped after a release.
- An agent run takes minutes, and users stare at a spinner before the first token.
- Evaluations, backfills or nightly document jobs run on the interactive API at full price.
- "Should we just switch to a cheaper model?"

## Decide first

1. **What do you measure?** Default: cost and wall time per completed task on a fixed task set, never price per token or per request.
2. **Is there a repeated prefix?** Default: yes in any agent loop. Cache tools, system and stable documents; put volatile text last.
3. **What are the gaps between requests?** Default: the 5-minute cache; the 1-hour cache once about 1 turn in 20 follows a pause of 5 to 60 minutes.
4. **Is anyone waiting?** Default: no for evals, backfills and scheduled jobs, so they go to the Batch API, with caching.
5. **What drives latency?** Default: count turns first, then output length; stream for perceived speed. Model and effort choice is S38.

## Recommended design

Every turn of an agent loop resends the whole growing conversation, so without caching a task's cost grows roughly with the square of its turns. Caching comes first, then trimming, then batching; judge each by cost per completed task, and treat Anthropic's figures as directional [api:about-claude/models/optimizing-for-cost-and-intelligence].

- **Cache a stable prefix.** The cache matches the prefix in the order tools, system, messages up to a `cache_control` breakpoint; a change at one level invalidates it and everything after [api:build-with-claude/prompt-caching]. Start with automatic caching (one top-level `cache_control`); add explicit breakpoints, up to 4, for sections that change at different rates or when a turn adds 20 or more blocks, since lookback covers 20 blocks. Put a breakpoint on the last block that is identical across requests, never on one holding a timestamp [api:build-with-claude/prompt-caching].
- **Know what good looks like.** Agent loops read a median 84% of input from cache; below about 80%, something is breaking the cache [api:about-claude/models/optimizing-for-cost-and-intelligence]. Reads cost 0.1x input on most models, 0.05x on Opus 5.5 and Sonnet 5.5, 0.025x on Fable and Mythos 5.1 and 5.2; 5-minute writes cost 1.25x and 1-hour writes cost 2x. Prompts under the model's minimum (512 to 4,096 tokens) are silently not cached [api:build-with-claude/prompt-caching]. Cache reads do not count toward input-tokens-per-minute limits, so a better hit rate also buys throughput [api:api/rate-limits].
- **Never break the prefix mid-session.** Do not edit the system prompt, the tool list or the model mid-conversation; send changed facts as messages, defer tools instead of removing them, and run side calls such as summaries with the parent's exact prefix [blog:lessons-from-building-claude-code-prompt-caching-is-everything]. On supported models append a `{"role": "system"}` message instead of editing `system` [api:build-with-claude/prompt-caching]; in Anthropic's test a system prompt edit cost 25 to 50 times the same text sent as a message [api:about-claude/models/optimizing-for-cost-and-intelligence]. Changes to effort, thinking settings, `tool_choice`, images, speed, or the citations and web search toggles also invalidate parts of the cache [api:build-with-claude/prompt-caching].
- **Choose the duration by counting gaps.** Use 5 minutes when requests come seconds apart, 1 hour when about 1 turn in 20 follows a 5-to-60-minute pause, and 5 minutes again when gaps over an hour are common. Pick the duration at the start of the conversation. On Opus 5.5 and Sonnet 5.5 when only 1 or 2 gaps in 20 run 5 to 30 minutes, and on Fable 5.1 and 5.2 when pauses last minutes, a 5-minute cache kept warm by replaying the last request with `max_tokens: 0` every 4 minutes can beat the 1-hour price [api:about-claude/models/optimizing-for-cost-and-intelligence]. A 1-hour entry must come before any 5-minute entry [api:build-with-claude/prompt-caching].
- **Batch what nobody waits on.** The Batch API takes 50% off every token, cached ones included; most batches finish within an hour, results come within 24 hours, in any order, matched by `custom_id`. `stream` and `max_tokens: 0` are rejected inside a batch, cache hits are best-effort (30 to 98 percent), and shared context should use the 1-hour cache [api:build-with-claude/batch-processing]. Batches do not combine with fast mode, message threads or Managed Agents sessions [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Ask for less output, but don't starve it.** Output costs five times input on current models and every written token is reread on later turns; a one-line final answer cost less than a six-section memo at the same accuracy. Still set `max_tokens` to 64,000 for agentic work: a capped attempt is discarded and billed anyway [api:about-claude/models/optimizing-for-cost-and-intelligence]. Ask for sentence or paragraph counts rather than word counts [api:test-and-evaluate/strengthen-guardrails/reduce-latency].
- **Latency levers.** Trim prompt and output, stream, and consider a faster model at low effort [api:test-and-evaluate/strengthen-guardrails/reduce-latency]. Pre-warm the cache with a `max_tokens: 0` request to cut the first turn's time to first token, and for parallel requests wait until the first response starts, because the entry exists only then [api:build-with-claude/prompt-caching]. Telling the agent that time matters and showing it elapsed time cut median time 47% on one research benchmark for a 4.1-point score drop; on Fable 5.2 and Opus 5.5, fast mode buys up to 2.5x output speed at twice the price, and switching speed mid-conversation misses the cache [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Count before you send.** Token counting is free, separately rate-limited and ignores caching; recount after a model change, since Claude 4.7 and later produce about 30 percent more tokens for the same text [api:build-with-claude/token-counting].

Rejected: switching to a cheaper model first, because caching, trimming and batching cost no quality, while a cheaper model can cost more per solved task [api:about-claude/models/optimizing-for-cost-and-intelligence].

**When not to use this.** A one-off prompt gains nothing from caching, since the write costs a premium [api:build-with-claude/prompt-caching]. Claude Code spend is S17, context lifecycle levers S26, model and effort sweeps S38, spend caps S24.

## Build it

### With the API or Agent SDK

1. **Baseline** per task: the `usage` token fields, turns, wall time and success. Hit share is `cache_read_input_tokens` divided by the sum of it, `cache_creation_input_tokens` and `input_tokens` [api:build-with-claude/prompt-caching].
2. **Lay out the request** stable to volatile, with tools in a fixed order. Per-request text such as a status line goes at the end of the newest user turn, and earlier turns are resent exactly as sent [api:about-claude/models/optimizing-for-cost-and-intelligence]:
   ```python
   response = client.messages.create(
       model=MODEL, max_tokens=64000,
       cache_control={"type": "ephemeral"},  # automatic breakpoint follows the conversation
       tools=TOOLS,
       system=[{"type": "text", "text": ROLE_AND_RULES},
               {"type": "text", "text": REFERENCE_DOCS,
                "cache_control": {"type": "ephemeral", "ttl": "1h"}}],
       messages=history + [{"role": "user", "content": f"{question}\n\n{status_line}"}])
   ```
   For one-shot calls with a fixed prefix and a changing question, drop the top-level field and keep only the breakpoint at the end of the stable block [api:build-with-claude/prompt-caching].
3. **Move offline work to batches**, each request with a unique `custom_id` and identical `cache_control` blocks [api:build-with-claude/batch-processing].
4. **Shorten output**: specify the final answer format, stream long responses, and treat `stop_reason: max_tokens` as a failure [api:about-claude/models/optimizing-for-cost-and-intelligence].
5. **Let Claude Code profile it**: `/claude-api cost-optimize` profiles where an existing integration's spend goes and proposes savings one change at a time; `/claude-api latency-optimize` finds where the time goes [cc:skills].
6. Record the before and after: `python scripts/scaffold.py design-doc --out . --set "title=Cost and latency plan for the triage agent"` (the title may not contain `<` or `>`).

## Verify

- Lint: no file to lint for API requests; if a CLAUDE.md or skill feeds an SDK agent, `python scripts/check.py CLAUDE.md` keeps it short, which also keeps the prefix small.
- Test: send the same two-turn conversation twice within a minute. Pass if the second request shows non-zero `cache_read_input_tokens` covering at least the system and tools; then put a timestamp at the start of the system prompt and confirm the reads collapse, which shows that the check detects a break.
- Eval: on a frozen task set, compare success rate, cost per completed task and p50 and p95 wall time before and after each change; keep a change only if quality holds (S30). Alert when the hit rate falls below your baseline [blog:lessons-from-building-claude-code-prompt-caching-is-everything].

## Pitfalls

- **Breakpoint on the changing block**: a cache write on every request and no reads → the breakpoint or automatic caching sits on a block with per-request content → move the breakpoint to the end of the static part [api:build-with-claude/prompt-caching].
- **Silent tool reshuffle**: hit rate falls with no code change → tool order is non-deterministic or a tool's parameters changed → sort tools, freeze definitions, defer instead of removing [blog:lessons-from-building-claude-code-prompt-caching-is-everything].
- **Cheap model mid-conversation**: a quick question routed to a smaller model costs more → each model has its own cache, so the history is reprocessed → keep the model, or hand off to a subagent with a short brief [blog:lessons-from-building-claude-code-prompt-caching-is-everything].
- **Parallel cold start**: ten simultaneous requests all pay for writes → the entry is usable only after the first response starts → send one, then the rest [api:build-with-claude/prompt-caching].
- **Starved output**: cost per solved task rises after lowering `max_tokens` → capped attempts fail and are still billed → 64,000 for agentic work; save with effort instead [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Out-of-order batch results**: answers attached to the wrong record → results are not in submission order → join on `custom_id` [api:build-with-claude/batch-processing].

## From practice

- Work out the caching break-even before choosing a duration: with write multiplier w and read multiplier r, caching wins once a prefix is used more than (w - r) / (1 - r) times (B16 ch.9).
- Optimise in order: remove waste, cache, route by difficulty, cut retries, batch offline work, tune effort, and change model only when evals show the model is the limit (B16 ch.12).
- Batch and cache stack: in an illustrative 100-request run with 80 cache hits, batch plus cache came to about a sixth of standard cost; compare billed reads and writes, since concurrent batch requests hit the cache only sometimes (B16 ch.12).
- Streaming improves perceived latency only, and parallel tool calls help independent lookups, not dependent chains (B16 ch.12).
- Price the whole workflow, including review and rework, and report cost per completed acceptable case; price reviewer time from observed minutes per case instead of assuming it dominates (B16 ch.15).
- A cascade (cheap model first, escalate below a confidence threshold) slows the escalated queries, which is acceptable when roughly 70 to 80 percent finish at the cheap model; set the threshold offline from how often the cheap model agrees with the strong one (B12 ch.12).

## References

- api:about-claude/models/optimizing-for-cost-and-intelligence: caching first, hit-rate benchmarks, cache breakers and their measured cost, duration table and keep-alive, batch limits, output cost, `max_tokens` advice, elapsed-time signal, fast mode.
- api:build-with-claude/prompt-caching: prefix order, automatic and explicit breakpoints, lookback, prices, minimums, invalidation table, mixed TTLs, pre-warming, concurrent requests, usage fields.
- blog:lessons-from-building-claude-code-prompt-caching-is-everything: stable-first layout, updates as messages, no model or tool changes mid-session, cache-safe forks, hit-rate alerts.
- api:build-with-claude/batch-processing: 50% price, timing, ordering by `custom_id`, rejected parameters, caching in batches.
- api:test-and-evaluate/strengthen-guardrails/reduce-latency: model choice, shorter prompts and outputs, sentence or paragraph counts, streaming.
- api:build-with-claude/token-counting: free estimate, no caching logic, tokenizer change.
- api:api/rate-limits: cache reads excluded from input-token limits.
- cc:skills: `/claude-api cost-optimize` and `/claude-api latency-optimize`.

Links: run python scripts/cite.py S32

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.9 (caching economics), ch.12 (optimisation order, batch and cache arithmetic) and ch.15 (pricing the whole workflow).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.12 (accuracy and cost improvement: cascades and routers).
