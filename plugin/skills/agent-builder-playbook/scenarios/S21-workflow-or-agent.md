---
id: S21
title: Decide workflow versus agent and pick a pattern
audience: agent-builder
tags: [architecture, workflow, harness, subagents, api]
triggers: [agent or workflow, which agent pattern, one agent or several, do I need multi-agent, prompt chaining, routing, orchestrator or router, evaluator-optimizer, architecture for my AI feature, design an AI system with Claude, turn this business process into an agent, agentic architecture]
summary: Every part of the system placed, step by step, on the ladder (code, one model call, a workflow pattern, one bounded agent loop, several agents) and recorded in a design doc with the rejected alternative and a measured baseline.
official_refs: [eng:building-effective-agents, blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them, blog:building-multi-agent-systems-when-and-how-to-use-them, blog:multi-agent-coordination-patterns, blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop, cc:agent-sdk/overview, api:managed-agents/overview, api:agents-and-tools/tool-use/tool-runner, api:agents-and-tools/tool-use/tool-search-tool, cc:workflows, cc:agents, cc:plugin-evals]
further_reading: [B16 ch.8, B13 ch.34]
verified_on: 2026-12-06
---
# Decide workflow versus agent and pick a pattern

## You are here when

- "Should this be an agent or a workflow?"
- "We want to turn our claims (or support, or onboarding) process into an agent."
- A draft design has a router, a planner, five specialist subagents and an orchestrator, and nothing has been measured yet.
- "Which pattern do I need: chaining, routing, orchestrator, evaluator?"
- The prototype agent is slow and expensive on a task whose steps never change.
- Every team wants to ship its own subagent into the product's agent.

## Decide first

1. **Are the steps known before the input arrives?** Default: decide per step. A step whose successor does not depend on its result belongs on a fixed code path; only steps whose next move depends on what was just found go in a loop.
2. **Does one call with retrieval and examples meet the target?** Default: build that first, and stop there if it passes.
3. **What is the measurable target?** Default: pass criteria and about ten golden tasks written before any pattern is chosen (S30).
4. **Is there a constraint only several agents solve: context pollution, parallel search of a large space, or tools and instructions that conflict?** Default: no; use one agent loop with skills and tools.
5. **Who runs the loop?** Default: your own code with the Messages API for a short loop inside your app (S39); the Agent SDK when you want Claude Code's tools, permissions and sessions in your process (S33); Managed Agents for long or asynchronous runs without your own infrastructure.

## Recommended design

The line between the two is control: a workflow sends the model and its tools down code paths you wrote, while an agent decides its own steps and tool calls [eng:building-effective-agents]. Agentic systems buy task performance with latency and cost, and for many applications a single well-optimized call with retrieval and in-context examples is enough [eng:building-effective-agents]. Place each step on the ladder separately, rather than the system as a whole, and stop at the first rung that meets the target:

1. **Code.** Mechanical work such as building payloads, parsing streams, or a lookup that is almost always needed stays in code, often inside a tool the model calls [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop].
2. **One model call**, with retrieval, tools and examples [eng:building-effective-agents].
3. **A workflow**, when the subtasks are fixed. Chaining makes each call easier and allows code gates between calls; routing classifies the input and sends it to a specialized prompt, toolset or model; parallelization runs sections or votes and aggregates in code; evaluator-optimizer loops a generator and a critic when criteria are clear and refinement measurably helps [eng:building-effective-agents]. Default to sequential, go parallel only for independent subtasks where latency is the bottleneck, and add an evaluator only when you can measure the gain. Before splitting, try the pipeline as one agent with the steps written in its prompt [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them].
4. **One agent loop**, when the number of steps cannot be predicted and no fixed path fits. It needs ground truth from tools at every step, a stop condition such as an iteration cap, and testing in a sandbox [eng:building-effective-agents]. Build it as one model and one context window, with turn and cost limits in the harness, procedures in skills, hard limits such as validation and approval gates inside tools, and skills and tools disclosed progressively; a single agent with skills often beat both one giant prompt and a subagent design on quality, cost and latency [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop]. Defer tool loading with tool search once there are 10 or more tools or definitions pass 10k tokens [api:agents-and-tools/tool-use/tool-search-tool].
5. **Several agents**, only for context protection, parallel exploration or specialization. Expect roughly 3 to 10 times the tokens of a single agent; parallel agents add thoroughness more than speed [blog:building-multi-agent-systems-when-and-how-to-use-them]. Split by context boundary, never by job title: teams that gave planning, execution, review and iteration each their own agent dropped detail with every handover and burned more tokens on coordination than on the task [blog:building-multi-agent-systems-when-and-how-to-use-them]. Start with orchestrator-subagent (S25); use generator-verifier for quality-critical output with explicit criteria, agent teams when workers must keep context across many steps, a message bus when the steps emerge from events, shared state when agents build on each other's findings [blog:multi-agent-coordination-patterns].

Patterns nest: an evaluator-optimizer can run several evaluators in parallel, and a sequential chain can fan out at one stage [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them].

Rejected: the org-chart design, one subagent per team under an orchestrator. It loses detail at every handoff, grows a system prompt of conflicting rules and locally tuned evals, adds latency, and kept newer models from taking on more work [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop].

**When not to use this.** If one prompt already passes its evals, ship it and skip the design doc. Stop at a workflow when the steps are fixed; an agent loop there only adds cost and variance. Once the pattern is chosen, the runtime work lives elsewhere: long runs in S24, orchestrator-workers in S25, approvals in S29, failures in S36.

## Build it

### With the API or Agent SDK

1. Start the record: `python scripts/scaffold.py design-doc --out . --set "title=Claims intake: workflow or agent"` writes `docs/agent-design.md`. In Decisions, add one row per step: the step, its rung (code, call, named workflow pattern, agent loop, several agents), the evidence, and the rung you rejected.
2. Write the target first: pass criteria plus about ten golden tasks; a set that small is enough to start [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop]. Full eval design is S30.
3. Measure a baseline: the single call, then one agent with the steps in its prompt. Record both scores so you can tell later whether a workflow helped [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them].
4. Climb one rung only where the baseline fails, and write the failure in the doc. Typical mapping: if one call does too much and skips steps, chain; if input categories hurt each other, route; if independent subtasks are slow, parallelize; if drafts fall below a bar you can state, use evaluator-optimizer; if subtasks are unknown until the input is read, use orchestrator-workers (S25); for open-ended work with tool feedback, use an agent loop.
5. For a workflow, the path is your code: one Messages API call per step with its own prompt, a code check as the gate between steps, and a fallback and retry rule per step [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them]. Error handling across steps is S36.
6. For an agent loop, pick who runs it [cc:agent-sdk/overview]:
   - Your app, your loop: call the API from a client SDK and write the loop, or let the beta tool runner drive it; it stops when Claude stops asking for tools or at `max_iterations` if you set one [api:agents-and-tools/tool-use/tool-runner]. Details in S39.
   - Claude Code's built-in tools, permissions, sessions and hooks inside your own process: the Agent SDK (S33).
   - Minutes-to-hours or asynchronous tasks with no loop, sandbox or tool layer of your own: Managed Agents, a hosted harness with sessions in a cloud or self-hosted sandbox [api:managed-agents/overview]. Bounds and resume are in S24.
7. Add agents only when an eval shows the constraint from Decide first 4, and record which one in the doc.

### In Claude Code

The same ladder applies to work you run in Claude Code. The deciding question is who holds the plan: with skills, subagents and agent teams Claude decides turn by turn and results land in a context window; a dynamic workflow is a script the runtime executes, sized for dozens to hundreds of agents per run and resumable in the same session [cc:workflows]. Use a skill for a procedure Claude should follow, a subagent for a side task that would flood the main conversation, and a workflow when the orchestration itself should be repeatable code [cc:workflows] [cc:agents]. Agent teams are experimental and off by default [cc:agents].

## Verify

- Lint: if the procedures ship as a Claude Code skill, scaffold it with `python scripts/scaffold.py skill --out .claude/skills --set name=claims-intake --set "what=Triages an expense claim against the claims policy and routes it to approve, reject or human review" --set "when=a claim, receipt or reimbursement request needs triage"` and run `python scripts/check.py .claude/skills/claims-intake`. check.py does not read the design doc itself.
- Test: run the golden tasks against the baseline and the chosen design, each more than once. Compare which tasks flipped, not only the totals; one folded design cut latency but broke a task that had been passing, because the main agent answered without consulting the specialist [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop]. Pass if the chosen rung beats the baseline on the written criteria within the cost and latency limits in the doc.
- Eval: cover each sequence of agents that production calls back to back with its own task, and each rule the agent may never break with another [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop]. If the procedures ship as a skill in a plugin, start from `python scripts/scaffold.py eval-case --out . --set name=missing-receipt --set skill=claims-intake --set "prompt=A 4800 dollar claim arrived without a receipt. Triage it."`, run `claude plugin eval .`, and read the difference between the WITH and W/OUT scores [cc:plugin-evals].

## Pitfalls

- **Agent by default**: slow, costly, run-to-run variance on a process that never changes → a loop chosen because it sounds capable → move the known steps into code and keep the loop for the open-ended step [eng:building-effective-agents].
- **Telephone-game split**: more tokens spent coordinating than working, details lost at each handoff → agents divided by job type → divide by context; the agent that writes a feature also writes its tests [blog:building-multi-agent-systems-when-and-how-to-use-them].
- **Org-chart agents**: overlapping subagents, a patchwork system prompt, evals nobody owns end to end → one subagent per team → teams own skills and tools; one small central team owns the system prompt and the end-to-end eval [blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop].
- **Endless refinement**: the evaluator keeps finding small issues while quality has stopped improving → no stopping rule → set a maximum iteration count and a quality threshold before building, with a fallback such as returning the best attempt with caveats or escalating to a person (S29) [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them] [blog:multi-agent-coordination-patterns].
- **No baseline**: nobody can say whether the workflow beat one call → the pattern was built before the simple version was scored → score the single call and the one-agent version first and keep both numbers in the design doc [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them].
- **No aggregation rule**: parallel branches disagree and nothing resolves them → fan-out built first → choose majority vote, averaged confidence or deference to the specialist before building it [blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them].

## From practice

- Stage accuracies multiply when failures are independent: 95 percent per stage leaves about 77 percent after five stages. Work out the per-stage target as the end-to-end target raised to one over the stage count, and add a verification gate where that target is out of reach (B16 ch.8).
- Climb a tier only on evidence: thresholds written, the current tier's levers (prompt, retrieval, tools, model, effort, caching) tried and logged, the next tier prototyped and compared, and a rollback metric named (B16 ch.8).
- Split a step when the symptom is dropped subtasks or quality falling as more requirements pile into one call; when a single requirement or the format is wrong, fix the prompt instead (B16 ch.8).
- Make the decision record name the business ask, the pattern, the alternatives rejected, the deciding metric and the risk boundary that needs review to move; such a record keeps a bounded workflow from being quietly swapped for a general agent (B16 ch.8).
- At every nesting level ask whether the next step depends on the last result. If not, it is a fixed graph and the model works inside a node; a model-chosen branch is still fixed if every target lies downstream. If it does, it is a loop and needs a bound (B13 ch.34).
- Push fixed structure as deep as it will go and wrap model judgement only around the steps that cannot do without it (B13 ch.34).

## References

- eng:building-effective-agents: workflow versus agent by control, simplest solution first, one optimized call is often enough, the five workflow patterns and when each fits, agent prerequisites and stop conditions.
- blog:common-workflow-patterns-for-ai-agents-and-when-to-use-them: sequential first, parallel and evaluator-optimizer conditions, try one agent first, single-agent baseline, aggregation rule, stopping criteria, per-step fallback, nesting.
- blog:building-multi-agent-systems-when-and-how-to-use-them: the three reasons for multiple agents, 3-10x token cost, thoroughness over speed, context-centric decomposition.
- blog:multi-agent-coordination-patterns: five coordination patterns, start with orchestrator-subagent, iteration caps with a fallback.
- blog:building-agents-when-to-fold-subagents-into-your-main-agent-loop: single loop with skills and progressive disclosure, code for mechanical parts, org-chart failure modes, ten golden tasks, compare flipped tasks, one task per production chain.
- cc:agent-sdk/overview: Client SDK, Agent SDK and Managed Agents compared by who runs the loop.
- api:managed-agents/overview: hosted harness, cloud or self-hosted sandbox, suited to long-running and asynchronous work.
- api:agents-and-tools/tool-use/tool-runner: the beta tool runner drives the loop and stops at `max_iterations`.
- api:agents-and-tools/tool-use/tool-search-tool: use tool search at 10 or more tools or over 10k tokens of definitions.
- cc:workflows: who holds the plan in skills, subagents, agent teams and workflows; workflow scale and resume.
- cc:agents: choosing a Claude Code parallelism approach; agent teams experimental and off by default.
- cc:plugin-evals: `claude plugin eval` and the WITH versus W/OUT baseline.

Links: run python scripts/cite.py S21

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.8 (solution design: the pattern ladder, escalating on evidence, decision records, compounding stage accuracy).
- Harness Engineering, Ian Johnson, ch.34 (DAG versus loop).
