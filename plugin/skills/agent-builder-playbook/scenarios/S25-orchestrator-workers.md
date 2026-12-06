---
id: S25
title: Build an orchestrator-worker or research system
audience: agent-builder
tags: [architecture, subagents, api, cost]
triggers: [multi-agent research system, orchestrator and subagents, coordinator agent, fan out to workers, lead agent, pass context to subagents, parallel research agents, hub and spoke agents, deep research agent, multi-pass review with several agents]
summary: A lead agent that splits work by context boundary, briefs each worker with objective, output format, tools and effort, runs independent pieces in parallel under hard caps, and verifies findings before it synthesises.
official_refs: [eng:multi-agent-research-system, blog:building-multi-agent-systems-when-and-how-to-use-them, blog:multi-agent-coordination-patterns, api:about-claude/models/optimizing-for-cost-and-intelligence, course:introduction-to-subagents, cc:agent-sdk/subagents, cc:sub-agents, cc:agents, api:managed-agents/multiagent-orchestration, api:managed-agents/budgets, cc:plugin-evals]
further_reading: [B16 ch.2, B13 ch.49, B19 ch.12]
verified_on: 2026-12-06
---
# Build an orchestrator-worker or research system

## You are here when

- "I want a lead agent that fans a research question out to parallel workers."
- Workers repeat each other's searches and still leave parts of the question uncovered.
- The lead spawns a crowd of subagents for a one-line factual question.
- Worker reports arrive as long transcripts and fill the lead's context.
- "Should the planner, coder, tester and reviewer each be their own agent?"
- The multi-agent version costs several times more and is not more accurate.

## Decide first

1. **Is the work parallel, and larger than one context window?** Default: if neither, stay with one agent and stop here (S21).
2. **Where do you cut the work?** Default: at context boundaries (independent research paths, components behind a clean interface, black-box verification), never by job title.
3. **Who runs the loop?** Default: subagents in Claude Code for repo work; `agents` in the Agent SDK for your own app; Managed Agents multiagent orchestration if you do not want to host it. Past a handful of workers per turn, use a dynamic workflow.
4. **Topology?** Default: hub and spoke. Workers report only to the lead.
5. **Who checks the findings?** Default: a verification subagent with written criteria, unless the orchestrator is the more capable model and checks the work itself.

## Recommended design

Multi-agent systems win by spending more tokens in parallel: in Anthropic's research system, token usage alone explained 80% of the variance on BrowseComp, and the cost was about 15 times the tokens of a chat [eng:multi-agent-research-system]. Against a single agent on the same task expect 3 to 10 times the tokens and often a longer total run; what you buy is thoroughness, not speed [blog:building-multi-agent-systems-when-and-how-to-use-them]. In Anthropic's platform measurements delegation came out ahead only for routine work with a long cost tail and for work bigger than one context window; on a dependent chain the orchestrator's model alone at lower effort won [api:about-claude/models/optimizing-for-cost-and-intelligence].

- **Split by context, not by role.** Keep a feature and its tests with the same agent. A planner, implementer, tester and reviewer chain spent more tokens coordinating than working [blog:building-multi-agent-systems-when-and-how-to-use-them].
- **Brief every worker as if it starts blank.** Each brief names the objective, the output format, which tools and sources to use, and where the task stops; short briefs such as "research the semiconductor shortage" led workers to duplicate each other [eng:multi-agent-research-system]. In the SDK the Agent tool's prompt string is the only channel from parent to subagent; the subagent sees neither the parent's history nor its tool results [cc:agent-sdk/subagents].
- **Put effort rules in the lead's prompt.** Anthropic's lead uses one agent and 3-10 tool calls for a simple fact, 2-4 subagents at 10-15 calls each for a comparison, and more than 10 subagents with split responsibilities only for complex research [eng:multi-agent-research-system].
- **Parallel on two levels.** The lead starts 3-5 workers at once and each worker calls 3 or more tools at once, which cut research time on complex queries by up to 90% [eng:multi-agent-research-system]. Unless the lead explicitly dispatches workers in parallel, they run one after another and you pay multi-agent cost without the speed [blog:multi-agent-coordination-patterns].
- **Workers return findings, not transcripts.** An output format in the worker's system prompt gives it a stopping point; add a section for obstacles so the lead does not rediscover them [course:introduction-to-subagents]. For large or structured output, the worker writes to storage and returns a reference [eng:multi-agent-research-system]. Every report lands in the lead's context and costs its tokens [cc:sub-agents].
- **Hub and spoke.** The lead routes whatever one worker learns that another needs. It is an information bottleneck by design; when workers must keep context across many assignments, move to agent teams, and when the flow is driven by events, to a message bus [blog:multi-agent-coordination-patterns].
- **Verify before you synthesise.** Give a verification subagent the artifact, explicit pass criteria and the tools to test it; without concrete criteria and negative tests it passes work after one or two checks [blog:building-multi-agent-systems-when-and-how-to-use-them]. For research answers, a final citation pass ties each claim to its source [eng:multi-agent-research-system] (S37).
- **Cap the tree in code.** The SDK caps nesting depth, concurrent subagents and total spend, subagents included [cc:agent-sdk/subagents]. Managed Agents delegates one level deep, allows at most 25 child threads at a time [api:managed-agents/multiagent-orchestration], and shares one session budget across all threads [api:managed-agents/budgets].
- **Cheaper workers where the split is clean.** On work larger than one window, an Opus-class orchestrator with Sonnet-class subagents cost about a third less than running the Opus-class model alone on each part, at about the same score [api:about-claude/models/optimizing-for-cost-and-intelligence].

Rejected: a role pipeline (planner, implementer, tester, reviewer), because each handoff loses context and coordination ate more tokens than the work [blog:building-multi-agent-systems-when-and-how-to-use-them]. If workers' findings must reach each other while they run, that is a shared-state design, not this one [blog:multi-agent-coordination-patterns].

**When not to use this.** Most coding tasks have fewer truly parallel pieces than research [eng:multi-agent-research-system]; keep coupled build work in one loop. One subagent for a verbose side task is enough when you only need context isolation [cc:sub-agents]. Worker failures, retries and partial results belong to S36; runs that last hours and must resume belong to S24.

## Build it

### In Claude Code

1. Create the worker: `python scripts/scaffold.py subagent --out . --set name=researcher --set "description=Researches one assigned sub-question and returns sourced findings. Use for each independent part of a research task; the brief must name the objective, sources and scope." --set "tools=Read, Grep, Glob, WebSearch, WebFetch"`. The description sits in the main agent's prompt and guides what the lead puts in each brief [course:introduction-to-subagents].
2. Replace the body's "What to return" with a fixed contract; subagents do not get `AskUserQuestion` [cc:sub-agents], so open questions travel back through the lead (S29):
   ```markdown
   ## What to return (nothing else)
   - FINDINGS: one line each: claim | source | confidence
   - NOT FOUND: what you looked for and where
   - OBSTACLES: failed tools, missing access, odd setup
   - QUESTIONS: choices only the user can make (the lead asks them)
   ```
3. Create the checker: `python scripts/scaffold.py subagent --out . --set name=verifier --set "description=Checks a finished artifact against the criteria in its brief and reports pass or fail per criterion. Use before any synthesis or hand-off." --set "tools=Read, Grep, Glob, Bash"`. Its body lists the criteria it must run in full and the inputs that must fail.
4. Ask for the fan-out explicitly, for example "Research billing, auth and export in parallel using separate researcher subagents, then have the verifier check the merged answer" [cc:sub-agents].
5. For dozens of workers or findings cross-checked against each other, use a dynamic workflow instead of turn-by-turn subagents [cc:agents].
6. Record the split, briefs and caps: `python scripts/scaffold.py design-doc --out . --set "title=Research lead and workers"`.

### With the API or Agent SDK

- **Agent SDK:** define workers in `agents`; Claude calls them through the Agent tool [cc:agent-sdk/subagents]. Cap the tree in the same options:
  ```python
  options = ClaudeAgentOptions(
      allowed_tools=["Read", "Grep", "Glob", "WebSearch", "WebFetch", "Agent"],
      agents={"researcher": AgentDefinition(
          description="Researches one assigned sub-question; use for each independent part.",
          prompt=RESEARCHER_PROMPT, tools=["WebSearch", "WebFetch", "Read"], model="sonnet")},
      env={"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1", "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "5"},
      max_budget_usd=5.0)
  ```
  Listing a tool in `tools` does not pre-approve it, so allow the workers' tools too; `maxTurns` on an `AgentDefinition` bounds one worker. Subagents start in the background, and Claude waits when its next step needs the report [cc:agent-sdk/subagents]. For dozens to hundreds of agents, the TypeScript SDK's `Workflow` tool moves the plan into a script [cc:agent-sdk/subagents].
- **Managed Agents:** set `"multiagent": {"type": "multiagent_20261001"}` on the lead, and list your worker agents in `subagents.predefined_agents`. To allow only those, set `inline_agents` to `{"type": "disabled"}` under both `subagents` and `workflows`, with at least one agent listed in each, or turn `workflows` off [api:managed-agents/multiagent-orchestration]. All threads share one sandbox, filesystem and vault credentials, so give each worker its own files [api:managed-agents/multiagent-orchestration]. Set a session budget [api:managed-agents/budgets].
- **Your own Messages API loop:** the lead splits the query into facets; your code runs one worker call per facet concurrently (for example with `asyncio.gather`), each with its own messages list and a small toolset, extracts the findings, and hands only those back to the lead to synthesise [blog:building-multi-agent-systems-when-and-how-to-use-them].

## Verify

- Lint: `python scripts/check.py .claude/agents/researcher.md .claude/agents/verifier.md`.
- Test: ask a question with three independent parts. Pass if the lead issues three delegations in one turn, each brief names objective, format and scope, no two workers run the same search, and the verifier runs before the answer. Then ask a single-fact question: pass if no worker spawns. In the SDK, count `tool_use` blocks named `"Agent"` (match `"Task"` too) and group worker messages by `parent_tool_use_id` [cc:agent-sdk/subagents].
- Eval: start with about 20 real queries and one LLM judge call per output scoring factual accuracy, citation accuracy, completeness, source quality and tool efficiency from 0.0 to 1.0 with a pass or fail [eng:multi-agent-research-system]. Run the same set through a single agent at lower effort and compare score and cost (S30). If the lead's instructions ship as a plugin skill, start from `python scripts/scaffold.py eval-case --out . --set name=three-part-research --set skill=research-lead --set "prompt=Compare refund rules, payout timing and dispute fees across our three payment providers"` and judge the gap to the no-plugin baseline [cc:plugin-evals].

## Pitfalls

- **Swarm for a simple fact**: a one-line question burns the budget → the lead has no effort rules → embed scaling rules in its prompt and cap concurrency and spend in code [eng:multi-agent-research-system] [cc:agent-sdk/subagents].
- **Overlapping workers**: duplicate searches and gaps → one-line briefs → objective, format, sources and boundary in every brief [eng:multi-agent-research-system].
- **Silent serial fan-out**: multi-agent cost, single-agent speed → nothing asked for parallel dispatch, so subagents ran one after another → ask for the fan-out explicitly [blog:multi-agent-coordination-patterns].
- **Rubber-stamp verifier**: passes after a couple of checks → "make sure it works" criteria → full suite, edge cases, inputs that must fail, an explicit must-run rule [blog:building-multi-agent-systems-when-and-how-to-use-them].
- **Flooded lead**: context fills with worker transcripts → no output format → a fixed return contract and references for large artifacts [course:introduction-to-subagents] [eng:multi-agent-research-system].

## From practice

- Give the coordinator four named jobs: decomposition, delegation, aggregation and error handling; when a run fails, say which one broke (B16 ch.2).
- Workers never message each other in a hub design: the lead copies what worker B needs from worker A into B's brief (B16 ch.2).
- Carry source, section and confidence with each finding. When two workers disagree, report the conflict or escalate; never average two figures into a third (B16 ch.2).
- A synthesis step that keeps searching should lose the search tool; rewording its prompt does not stop it (B16 ch.2).
- Add a second agent only when it needs its own working memory, its own refusal scope or its own tools; a hard task alone does not justify one (B13 ch.49).
- Set a concurrency cap (most teams run ten or twelve) and a per-run token budget at design time, and make the combiner a small agent that folds reports into one compressed summary rather than concatenating them (B13 ch.49).
- To rank many items by a fuzzy criterion such as severity or fit, give each worker one pair to compare and let winners advance, instead of asking a single prompt to sort the whole list (B19 ch.12).

## References

- eng:multi-agent-research-system: token usage drives results, ~15x cost, brief contents, effort scaling rules, two-level parallelism, artifacts by reference, citation pass, judge rubric, coding is less parallel.
- blog:building-multi-agent-systems-when-and-how-to-use-them: 3-10x tokens, thoroughness over speed, context-centric decomposition, verification subagent and early victory, parallel per-facet worker code.
- blog:multi-agent-coordination-patterns: orchestrator as bottleneck, sequential unless parallelised, when to move to teams, a message bus or shared state.
- api:about-claude/models/optimizing-for-cost-and-intelligence: when delegation pays; cheaper subagents on work larger than one window.
- course:introduction-to-subagents: output format as stopping point, obstacle reporting, description guides the brief.
- cc:agent-sdk/subagents: `agents` and `AgentDefinition`, prompt string as the only channel, depth, concurrency and spend caps, background default, detecting delegation, `Workflow` tool.
- cc:sub-agents: parallel research prompt, report cost to the main context, when one subagent is enough, no `AskUserQuestion` in subagents.
- cc:agents: dynamic workflows for many workers and cross-checked findings.
- api:managed-agents/multiagent-orchestration: `multiagent_20261001`, predefined and inline agents under `subagents` and `workflows`, one level, 25 child threads, shared sandbox and credentials.
- api:managed-agents/budgets: one budget shared across threads.
- cc:plugin-evals: `claude plugin eval` and the no-plugin baseline.

Links: run python scripts/cite.py S25

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.2 (agentic architecture and orchestration).
- Harness Engineering, Ian Johnson, ch.49 (multi-agent topology).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.12 (orchestration patterns, including pairwise ranking).
