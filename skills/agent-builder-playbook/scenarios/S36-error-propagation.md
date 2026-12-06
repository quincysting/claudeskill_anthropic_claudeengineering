---
id: S36
title: Propagate errors across agents without losing work
audience: agent-builder
tags: [harness, subagents, debugging, api]
triggers: [subagent failed silently, error handling in a multi-agent system, retry strategy for agents, tool errors, is_error, agent crashed mid-task, keep partial results, propagate failures to the orchestrator, dead-letter queue for agents, resume from the failure, error_max_turns, empty success from a worker]
summary: Failures that travel as data, from instructive is_error tool results to a worker report with an explicit status, so transient faults are retried with a cap, permanent ones reach the orchestrator with partial work intact, and a crashed run resumes instead of restarting.
official_refs: [api:agents-and-tools/tool-use/handle-tool-calls, api:agents-and-tools/tool-use/tool-runner, cc:agent-sdk/custom-tools, api:build-with-claude/handling-stop-reasons, cc:agent-sdk/agent-loop, cc:agent-sdk/sessions, cc:agent-sdk/subagents, cc:workflows, cc:headless, api:managed-agents/multiagent-orchestration, eng:multi-agent-research-system, eng:writing-tools-for-agents, blog:building-multi-agent-systems-when-and-how-to-use-them]
further_reading: [B04 ch.17, B16 ch.6, B16 ch.10, B13 ch.34, B13 ch.35]
verified_on: 2026-12-06
---
# Propagate errors across agents without losing work

## You are here when

- A subagent failed, returned nothing, and the orchestrator wrote a confident summary anyway.
- One flaky tool makes the agent retry the same call until the budget is gone.
- A run crashed two hours in and the only recovery is starting over.
- Your loop reads `result` and blows up because the run ended on a limit.
- You cannot tell from the final answer which items were covered and which were skipped.

## Decide first

1. **Transient or permanent?** Default: rate limits, overload, network drops and stalls get a capped retry; bad input, missing permission and policy refusals go upstream with the reason and are never resent unchanged.
2. **What does a failing worker hand back?** Default: an explicit status (`complete`, `partial`, `failed`), what it covered, what it could not, and why; never an empty success.
3. **Resume or restart?** Default: resume the session or subagent from where it stopped; restart only when its state is known to be bad.
4. **Who decides on a permanent failure?** Default: the orchestrator (redo, route around, or report the gap). A person only when the step cannot be retried safely; wire that through S29.
5. **Loop bounds themselves?** Default: set them as S24 describes; this card covers what happens when one trips.

## Recommended design

In an agent, a small failure changes the trajectory, and starting over is slow and frustrates users; Anthropic's research system instead resumes from the failure point, tells the agent which tool is failing so it can adapt, and adds deterministic retries and regular checkpoints [eng:multi-agent-research-system]. The design below does the same in four layers; each turns a failure into data the next layer can act on.

- **Tool failures are tool results.** When a client tool throws or the call is invalid, return a `tool_result` with `is_error: true` and a message that names the fault and the next move, not "failed" [api:agents-and-tools/tool-use/handle-tool-calls]. Error text steers the agent the way a prompt does, so write it as an instruction, not a code or a traceback [eng:writing-tools-for-agents]. Claude may call the tool again after an error, so your loop owns the retry cap [api:agents-and-tools/tool-use/handle-tool-calls]. The tool runner and the Agent SDK's in-process tools already turn an uncaught exception into an error result with the exception message and no stack trace; catch it yourself when that message does not say how to recover [api:agents-and-tools/tool-use/tool-runner] [cc:agent-sdk/custom-tools]. Server tools are different: you send no `is_error`, and the error arrives inside their result block [api:agents-and-tools/tool-use/handle-tool-calls].
- **Every exit from the model loop gets a branch.** A `stop_reason` arrives on a successful response; an HTTP 4xx or 5xx is the real error [api:build-with-claude/handling-stop-reasons]. Continue on `tool_use`, treat `max_tokens` and `model_context_window_exceeded` as truncated output, send the content back on `pause_turn`, move a `refusal` to a fallback model after reading `stop_details`, and keep a default branch for values you did not list [api:build-with-claude/handling-stop-reasons].
- **Agent SDK runs end in a typed result.** Branch on the `ResultMessage` subtype: `success`, `error_max_turns`, `error_max_budget_usd`, `error_during_execution`, `error_max_structured_output_retries`. Only `success` carries `result`; every subtype carries `session_id`, `num_turns` and cost, so you can resume and account even after a failure [cc:agent-sdk/agent-loop]. After `error_max_turns` or `error_max_budget_usd`, resume the same session with a higher limit [cc:agent-sdk/sessions].
- **Worker failures reach the orchestrator as an explicit status.** A subagent stopped by its `maxTurns` returns output marked partial and can be resumed by session and agent ID [cc:agent-sdk/subagents]. In a Claude Code dynamic workflow, `agent()` resolves to `null` when stopped or after an unrecoverable API error; inside `parallel()` or `pipeline()` the run carries on with `null` in that slot, and an awaited call ends the run [cc:workflows]. Treat a `null` or a non-complete status as a coverage gap and report it. Anthropic's example instruction for Managed Agents workflow runs says the same: a failed worker does not sink the run, and the final answer lists what was not covered [api:managed-agents/multiagent-orchestration]. The bundled `/deep-research` workflow marks a claim unverified, not refuted, when its checker hit a rate limit or API error [cc:workflows].
- **Retries are capped and carry the last failure forward.** Anthropic's verify-and-retry example stops after three attempts, appends the previous failure reason to the next attempt, and raises when the cap is hit [blog:building-multi-agent-systems-when-and-how-to-use-them].

Rejected: one try/except around the whole run that starts again from zero. It discards finished work and repeats side effects, and it is the full restart that Anthropic's design avoids [eng:multi-agent-research-system].

**When not to use this.** A single model call or a short single-agent loop needs only instructive `is_error` results and the `stop_reason` branches; skip the worker status contract until there is a worker. Pick the bounds in S24 and the worker brief in S25.

## Build it

### With the API or Agent SDK

1. Record the decisions: `python scripts/scaffold.py design-doc --out . --set "title=Error propagation for the research agent"`. List each tool and worker with its transient and permanent failure classes and the retry cap for each.
2. Wrap every client tool so each `tool_use` ID gets exactly one result, failure included:
   ```python
   except TimeoutError:
       results.append({"type": "tool_result", "tool_use_id": block.id, "is_error": True,
           "content": "Invoice search timed out after 30 s. Narrow the date range or search one customer at a time."})
   ```
   Count attempts per tool and input in your loop. At the cap, return one last error that tells Claude to stop calling the tool and to report the gap.
3. Branch on every `stop_reason` with a default case [api:build-with-claude/handling-stop-reasons]. In the Agent SDK, check `ResultMessage.subtype` before reading `result`; when the run ends on an error, a single-shot `query()` also throws once the error result is out, so catch that, keep `session_id`, and resume with `resume` and a higher `max_turns` or `max_budget_usd` [cc:agent-sdk/agent-loop] [cc:agent-sdk/sessions].
4. Give each worker a status contract: its final message ends with `status`, what it covered, what it could not cover and why. Make the orchestrator prompt treat a missing or non-complete status as a gap to retry once or report, never as an empty finding [api:managed-agents/multiagent-orchestration].

### In Claude Code

- Worker subagent: `python scripts/scaffold.py subagent --out . --set name=research-worker --set "description=Researches one assigned source set and ends with a status block: complete, partial or failed, plus what it could not cover. Use for one slice of a fan-out." --set "tools=Read, Grep, Glob, WebFetch"`. In its body, require the status block even when nothing was found, and forbid inventing content for a source it could not read.
- Dynamic workflow: give each `agent()` a `schema` with a required `status`, and report the gaps instead of dropping them [cc:workflows]:
  ```javascript
  const audits = await pipeline(files, file =>
    agent(`Audit ${file}. Echo the path in file; set status to failed if you cannot read it.`, { label: file,
      schema: { type: 'object', required: ['file', 'status', 'findings'],
        properties: { file: { type: 'string' }, status: { enum: ['complete', 'partial', 'failed'] },
          findings: { type: 'array' } } } }))
  const done = new Set(audits.filter(a => a && a.status === 'complete').map(a => a.file))
  return { audits: audits.filter(Boolean), notCovered: files.filter(f => !done.has(f)) }
  ```
- Headless runs: with stream-json output, a `system` event with subtype `api_retry` means Claude Code is already retrying a retryable API error, with `attempt` and `max_retries`; log it rather than wrapping a second retry around the process [cc:headless].

## Verify

- Lint: `python scripts/check.py .claude/agents/research-worker.md`.
- Test: inject two faults. Point one tool at an unreachable host and make one worker's input unreadable. Pass if the transcript shows an `is_error` result with your composed message, retries stop at your cap, and the final answer names the unreadable item as not covered instead of summarising it. Then run the SDK agent with `max_turns=2` on a longer task: pass if your code takes the `error_max_turns` branch and a resumed run with a higher limit continues without re-reading files it already read [cc:agent-sdk/sessions].
- Eval: keep fault-injected cases next to the normal ones in your eval set (S30) and grade the coverage report as well as the answer. If the orchestrator ships as a plugin skill, start from `python scripts/scaffold.py eval-case --out . --set name=unreadable-source --set skill=research-orchestrator --set "prompt=Summarise the five vendor contracts in contracts/; one of them is corrupt."`; pass only if the corrupt contract is listed as not covered and nothing is invented for it.

## Pitfalls

- **Silent empty success**: the summary reads complete but one section is missing → a failed worker returned empty text, or `.filter(Boolean)` dropped its `null` slot → require a status field and report every `null` or non-complete slot as a gap [cc:workflows].
- **Opaque error text**: Claude repeats the same bad call → the result says "failed" or carries a stack trace → name the fault and the next thing to try [api:agents-and-tools/tool-use/handle-tool-calls] [eng:writing-tools-for-agents].
- **Unbounded retry**: spend climbs on a tool that will never succeed → Claude may call again after every `is_error` and nothing counts attempts → cap per tool and input, then return a stop-and-report error [api:agents-and-tools/tool-use/handle-tool-calls].
- **Dropped tool result**: a 400 saying `tool_use` ids were found without `tool_result` blocks → one parallel tool threw and its result was never appended → emit a result for every `tool_use` ID, failures included [api:agents-and-tools/tool-use/handle-tool-calls].
- **Reading `result` on a failed run**: a KeyError or `undefined` at the end of the loop → `result` exists only on `success` → check the subtype first and catch the raise from single-shot `query()` [cc:agent-sdk/agent-loop].
- **Refusal retried in place**: the same refusal comes back each time → a refusal is a successful response, not a transient error → read `stop_details` and use a fallback model or change the request [api:build-with-claude/handling-stop-reasons].

## From practice

- Classify before you retry. Network blips, throttling and briefly unavailable dependencies are transient. A syntax error, a test that fails the same way every run, a missing permission or an unclear requirement is not, and retrying it only burns budget. Log the trigger, attempt number, wait and outcome of every retry, and cap both attempts and total time (B04 ch.17).
- Give a worker's error four parts: a category (timeout, permission, validation, policy), a retryable flag, what it attempted, and the partial results. With three of five documents fetched, the coordinator re-fetches two or reports the gap; an empty result from a query that worked is an answer, not a retry trigger (B16 ch.6).
- A timeout does not prove a write failed. Check the operation's status or an idempotency key before replaying, and hold the action rather than risk doing it twice (B16 ch.6).
- Keep the two retry layers apart: the SDK retries transient HTTP errors under the loop, while an `is_error` result inside the loop is the model's cue to change approach. More HTTP retries never fix a failing tool (B16 ch.10).
- Between pipeline stages, pass a handoff record (artifact reference, evidence, context summary, next-stage task, metadata with schema version). The producer marks it ready for validation; only the receiver sets accepted or rejected, with a reason (B04 ch.17).
- Decide each stage's failure edge before the incident: transient gets a bounded retry, permanent goes to a dead-letter node a person reads, and tolerable optional data moves on with an empty, flagged field (B13 ch.34).
- Send an item that has used its attempt cap (S24) to a dead-letter queue with its last error and attempt count, and give the queue an owner; a queue nobody reads is a silent failure (B13 ch.35).

## References

- api:agents-and-tools/tool-use/handle-tool-calls: `is_error` results, instructive messages, retry limit in your loop, server-tool errors, the missing-result 400.
- api:agents-and-tools/tool-use/tool-runner: the runner converts tool exceptions into `is_error` results with the exception message.
- cc:agent-sdk/custom-tools: in-process tool exceptions become error results; compose your own with `is_error`.
- api:build-with-claude/handling-stop-reasons: every stop reason and its handling, stop reasons versus HTTP errors, refusal and `stop_details`.
- cc:agent-sdk/agent-loop: `ResultMessage` subtypes, `result` only on success, fields on every subtype, single-shot `query()` raising.
- cc:agent-sdk/sessions: resume with a higher limit after `error_max_turns` or `error_max_budget_usd`.
- cc:agent-sdk/subagents: partial output at `maxTurns`; resuming a subagent by session and agent ID.
- cc:workflows: `agent()` resolving to `null`, behaviour inside `parallel()` and `pipeline()`, `schema` on `agent()`, unverified-not-refuted reporting.
- cc:headless: the `system/api_retry` event and its fields.
- api:managed-agents/multiagent-orchestration: a failing worker should not fail the run; report what was not covered.
- eng:multi-agent-research-system: errors compound; resume from the failure point; tell the agent a tool is failing; retries plus checkpoints.
- eng:writing-tools-for-agents: error responses written as actionable instructions.
- blog:building-multi-agent-systems-when-and-how-to-use-them: capped verify-and-retry with the failure reason fed forward.

Links: run python scripts/cite.py S36

## Further reading

- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.17 (pipeline failure handling, retry policy, handoff records).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.6 (structured subagent errors) and ch.10 (retry layers).
- Harness Engineering, Ian Johnson, ch.34 (failure edges per stage) and ch.35 (poison items and dead-letter queues).
