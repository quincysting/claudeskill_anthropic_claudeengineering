---
id: S17
title: Control cost and choose models and effort in Claude Code
audience: claude-code
tags: [cost, subagents, context]
triggers: [Claude Code is expensive, which model in Claude Code, effort level, /effort, I hit my usage limit, /cost, /usage, cache misses in Claude Code, run the subagent on Haiku, reduce token usage, spend limits for the team, should I switch to Opus, ultrathink, turn off thinking]
summary: Read what sessions really spend with /usage, keep the prompt cache warm, fix model and effort at session start and raise effort before changing model, push noisy work into cheaper subagents, and give the team caps and per-user reporting.
official_refs: [cc:costs, cc:prompt-caching, cc:model-config, cc:sub-agents, cc:monitoring-usage, cc:commands, cc:headless, api:build-with-claude/effort, blog:claude-model-and-effort-level-in-claude-code, blog:lessons-from-building-claude-code-prompt-caching-is-everything]
further_reading: [B14 ch.10, B11 ch.17, B13 ch.49, B19 ch.4]
verified_on: 2026-12-06
---
# Control cost and choose models and effort in Claude Code

## You are here when

- "Claude Code is costing more than I expected" or "I keep hitting my usage limit."
- "Should I just switch everything to Opus?"
- "I set the effort level and nothing changed."
- "I turned thinking off and the bill didn't move."
- "Test runs and log reading eat my context and tokens."
- "Finance wants per-person numbers and a cap."

## Decide first

1. **Plan allowance or per-token bill?** Default: find out before advising. Subscribers read plan bars in `/usage`; the session cost figure is meant for API users [cc:costs]. Team and Enterprise draw on seat allowances, while Console and cloud-provider access is billed per token [cc:costs].
2. **Was the bad result a matter of context, effort or capability?** Default: check the context first, then raise effort. Change the model only when Claude had the context, clearly tried, and was still wrong [blog:claude-model-and-effort-level-in-claude-code].
3. **Is there noisy, repeated work (test runs, log reading, wide searches)?** Default: give it to a subagent with its own cheaper `model`.
4. **Does anyone else need the numbers?** Default: the spend limits your setup offers plus OpenTelemetry export for per-user data.

## Recommended design

- **Measure first.** `/usage` (also `/cost` and `/stats`) [cc:commands] shows tokens by model, a prompt-cache line for the main conversation and, on plans, what drew down the allowance, with recommendations you can apply by pressing `f` [cc:costs]. Figures are estimates at list price; the `modelPricing` managed setting changes what is reported, not what is billed [cc:costs].
- **History is the bill, so protect the cache.** Each model keeps its own cache: a `/model` switch makes the next request read the whole conversation uncached [cc:prompt-caching]. Claude Code's builders advise against changing models mid-session; when another model is needed, they hand the work to a subagent [blog:lessons-from-building-claude-code-prompt-caching-is-everything]. On most models each effort level also has its own cache; with an API key or a subscription, Fable 5.1 and later, Opus 5.5, Sonnet 5.5 and Haiku 5.5 keep it [cc:prompt-caching]. The main conversation's cache lasts an hour on a subscription within plan usage and five minutes with an API key, usage credits or a cloud provider; subagents get five minutes [cc:prompt-caching]. After a longer gap `/compact` reprocesses the history uncached, so compact before you step away, and use `/clear`, which costs nothing, between unrelated tasks [cc:prompt-caching] [cc:costs].
- **Effort before model.** Effort resolves from `CLAUDE_CODE_EFFORT_LEVEL`, then your in-session pick, then `--effort`, then settings, then the model default [cc:model-config]. Defaults differ by surface: Claude Code runs Fable 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5 at `medium`, Opus 4.7 at `xhigh` and other models at `high` [cc:model-config], while the API defaults to `high` except on Opus 5.5 and Haiku 5.5 [api:build-with-claude/effort]. So on the Claude API `CLAUDE_CODE_EFFORT_LEVEL=auto`, which sends no level, moves Fable 5.2 and Sonnet 5.5 up to `high` [cc:model-config] [api:build-with-claude/effort]. Raise effort when Claude skipped a file or never ran the tests [blog:claude-model-and-effort-level-in-claude-code].
- **Thinking is controlled through effort.** On Opus 5.5, Sonnet 5.5, Haiku 5.5 and every Fable model there is no off switch for thinking: Claude Code hides the toggle, `MAX_THINKING_TOKENS=0` is ignored, and the model sizes its thinking to the effort level [cc:model-config]. Thinking is billed as output, so lowering effort is the lever [cc:costs]. For one hard turn, put `ultrathink` in the prompt; it can raise that turn to `xhigh`, while "think hard" is plain text [cc:model-config].
- **Pick the model by task, and let subagents carry the noise.** Sonnet handles most coding work for less than Opus; keep Opus for architecture and multi-step reasoning [cc:costs]. Verbose operations belong in a subagent so only a summary returns [cc:costs]. A subagent's model comes from the call, then its definition's `model`, then `CLAUDE_CODE_SUBAGENT_MODEL`, then the parent [cc:sub-agents]; without a `model`, an Opus session makes every inheriting subagent Opus too [cc:costs]. A subagent definition can also set `effort` [cc:model-config].
- **Team spend.** Team and Enterprise cap spend in admin settings, Console orgs set workspace spend limits, cloud providers use their own budgets, and OpenTelemetry streams per-user token and cost metrics on every setup [cc:costs] [cc:monitoring-usage]. `availableModels` limits which models people can pick, and `maxEffortLevel` caps effort [cc:model-config]. Agent teams use about 7x the tokens of a standard session when teammates run in plan mode [cc:costs].

Rejected: moving everyone to the largest model, or switching models inside a session to save money. Each switch rebuilds the cache [cc:prompt-caching], and many misses are context or effort problems that a bigger model does not fix [blog:claude-model-and-effort-level-in-claude-code].

**When not to use this.** A subscriber who never meets a limit needs only an occasional look at `/usage`. Cost of agents you build on the API is S32, and the model and effort sweep for them is S38. Caps for CI runs are in S14.

## Build it

### In Claude Code

1. Baseline: at the end of a normal session run `/usage` and note the cache line and tokens per model. Press `f` if it offers fixes.
2. Set effort with `/effort low` (or another level): a level typed after `/effort` is saved as the active model's default, while `s` in the `/effort` slider applies it to this session only. Don't rely on a top-level `effortLevel` in `~/.claude/settings.json`: it is ignored for Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2 and newer [cc:model-config].
3. Cheaper worker for noisy jobs:
   `python scripts/scaffold.py subagent --out . --set name=test-runner --set "description=Runs the test suite and returns only failing tests with file, line and error. Use after code changes." --set "tools=Bash, Read, Grep"`
   then add `model: haiku` and `effort: low` to the frontmatter of `.claude/agents/test-runner.md` [cc:sub-agents] [cc:model-config].
4. Session habits: choose model and effort before the first message; `/compact` before a break longer than the cache lifetime; `/clear` between unrelated tasks [cc:costs].
5. API-key or cloud-provider users who often pause between turns: set `"promptCacheTtl": "1h"` in settings to give the main conversation a one-hour cache [cc:prompt-caching].
6. Team: in managed settings set `"availableModels": ["sonnet", "haiku"]` and `"maxEffortLevel": "high"`, add spend limits in your admin console or workspace, and turn on export with `CLAUDE_CODE_ENABLE_TELEMETRY=1` plus the exporter variables [cc:model-config] [cc:costs] [cc:monitoring-usage].

## Verify

- Lint: `python scripts/check.py .claude/agents/test-runner.md`.
- Test: ask Claude to run the tests through `test-runner`. Pass if only the failures come back to the main conversation and the run did not change the main session's model.
- Eval: pick five real tasks with a check (a test, a lint, a diff you can grade) and run each with `claude -p --effort low` and `--effort medium` in separate sessions using `--output-format json`, which reports `total_cost_usd` [cc:headless]. Compare cost against pass rate, and keep the lower level only where the pass rate holds.

## Pitfalls

- **Mid-session switch**: the next turn costs far more → each model has its own cache → set the model at session start and use a subagent for another one [cc:prompt-caching].
- **Ignored effort setting**: the level in user settings has no effect → top-level `effortLevel` there is ignored for the newest models → use `/effort`, which saves per model [cc:model-config].
- **Thinking switch that does nothing**: cost unchanged after turning thinking off → these models always think → lower effort instead [cc:model-config].
- **Cold compaction**: `/compact` after lunch is slow and expensive → the cache expired, so the summary rereads everything → compact before the break or `/clear` [cc:prompt-caching].
- **Opus by inheritance**: subagent spend jumps after you switch to Opus → subagents without `model` follow the session → set `model` in each definition [cc:costs].
- **Estimate taken as invoice**: `/usage` disagrees with the bill → figures are list-price estimates → reconcile, or set `modelPricing` [cc:costs].

## From practice

- Reconcile once: put a month of `/usage` and JSON `total_cost_usd` figures next to the real statement and record the ratio before you charge anyone for the work (B14 ch.10).
- Accumulated history, not output, is what grows: ten 500-token file reads add 5,000 tokens to every later call, so delegate bulk reads before they land in the main thread (B11 ch.17).
- Cap parallel agents at around ten or twelve and set a token budget per run before building any fan-out (B13 ch.49).
- When `/usage` shows a skill, plugin or MCP server above about 10% of the spend, make an explicit call on it: keep it, or switch it off for that type of task and turn it back on only when a task needs it (B19 ch.4).

## References

- cc:costs: `/usage`, cache line, plan breakdown, `modelPricing`, `/clear`, model choice, subagent `model: haiku`, thinking billed as output, org caps by setup, agent team cost.
- cc:prompt-caching: per-model and per-effort caches, TTL by sign-in method, compaction after a break, `promptCacheTtl`.
- cc:model-config: effort levels, resolution order, Claude Code defaults, `auto`, ignored `effortLevel`, `ultrathink`, thinking that can't be turned off, `availableModels`, `maxEffortLevel`, subagent `effort`.
- cc:sub-agents: subagent model order and the `model` field.
- cc:monitoring-usage: OpenTelemetry export of usage and cost metrics.
- cc:commands: `/cost` and `/stats` as aliases of `/usage`.
- cc:headless: `total_cost_usd` in `--output-format json` results.
- api:build-with-claude/effort: the API's default effort per model.
- blog:claude-model-and-effort-level-in-claude-code: context first, then effort versus model; when each is the fix.
- blog:lessons-from-building-claude-code-prompt-caching-is-everything: don't change models mid-session; use subagents.

Links: run python scripts/cite.py S17

## Further reading

- Build the Dreaming Loop: Obsidian + Claude Code, J Cook, ch.10 (what a scheduled loop costs; reconciling estimates).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.17 (token economics; history as the cost driver).
- Harness Engineering, Ian Johnson, ch.49 (capping fan-out before building a multi-agent topology).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.4 (a review threshold for components in /usage).
