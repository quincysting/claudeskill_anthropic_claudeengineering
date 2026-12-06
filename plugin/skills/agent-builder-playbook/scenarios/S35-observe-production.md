---
id: S35
title: Observe and debug an agent in production
audience: agent-builder
tags: [debugging, harness, cost, evals]
triggers: [observability for my agent, OpenTelemetry with the Agent SDK, trace agent runs, debug a production agent, agent quality dropped, monitor tokens and cost, why did my agent do that, hallucinations in production, stop_reason max_tokens, refusal with HTTP 200, usage and cost API, session viewer, cost per user, agent got worse after a release]
summary: OpenTelemetry traces, metrics and events from every run, tagged with version, end user and tenant, content kept out unless approved, cost estimated per run and reconciled against the org usage API, alerts on result subtypes, stop reasons and spend, and a debugging habit that reads the transcript and suspects your own last change first.
official_refs: [cc:agent-sdk/observability, cc:agent-sdk/hosting, cc:agent-sdk/cost-tracking, cc:settings, api:manage-claude/opentelemetry, blog:agent-observability-on-the-claude-platform, api:managed-agents/session-observability, api:manage-claude/usage-cost-analytics-api, api:build-with-claude/handling-stop-reasons, eng:april-23-postmortem]
further_reading: [B16 ch.11, B16 ch.12, B12 ch.3, B12 ch.10, B04 ch.13]
verified_on: 2026-12-06
---
# Observe and debug an agent in production

## You are here when

- "A customer says the agent deleted the wrong record, and we can't see what it did."
- Quality dropped after a release and nobody knows whether the prompt, the harness or the model changed.
- Spend doubled and you can't say which agent, tenant or session caused it.
- Users get empty or cut-off answers while the error dashboard stays green.
- The collector shows nothing, yet the agent runs fine.

## Decide first

1. **Where does the agent run?** Default: Agent SDK agents export through the Claude Code CLI's OpenTelemetry; Messages API and Managed Agents agents use the Claude Platform's SDK and API tracing; Managed Agents add the Console session viewer.
2. **What does each run record?** Default: a trace of model and tool calls, the result subtype or stop reason, tokens, estimated cost, session ID, end-user and tenant IDs, and the release version of prompt and harness.
3. **Does content go into telemetry?** Default: no. Export structural data only until the pipeline is approved to store what the agent reads and writes.
4. **Quality dropped after a release: model or you?** Default: you. Compare by release version and check harness, prompt and configuration changes before blaming the model.
5. **What pages someone?** Default: a rise in non-success result subtypes or in `refusal`, `max_tokens` and context-window stop reasons, cost per run above budget, and telemetry that stops arriving.

## Recommended design

- **Agent SDK: export from the CLI.** The SDK emits no telemetry itself; the `claude` process it runs exports metrics, log events and traces over OTLP once `CLAUDE_CODE_ENABLE_TELEMETRY=1` and an exporter are set, and traces also need `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1` [cc:agent-sdk/observability]. Each turn is a `claude_code.interaction` span holding `claude_code.llm_request` and `claude_code.tool` spans; a subagent's spans nest under the parent's tool span, so one trace shows the whole delegation chain [cc:agent-sdk/observability]. Set the variables at container level so every `query()` exports [cc:agent-sdk/hosting].
- **One trace per request, one tag set per run.** The SDK passes W3C trace context into the CLI, so the agent run nests inside your application's span [cc:agent-sdk/observability]. Name the service with `OTEL_SERVICE_NAME` and add version and environment in `OTEL_RESOURCE_ATTRIBUTES`. The built-in identity attributes name your service's credential, not the person served, so inject `enduser.id` and `tenant.id` per call; `tool_decision`, `tool_result` and `permission_mode_changed` events then form a per-user audit trail [cc:agent-sdk/observability].
- **Content stays out unless approved.** Telemetry is structural by default; `OTEL_LOG_USER_PROMPTS`, `OTEL_LOG_TOOL_DETAILS`, `OTEL_LOG_TOOL_CONTENT` and `OTEL_LOG_RAW_API_BODIES` each add content, and the docs say to leave them unset unless your pipeline may store that data [cc:agent-sdk/observability].
- **Messages API and Managed Agents: both tracing halves.** SDK tracing, set up in code, covers client tools run by the tool runner; API tracing, a destination an Admin adds in the Console, covers each model run, server tools and Managed Agents turns; set up both to see one trace [api:manage-claude/opentelemetry]. Spans follow the OpenTelemetry GenAI conventions, so existing backends read them [blog:agent-observability-on-the-claude-platform]. Review traces first, then widen the agent's access as it proves reliable [blog:agent-observability-on-the-claude-platform].
- **Managed Agents: the session viewer and session usage.** Developers and Admins open a session in the Console to see a timeline, the transcript and inspector tabs, including per-tool failures; errors arrive as `session.error` events; the session's `usage` carries tokens and `list_cost`, and a `session.usage` event lands before each idle [api:managed-agents/session-observability]. Enforce spend with a session budget rather than by polling [api:managed-agents/session-observability].
- **Estimate per run, reconcile against the org.** `total_cost_usd` and `model_usage` are client-side estimates, not billing data, so never bill users from them; `usage` leaves out subagents, `model_usage` covers the whole tree, and per-step usage must be deduplicated by message ID [cc:agent-sdk/cost-tracking]. For the authoritative figure, the Usage and Cost Analytics API reports usage and cost by model, workspace, API key, actor, `agent_id` or `session_id` [api:manage-claude/usage-cost-analytics-api] [api:managed-agents/session-observability].
- **Stop reasons are signals, not errors.** Every successful response carries a `stop_reason`; a `refusal` arrives as a normal HTTP 200, and `max_tokens` or `model_context_window_exceeded` means truncated output [api:build-with-claude/handling-stop-reasons]. Status-code monitoring sees none of them, so count them per release. Handling them in code is S39 and S36.
- **Suspect your own change first.** In Anthropic's April postmortem, three unrelated changes (a lower default effort, a context bug that dropped earlier reasoning, a verbosity line in the system prompt) hit different traffic on different schedules and looked like broad, inconsistent degradation that internal use and evals did not reproduce at first; user reports with reproducible examples led to the causes [eng:april-23-postmortem]. The fixes were per-model evals on every system prompt change, line-by-line ablations, soak periods and gradual rollouts [eng:april-23-postmortem].

Rejected: alerting on HTTP error rates alone, because refusals and truncations come back as successful responses [api:build-with-claude/handling-stop-reasons].

**When not to use this.** For a prototype with a handful of runs, reading transcripts or the session viewer and the per-run `total_cost_usd` is enough. Claude Code spend across a team is S17, building the eval suite that incidents feed is S30, spend caps are S24, caching and batching savings S32.

## Build it

### With the API or Agent SDK

1. Record the plan: `python scripts/scaffold.py design-doc --out . --set "title=Observability for the ticket agent"`, with signals, content policy, alert thresholds and an owner in the Decisions table.
2. Agent SDK, in the container or orchestrator environment [cc:agent-sdk/observability]:
   ```bash
   CLAUDE_CODE_ENABLE_TELEMETRY=1
   CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1
   OTEL_TRACES_EXPORTER=otlp
   OTEL_METRICS_EXPORTER=otlp
   OTEL_LOGS_EXPORTER=otlp
   OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
   OTEL_EXPORTER_OTLP_ENDPOINT=<your collector's OTLP/HTTP endpoint>
   OTEL_SERVICE_NAME=ticket-agent
   OTEL_RESOURCE_ATTRIBUTES=service.version=2026.12.06,deployment.environment=production
   ```
   Per call, put the percent-encoded `enduser.id` and `tenant.id` into `OTEL_RESOURCE_ATTRIBUTES` through `options.env`; Python merges it with the inherited environment, TypeScript replaces it, so spread `process.env` [cc:agent-sdk/observability]. Never use the `console` exporter: stdout is the SDK's message channel [cc:agent-sdk/observability].
3. Make failures visible: set `CLAUDE_CODE_OTEL_DIAG_STDERR=1` and read it through the SDK's `stderr` callback, because export errors are dropped silently; for short-lived processes lower `OTEL_METRIC_EXPORT_INTERVAL`, `OTEL_LOGS_EXPORT_INTERVAL` and `OTEL_TRACES_EXPORT_INTERVAL` from their 60-second and 5-second defaults [cc:agent-sdk/observability].
4. Per-run record in your app: from the `ResultMessage`, store `session_id`, the subtype, `total_cost_usd` and `model_usage` with the release version; success and error results both carry the cost [cc:agent-sdk/cost-tracking].
5. Messages API or Managed Agents: register a tracer provider for SDK tracing and have an Admin add a Console destination for API tracing [api:manage-claude/opentelemetry]. On Managed Agents, also subscribe to `session.error` and `session.usage` and set a budget per session [api:managed-agents/session-observability].
6. Reconcile spend nightly: a collector with its own Admin key calls `GET /v1/organizations/analytics/cost` (beta header `analytics-usage-cost-2026-08-24`) grouped by `api_key_id` or `agent_id`, and compares the result with your summed estimates [api:manage-claude/usage-cost-analytics-api].
7. Debug a bad run: find its trace by `session.id`, read the transcript from the start, and note what changed between this release and the last good one before you touch the prompt [eng:april-23-postmortem].

## Verify

- Lint: `python scripts/check.py .claude/settings.json` flags an Anthropic, AWS, GitHub or Slack key pasted into the committed settings the agent loads; exporter variables and collector headers belong in the container environment anyway (see Pitfalls).
- Test: run one task against a local OpenTelemetry Collector and confirm a `claude_code.interaction` span with `llm_request` and `tool` children, `session.id`, and your resource attributes [cc:agent-sdk/observability]. Then point the endpoint at a closed port with `CLAUDE_CODE_OTEL_DIAG_STDERR=1` set: the export error must surface in your `stderr` handler.
- Eval: turn each production incident into a frozen task: the user message, seeded state from the trace, and a grader for the failure (S30). If the agent ships as a plugin skill, start with `python scripts/scaffold.py eval-case --out . --set name=wrong-record-deleted --set skill=ticket-agent --set "prompt=Close the duplicate ticket for order 1182."`.

## Pitfalls

- **Silent exporter**: an empty dashboard while the agent works → the CLI drops telemetry on export errors without telling your app → `CLAUDE_CODE_OTEL_DIAG_STDERR=1` and the `stderr` callback [cc:agent-sdk/observability].
- **Broken message stream**: the SDK fails to parse its own output → the `console` exporter writes to stdout, the SDK's channel → OTLP to a collector only [cc:agent-sdk/observability].
- **Exporter set in the repo**: telemetry vars in `.claude/settings.json` do nothing → telemetry export variables in a project or local `env` block are ignored → set them in the process environment [cc:settings].
- **Every action blamed on the service**: an audit can't name the user → identity attributes describe your credential → inject `enduser.id` per call [cc:agent-sdk/observability].
- **Estimate billed as fact**: invoices disagree with your dashboard → `total_cost_usd` is a client-side estimate and `usage` omits subagents → bill from the Usage and Cost Analytics API; use `model_usage` for whole-tree tokens [cc:agent-sdk/cost-tracking] [api:manage-claude/usage-cost-analytics-api].
- **Invisible refusals**: error rate flat, users get no answer → `refusal` is a stop reason on an HTTP 200 → alert on the stop-reason mix [api:build-with-claude/handling-stop-reasons].

## From practice

- Layer the monitoring: free checks on every request (stop-reason mix, output-token spread, cache hit ratio, rate-limit headroom), a small sampled slice scored with the offline rubric, and a periodic full suite; a shift in either of the first two triggers an early full run (B16 ch.12).
- Monitor the same dimensions that gated the release, in the same metric language; if escalation recall gated launch, track missed escalations and human overrides live (B16 ch.11).
- Log the request ID of every response as the join key for support and traces, and trend the stop-reason mix; a growing share of `max_tokens` or `refusal` is an early systemic signal (B16 ch.12).
- Move a change to production in two steps: shadow scoring on live traffic with the output discarded, then a canary on a bounded share with a statistical comparison (B16 ch.11).
- Read a random sample of traces every week, including ones that passed every automated check; rare high-impact failures hide there (B12 ch.10).
- Debug from the first upstream failure: read the trace from the start and mark the first step where the agent went wrong, since later symptoms usually cascade from it (B12 ch.3).
- When a failure won't reproduce, preserve one real occurrence in full (input, code and config version, request ID, time window, logs and trace) before anyone edits code (B04 ch.13).

## References

- cc:agent-sdk/observability: CLI-side export, enable flags, span names and nesting, trace-context propagation, service and end-user attributes, audit events, content flags, silent export errors, `console` exporter, export intervals.
- cc:agent-sdk/hosting: OTel variables set at container level.
- cc:agent-sdk/cost-tracking: `total_cost_usd` as an estimate, `usage` versus `model_usage`, deduplication by message ID, cost on error results.
- cc:settings: telemetry export variables ignored in project and local `env`.
- api:manage-claude/opentelemetry: SDK tracing versus API tracing and what each covers, Admin destination in the Console.
- blog:agent-observability-on-the-claude-platform: GenAI semantic conventions; review traces before widening access.
- api:managed-agents/session-observability: session viewer, `session.error`, session `usage`, `session.usage` event, budgets, usage by agent or session.
- api:manage-claude/usage-cost-analytics-api: usage and cost endpoints, beta header, grouping dimensions, a dedicated Admin key.
- api:build-with-claude/handling-stop-reasons: stop reason values, refusal as HTTP 200, truncation reasons.
- eng:april-23-postmortem: three harness and prompt changes read as model degradation; per-model evals, ablations, soak periods, gradual rollout.

Links: run python scripts/cite.py S35

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.11 and ch.12 (shadow and canary releases, monitoring what you evaluated, layered monitoring).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.3 and ch.10 (first upstream failure; sampling traces for review).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.13 (preserving an unreproducible failure).
