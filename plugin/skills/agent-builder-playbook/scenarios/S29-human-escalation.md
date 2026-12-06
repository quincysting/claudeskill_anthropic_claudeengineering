---
id: S29
title: Escalate to humans and add approvals
audience: agent-builder
tags: [harness, permissions, security, api]
triggers: [human in the loop, approval before the agent sends pays or deletes, when should the agent escalate, ask the user for clarification, canUseTool, can_use_tool, AskUserQuestion, always_ask, hand off to a human, confidence threshold for review, review queue for agent actions, agent should not guess, approval fatigue]
summary: Approval gates on irreversible tool calls and explicit escalation triggers, wired through the Agent SDK permission flow and canUseTool, Managed Agents permission policies or a dedicated tool, with every request carrying what a reviewer needs to decide.
official_refs: [cc:permissions, cc:agent-sdk/permissions, cc:agent-sdk/user-input, cc:agent-sdk/custom-tools, cc:hooks, api:managed-agents/permission-policies, api:managed-agents/secure-deployment, blog:harnessing-claudes-intelligence, blog:building-effective-human-agent-teams, blog:claude-tag-guide-for-startups, api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations, cc:plugin-evals]
further_reading: [B16 ch.11, B16 ch.13, B04 ch.5, B04 ch.6, B03 ch.7]
verified_on: 2026-12-06
---
# Escalate to humans and add approvals

## You are here when

- "The agent must not send, pay or delete anything until a person says yes."
- "When should my agent hand off to a human instead of guessing?"
- The agent picks one reading of a vague request and builds everything on it.
- Reviewers click through approvals that show only a tool name and a raw command.
- An unattended run sat for hours waiting on an approval nobody saw.

## Decide first

1. **Which actions are irreversible or costly?** Default: sending outside the organization, moving money, deleting records and changing access need a person on every call; reads and changes you can undo inside the sandbox run without one.
2. **Is a person reachable during the run?** Default: an interactive app waits in the `canUseTool` callback; an unattended job defers the call and resumes the session once someone answers.
3. **Where does the loop run?** Default: with the Agent SDK, ask rules plus `canUseTool`; with Managed Agents, per-tool permission policies; in your own Messages API loop (S39), your code checks each call to a dedicated tool before executing it.
4. **What escalates besides a gated action?** Default: written triggers (a policy match, the user asks for a person, ambiguity the sources cannot settle, a step that keeps failing per S36), not the model's own confidence score alone.
5. **How much review can people absorb?** Default: every high-risk call plus a sample of the rest; track how often reviewers approve.

## Recommended design

A gate belongs to the harness, not the prompt: Claude Code enforces permission rules, and instructions in a prompt or CLAUDE.md do not change them [cc:permissions].

- **Gate by reversibility, at a typed tool.** A bash call gives the harness only a command string. Promote hard-to-undo actions into dedicated tools with typed arguments so the harness can intercept, gate, render and audit each one; reversibility is the usual test for which actions qualify [blog:harnessing-claudes-intelligence]. A tool that moves money gets a person on every call: `always_ask`, never `always_allow` or `auto` [api:managed-agents/secure-deployment].
- **Know the SDK order.** Each call passes hooks, deny rules, ask rules, the permission mode, allow rules, then your `canUseTool` callback. An ask rule reaches the callback even in `bypassPermissions`; a call approved earlier by an allow rule, `acceptEdits` or `bypassPermissions` never reaches it, so a check that must see every call belongs in a `PreToolUse` hook [cc:agent-sdk/permissions]. In TypeScript, a custom tool with `permission_policy: "always_ask"` cannot be approved by `allowedTools` [cc:agent-sdk/custom-tools].
- **Let the reviewer steer, not just block.** The callback returns allow, optionally with edited input, or deny with a message Claude reads and adapts to [cc:agent-sdk/user-input]. The callback may stay pending indefinitely. When a reply can take longer than your process should live, have a `PreToolUse` hook return `defer`: the turn ends with `stop_reason: "tool_deferred"`, and you resume the session with the decision later [cc:agent-sdk/user-input] [cc:hooks]. A `PermissionRequest` hook can page someone when approval is waiting [cc:agent-sdk/user-input].
- **Managed Agents: policy per tool.** Set `default_config.permission_policy` on a toolset and override single tools in `configs`. An `always_ask` call pauses the session with `stop_reason.type` `requires_action`; you answer each blocking event with `user.tool_confirmation`, `result` allow or deny, and an optional `deny_message`. Custom tools sit outside policies: your code decides [api:managed-agents/permission-policies]. `auto` is a server judgment, not a human checkpoint, and it counts end-user text you relay as your own instruction [api:managed-agents/secure-deployment].
- **Ask instead of guessing.** `AskUserQuestion` sends Claude's multiple-choice questions through the same callback [cc:agent-sdk/user-input]. In the system prompt, tell the agent to request missing details or a real example rather than guess, to say when it is unsure and tag the named owner, and to keep verified facts apart from inferences [blog:claude-tag-guide-for-startups]. Explicit permission to answer "I don't know" cuts invented answers [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations].
- **Make each request decidable, and spend attention carefully.** Show the exact input, the reason and the evidence. Coach the agent to batch its questions, restate key context and limit how many items reach one person [blog:building-effective-human-agent-teams]. A client that approves without showing anyone is the same as `always_allow` [api:managed-agents/secure-deployment].
- **Widen autonomy per task type, on evidence.** Review everything at first, record which task types the agent has earned, and widen scope after repeated successes [blog:building-effective-human-agent-teams]. The SDK lets a session start restrictive and change mode mid-run with `set_permission_mode()` [cc:agent-sdk/permissions].

Rejected: a system-prompt line such as "check with me before risky steps", or a confidence threshold as the only gate; neither is enforced [cc:permissions], and the model cannot see where your security boundary lies [blog:harnessing-claudes-intelligence].

**When not to use this.** A read-only agent, or one whose changes stay in a sandbox you can reset, needs no approvals: pair an allowlist with `dontAsk` so anything else is denied instead of prompted [cc:agent-sdk/permissions]. Defences against untrusted input are S31; retry and failure handling are S36.

## Build it

### With the API or Agent SDK

1. Record the policy: `python scripts/scaffold.py design-doc --out . --set "title=Approval and escalation policy"`. In Decisions, list every tool as allow, ask or deny, the named approver, and what the reviewer must see.
2. Put ask and deny rules in `.claude/settings.json`; the SDK reads them while the `project` setting source is on, as it is for default `query()` options [cc:agent-sdk/permissions]. MCP tools are named `mcp__<server>__<tool>` [cc:permissions]:
   ```json
   {"permissions": {
     "ask": ["mcp__billing__issue_refund", "mcp__mail__send_message", "Bash(git push *)"],
     "deny": ["mcp__billing__close_account"]}}
   ```
3. Answer in the callback. `review_queue`, `evidence_for` and `collect_answers` stand for your own code:
   ```python
   async def gate(tool_name, input_data, context):
       if tool_name == "AskUserQuestion":
           return await collect_answers(input_data)  # allow with questions plus answers
       decision = await review_queue.submit(tool_name, input_data, evidence_for(tool_name, input_data))
       if decision.approved:
           return PermissionResultAllow(updated_input=decision.edited_input or input_data)
       return PermissionResultDeny(message=f"Reviewer declined: {decision.reason}. Tell the user; do not retry.")

   options = ClaudeAgentOptions(can_use_tool=gate)
   ```
   In Python, follow the docs' pattern: stream the prompt and register a `PreToolUse` hook so the stream stays open for the callback [cc:agent-sdk/user-input].
4. Unattended runs: a `PreToolUse` hook returns `permissionDecision: "defer"` for gated tools. Store `deferred_tool_use` (id, name, input) from the result, notify the approver, then resume the session without a new prompt; the hook fires again and returns allow or deny. A prompt sent with the resume makes Claude answer without running the call [cc:hooks].
5. For escalations that are not tool calls, add a custom tool (for example `escalate_to_owner`) whose handler opens a ticket in your existing approval system [cc:agent-sdk/user-input].

### With Managed Agents

- Set policies per tool in the toolset's `configs`, which override `default_config` [api:managed-agents/permission-policies]. Start from the recommended table: `read`, `glob`, `grep` on `always_allow`; `bash`, `write`, `edit`, `web_fetch` on `auto`; `always_ask` on any tool whose changes cannot be undone outside the sandbox, and on `bash` if you relay end-user text. An agent that reads untrusted input keeps no writing or command tool on `always_allow`, the agent toolset's default [api:managed-agents/secure-deployment]. Leave data-changing MCP tools at their `always_ask` default and set read-only ones to `auto` per tool [api:managed-agents/permission-policies] [api:managed-agents/secure-deployment].
- On `session.status_idle` with `requires_action`, send one `user.tool_confirmation` per id in `stop_reason.event_ids` [api:managed-agents/permission-policies]. Alert on idle sessions, because a paused session waits indefinitely [api:managed-agents/secure-deployment].

### In Claude Code

Start from `python scripts/scaffold.py permissions --out .`, add the `ask` list above, and merge it into `.claude/settings.json`. Rules run deny, then ask, then allow, so an ask rule prompts even where a narrower allow rule matches [cc:permissions].

## Verify

- Lint: `python scripts/check.py .claude/settings.json` (fails on malformed ask, allow or deny rules).
- Test: with a callback that logs and denies, ask "Refund order 1234 and email the customer." Pass if the callback fires for the refund and the send, reads run without it, and Claude's next turn reports the refusal instead of trying another route. Then ask "Clean up the old accounts." Pass if it calls `AskUserQuestion` or asks which accounts, and touches nothing.
- Eval: keep two sets, must-escalate and must-proceed, and score escalation recall and false escalations separately from the callback log, not from the reply text. If the policy ships as a skill in a plugin, start from `python scripts/scaffold.py eval-case --out . --set name=ambiguous-cleanup --set skill=support-agent --set "prompt=Clean up the old customer accounts"`, grade on whether the question tool was called, and run `claude plugin eval .` [cc:plugin-evals].

## Pitfalls

- **Shadowed callback**: a gated tool runs with no prompt → its bare name is in `allowedTools`, or the mode is `acceptEdits` or `bypassPermissions`, which approve before the callback → drop the allow entry, add an ask rule, or move the check into a `PreToolUse` hook [cc:agent-sdk/permissions].
- **Silent denials in `dontAsk`**: the agent never asks and every gated call fails → `dontAsk` turns each prompt, `AskUserQuestion` included, into a denial → use `default` with a callback wherever a person can answer [cc:agent-sdk/permissions].
- **Workers that guess**: a delegated subagent picks a meaning instead of asking → `AskUserQuestion` is not available in subagents spawned through the Agent tool → have workers return open questions to the orchestrator, which asks (S25) [cc:agent-sdk/user-input].
- **Rubber-stamp client**: every pause clears within a second → the client approves without showing a person → that equals `always_allow`; render the call and log who decided [api:managed-agents/secure-deployment].
- **Overnight stall**: a run idles until morning → callbacks and paused sessions wait indefinitely and nobody was told → page from a `PermissionRequest` hook or an idle-session alert, or defer and resume [cc:agent-sdk/user-input] [api:managed-agents/secure-deployment].
- **Ignored defer**: a deferred tool runs anyway → `defer` is ignored when Claude makes several tool calls in one turn → keep the ask rule as the backstop [cc:hooks].

## From practice

- Route a case to human review on at least two signals: closeness to a decision threshold, a random 5-10% sample, grader disagreement, distance from known cases, and any safety flag, which always routes (B16 ch.11).
- Treat a self-reported confidence score as untrusted until it agrees with independently labelled outcomes; a mandatory approval stays mandatory even then (B16 ch.13).
- Give reviewers the request, the policy, the evidence, the proposed action, its risk category and the escalation reason; record each rejection reason and feed the case back into the eval set (B16 ch.13).
- Choose the fallback per risk tier before launch: low risk proceeds with an audit trail, high risk holds the action, and an unanswered request moves to a backup reviewer (B16 ch.13).
- Per task, write three lists: what the agent decides alone, what it escalates to a named role, and what is forbidden. An escalation states the decision, the options, their trade-offs and a recommendation, and its outcome is kept for similar cases (B04 ch.6).
- For an irreversible job, limit the authorised output to a plan with an impact assessment and approve execution as a separate step (B04 ch.5).
- Promote each agent through four stages, from observing and reporting, to recommending, to acting with notification, to acting alone within bounds, only as it proves reliable (B03 ch.7).

## References

- cc:permissions: rules enforced by Claude Code, not the prompt; deny, ask, allow order; MCP rule names.
- cc:agent-sdk/permissions: SDK evaluation order, modes, `dontAsk`, ask rules from settings, `set_permission_mode()`.
- cc:agent-sdk/user-input: `canUseTool` allow and deny results, `AskUserQuestion`, pending callbacks, `PermissionRequest` notifications, subagent limitation.
- cc:agent-sdk/custom-tools: `permission_policy: "always_ask"` on custom tools.
- cc:hooks: `defer`, `tool_deferred`, `deferred_tool_use` and resume; single-call condition.
- api:managed-agents/permission-policies: policy types, `configs`, `requires_action`, `user.tool_confirmation`, custom tools outside policies.
- api:managed-agents/secure-deployment: recommended policy per tool, money-moving tools, `auto` is not a checkpoint, paused sessions wait.
- blog:harnessing-claudes-intelligence: dedicated typed tools for gating; reversibility as the criterion.
- blog:building-effective-human-agent-teams: scarce human attention; autonomy earned per task type.
- blog:claude-tag-guide-for-startups: ask instead of guessing, tag the owner when unsure, separate verified from inferred.
- api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations: permission to say "I don't know".
- cc:plugin-evals: `claude plugin eval` and graders that check which tool was called.

Links: run python scripts/cite.py S29

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.11 (routing cases to human review) and ch.13 (human-in-the-loop patterns, reviewer packets, escalation tools).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.5 (plan-only output for irreversible tasks) and ch.6 (autonomy envelope, escalation requests).
- Agentic AI + Zero Trust: A Guide for Business Leaders, Josh Woodruff, ch.7 (the autonomy progression).
