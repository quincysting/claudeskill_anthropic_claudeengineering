---
id: S38
title: Choose a model and effort level for each step
audience: agent-builder
tags: [cost, api, evals, architecture]
triggers: [which Claude model, Opus Sonnet or Haiku, effort parameter, output_config effort, adaptive thinking, extended thinking, budget_tokens, upgrade to the new model, model routing, advisor tool, breaking changes between models, cheap model for easy steps, 400 error after model upgrade, prefill not supported, temperature rejected]
summary: A starting model chosen capability-first or efficiency-first, an effort sweep on your own eval before any model change, full model IDs pinned in config, a breaking-change check before every swap, and a second model only when it beats the single model's cost curve.
official_refs: [api:about-claude/models/choosing-a-model, api:about-claude/models/optimizing-for-cost-and-intelligence, api:build-with-claude/effort, api:build-with-claude/thinking, api:models/overview, api:about-claude/models/migration-guide, api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:agents-and-tools/tool-use/define-tools, api:agents-and-tools/tool-use/advisor-tool, api:about-claude/pricing]
further_reading: [B16 ch.11, B12 ch.9, B13 ch.39]
verified_on: 2026-12-06
---
# Choose a model and effort level for each step

## You are here when

- "Which Claude model should my agent use?"
- "Is it cheaper to drop to a smaller model or to lower effort on the bigger one?"
- "We moved to the new model and requests now return 400."
- "Should a cheap model handle the easy steps and a strong one the hard ones?"
- "What does the effort parameter do, and what is the default?"
- "Costs changed after the upgrade although the prompts didn't."

## Decide first

1. **Capability-first or efficiency-first?** Default: capability-first for complex agentic work; efficiency-first for high-volume, latency-bound tasks you can check.
2. **Effort or model first?** Default: effort. Sweep it on the current model before pricing another one.
3. **One model or two?** Default: one, tuned. Add an advisor or orchestrator only when the pair beats the single model's score-against-spend curve on your eval.
4. **How is the model named in code?** Default: the full model ID from the models overview, held in config, with the eval rerun on every change.
5. **Can outputs be checked automatically?** Default: if yes, run at the cheaper setting and retry only the failed cases at a higher level.

## Recommended design

- **Start from a documented baseline.** The model guide describes two starts: efficiency-first (the smallest model, upgrading only for proven gaps) and capability-first (the strongest model for the task, then lower effort or a smaller model as the workflow matures, and the top tier only if `xhigh` or `max` still falls short) [api:about-claude/models/choosing-a-model]. It currently says most workloads start on Opus 5.5 [api:about-claude/models/choosing-a-model], and the cost guide starts agent workloads there at the default `medium` [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Compare cost per completed task, not per token** [api:about-claude/models/optimizing-for-cost-and-intelligence]. Claude 4.7 and later use a tokenizer that produces about 30% more tokens for the same text, so recount prompts when you migrate [api:about-claude/pricing].
- **Tune effort before switching models.** Effort trades intelligence for latency and cost inside one model and is often the better lever [api:about-claude/models/choosing-a-model]. Set it in `output_config.effort`: `low`, `medium`, `high`, `xhigh`, `max`, though not every model that supports `max` supports `xhigh` [api:build-with-claude/effort]. The API default is `high`, or `medium` on Opus 5.5 and Haiku 5.5 [api:build-with-claude/effort]; Claude Code's own effort settings are S17. Run a fresh sweep on your evals instead of carrying settings over, and at `xhigh` or `max` set a large `max_tokens`, the hard cap on thinking plus text [api:build-with-claude/effort]. A new top-level effort value can invalidate the prompt cache [api:build-with-claude/thinking], so hold it constant within a conversation or, where supported, switch with a per-message `output_config`, which keeps the cache [api:build-with-claude/effort].
- **Control thinking through effort.** Claude 5-era models think adaptively with no `thinking` field; `"enabled"` with `budget_tokens` returns 400 on them and on Opus 4.8 and 4.7, and `"disabled"` returns 400 on Fable and Mythos 5.x, Opus 5.5 and Sonnet 5.5, whose lowest setting is `between_tools` [api:build-with-claude/thinking]. The SDK requires streaming when `max_tokens` is above 21,333 [api:build-with-claude/thinking].
- **Check breaking changes before every swap.** Read the target model's migration guide [api:about-claude/models/migration-guide]. Three changes break older agent code: a prefilled final assistant turn returns 400 on Claude 4.6 and later, so use structured outputs or system prompt instructions [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]; `tool_choice` of `any` or `tool` returns 400 on Fable 5.2, Mythos 5.2, Opus 5.5, Sonnet 5.5, Fable 5.1 and Mythos 5.1, so use `auto` with strict tool use or structured outputs [api:agents-and-tools/tool-use/define-tools]; non-default `temperature`, `top_p` or `top_k` return 400 on Claude 5-era models and Opus 4.8 and 4.7, and from API version `2026-10-21` any value of them returns 400 on every model [api:build-with-claude/thinking].
- **Pin the ID.** Each Claude API model ID names a fixed snapshot, including the dateless IDs from the 4.6 generation onward; for older models the alias resolves to a dated ID [api:models/overview]. Keep the full ID in config so a change is a reviewed diff with an eval run.
- **Add a second model only when measured.** Tune one model first and build a pairing only if it beats that model's whole curve of score against spend [api:about-claude/models/optimizing-for-cost-and-intelligence]. The advisor tool (`advisor_20260301`, beta) lets an executor consult a stronger model inside one request, billed at the advisor's rates, with `max_uses` as a per-turn cap [api:agents-and-tools/tool-use/advisor-tool]. It helps only when the executor actually consults, and its definition adds about 1,000 prompt tokens per request [api:about-claude/models/optimizing-for-cost-and-intelligence]. An orchestrator with cheaper workers came out ahead only for routine work with a long cost tail or work larger than one context window [api:about-claude/models/optimizing-for-cost-and-intelligence]. When outputs are checkable, running at `low` and re-running failures at `high` cost about 40% less than running everything at `high`, at the same pass rate [api:about-claude/models/optimizing-for-cost-and-intelligence].

Rejected: choosing by reputation or carrying settings over from the old model. Defaults and calibration change per model (Opus 5.5 defaults one level below Opus 5) [api:build-with-claude/effort], and prompts written for an older model can cost more on a newer one until audited [api:about-claude/models/optimizing-for-cost-and-intelligence].

**When not to use this.** A low-volume, single-call task with a clear check: pick the efficiency-first model, test a few dozen cases, and stop. Claude Code model and effort settings are S17; caching, batching and other cost levers are S32; building the eval itself is S30.

## Build it

### With the API or Agent SDK

1. Record the decision: `python scripts/scaffold.py design-doc --out . --set "title=Model and effort per step"`. List each step, its check, and its latency and cost budget.
2. Ceiling run: the strongest candidate at its default effort over your eval set (S30); record pass rate and cost per completed task from `usage`.
3. Effort sweep, each level in fresh conversations:
   ```python
   for effort in ["low", "medium", "high"]:
       for task in eval_tasks:
           resp = client.messages.create(model=MODEL_ID, max_tokens=16000,
                                         output_config={"effort": effort},
                                         tools=task.tools, messages=task.messages)
           record(effort, task, resp.usage, grade(task, resp))
   ```
   Then run the next model down at its best level and compare cost per completed task.
4. Let Claude Code search for you: `/claude-api cost-optimize` profiles where tokens go, then `/claude-api hillclimb` in the directory that holds your eval searches model and effort settings [api:about-claude/models/optimizing-for-cost-and-intelligence].
5. Per-step routing: keep a table of step type to model ID and effort in config. Add an advisor only after the sweep shows a gap, and log how often the executor consults it.
6. Before any swap: change the ID in one place, grep the code for `tool_choice`, `thinking`, `temperature`, `top_p`, `top_k` and prefilled assistant turns, then rerun the full eval.

## Verify

- Lint: the API has no config file for `check.py`; for an Agent SDK app with project settings or skills, run `python scripts/check.py .claude`.
- Test: send one request to the new model ID with your production `tools`, `tool_choice`, `thinking` and sampling settings and any prefill. Pass if nothing returns 400 and `usage` shows the expected token counts.
- Eval: run the baseline configuration twice to see run-to-run noise, then the candidate on the same tasks. Adopt it only if the pass rate stays within that noise and cost per completed task falls [api:about-claude/models/optimizing-for-cost-and-intelligence].

## Pitfalls

- **Settings carried over**: quality or cost shifts after an upgrade → defaults and effort calibration differ per model → fresh sweep [api:build-with-claude/effort].
- **Prefill 400**: requests fail on newer models → a prefilled assistant turn is rejected from Claude 4.6 on → structured outputs or system instructions [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Forced tool 400**: `tool_choice` `any` or `tool` fails → rejected on the newest models → `auto` with strict tool use [api:agents-and-tools/tool-use/define-tools].
- **Sampling 400**: a `temperature` left in config breaks the call → non-default sampling values are rejected → remove them [api:build-with-claude/thinking].
- **Budget 400**: `budget_tokens` fails → manual thinking budgets are rejected on Claude 5-era models → adaptive thinking plus effort [api:build-with-claude/thinking].
- **Silent advisor**: cost rises with no gain → the executor rarely consults → measure the consult rate and drop the pairing if it stays low [api:about-claude/models/optimizing-for-cost-and-intelligence].

## From practice

- Effort is the cheapest quality lever, and lowering it can also lower care: rerun the safety-relevant cases whenever you cut effort (B16 ch.11).
- Pin exact model versions in CI, production and LLM judges, and treat an upgrade as a code change that goes through CI (B12 ch.9).
- Route per step with a static table keyed by step type, kept as reviewable data; when a validator fails, retry that step one model up and pass the failure reason forward (B13 ch.39).

## References

- api:about-claude/models/choosing-a-model: efficiency-first versus capability-first, effort as the first lever, the default starting model.
- api:about-claude/models/optimizing-for-cost-and-intelligence: cost per completed task, start at default effort, combine models only past the single-model curve, advisor and orchestrator results, re-run failures, prompt audits, `/claude-api` commands, noise.
- api:build-with-claude/effort: `output_config.effort`, levels, defaults per model, fresh sweeps, `max_tokens`, per-message effort that keeps the cache.
- api:build-with-claude/thinking: adaptive thinking, `budget_tokens` and `"disabled"` errors, sampling parameter errors, streaming above 21,333 `max_tokens`, effort changes invalidating the cache.
- api:models/overview: model IDs are pinned snapshots.
- api:about-claude/models/migration-guide: per-model migration guides.
- api:build-with-claude/prompt-engineering/claude-prompting-best-practices: prefill rejected from Claude 4.6 on and the alternatives.
- api:agents-and-tools/tool-use/define-tools: forced `tool_choice` rejected on the newest models.
- api:agents-and-tools/tool-use/advisor-tool: `advisor_20260301`, beta, advisor billing, `max_uses`.
- api:about-claude/pricing: tokenizer change from Claude 4.7.

Links: run python scripts/cite.py S38

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.11 (effort before model tier; re-measuring after changes).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.9 (pinning versions in CI and production).
- Harness Engineering, Ian Johnson, ch.39 (per-step routing and the escalation ladder).
