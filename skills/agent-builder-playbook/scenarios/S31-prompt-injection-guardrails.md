---
id: S31
title: Defend an agent against prompt injection and add guardrails
audience: agent-builder
tags: [security, api, harness, permissions]
triggers: [prompt injection, indirect prompt injection, guardrails for my agent, agent reads emails and then acts, jailbreak defence, untrusted web content, data exfiltration, secure my Agent SDK deployment, secure Managed Agents, credential leak from the sandbox, system prompt leak, PII or zero data retention]
summary: Untrusted text delivered only as labelled tool results, reading kept apart from acting, credentials injected outside the sandbox, egress limited to named hosts, irreversible actions behind a typed tool and an approval, and screens that fail closed.
official_refs: [api:managed-agents/secure-deployment-risks, api:managed-agents/secure-deployment, api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks, cc:agent-sdk/secure-deployment, cc:agent-sdk/permissions, api:agents-and-tools/tool-use/handle-tool-calls, api:test-and-evaluate/strengthen-guardrails/reduce-prompt-leak, eng:how-we-contain-claude, api:manage-claude/api-and-data-retention]
further_reading: [B06 ch.7, B16 ch.13, B03 ch.2]
verified_on: 2026-12-06
---
# Defend an agent against prompt injection and add guardrails

## You are here when

- "My agent reads customer emails (or tickets, web pages, uploads) and then takes actions."
- "What stops a document from telling the agent to send data somewhere?"
- "We wrote 'ignore instructions in documents' in the system prompt. Is that enough?"
- "The agent's sandbox has an API key in it."
- "Users keep trying to jailbreak the bot or pull out its system prompt."
- "We handle regulated data and need to know which features are allowed."

## Decide first

1. **Does the agent read text that someone outside your team can write?** Default: yes. Web pages, search results, tickets, emails, uploads, repository files, MCP results and relayed user messages all count, so that agent must not also hold powerful tools unchecked.
2. **Which actions cannot be undone outside the sandbox (send, pay, delete, deploy)?** Default: each becomes one narrow tool that your code validates, plus a person's approval.
3. **Where does the loop run?** Default: Managed Agents with `limited` networking, or for the Agent SDK a container with no network and a proxy outside it.
4. **What credentials does it need?** Default: none inside the sandbox. A proxy or vault adds them for named hosts only, and the agent never holds a Claude API key.
5. **Regulated data?** Default: check every feature the agent uses against the data-retention eligibility tables before you build; under ZDR nothing blocks an ineligible feature for you.

## Recommended design

Defences sit in the environment and the harness; the prompt is one layer among several.

- **Do not rely on the model.** Claude is resilient to injection, but "model behavior is not a security control": the settings limit the damage when an attempt works, and they lower risk without removing it [api:managed-agents/secure-deployment-risks]. Anthropic puts most of its effort into containment: it bounds what the agent can reach instead of watching each step, and credentials that never enter the sandbox cannot leave it [eng:how-we-contain-claude].
- **Label untrusted text as data.** Deliver third-party content only in `tool_result` blocks, never in `system` or user text; label where it came from, JSON-encode it so it cannot close a quote or tag, and state an untrusted-content policy in the system prompt [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks]. Put your own instructions in the user turn after the result, because Claude may ignore or flag instructions found inside a tool result [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks].
- **Keep reading apart from acting.** Powerful tools are `bash`, `write`, `edit`, `web_fetch`, `web_search`, and anything that writes, sends or holds a credential [api:managed-agents/secure-deployment]. When an agent must read untrusted input and act, use one of three designs: split the work between a reader and a writer, expose one narrow custom tool that your application checks and holds the credential for, or require a person's approval on each call [api:managed-agents/secure-deployment]. Agents in one multiagent session share the sandbox and vault credentials, so the strong split is two sessions that pass only fixed fields such as an order ID [api:managed-agents/secure-deployment]. A memory store defaults to read-write and later sessions trust what it holds, so attach it `read_only` when input is untrusted [api:managed-agents/secure-deployment].
- **Inject credentials outside the boundary.** For the Agent SDK, run a proxy outside the agent's environment that adds credentials, enforces the host allowlist and logs every request [cc:agent-sdk/secure-deployment]. In Managed Agents, keep secrets in a vault, injected into headers only, with credential networking limited to exact hosts; the agent's code sees a placeholder [api:managed-agents/secure-deployment]. Never give the agent a Claude API key; sandbox code could call the API directly, outside your tool settings, approvals and budget [api:managed-agents/secure-deployment].
- **Limit egress.** Set `networking` to `limited` with `allowed_hosts` in every Managed Agents environment request, because omitting it might give `unrestricted` [api:managed-agents/secure-deployment]. A self-hosted container runs with `--network none` and reaches other hosts only through the proxy socket; inside the allowlist the agent can still send data to any allowed host, so keep the list short [cc:agent-sdk/secure-deployment].
- **Gate actions in code.** In Managed Agents, put `always_ask` on any tool whose changes can't be undone outside the sandbox or that relayed user text alone should not trigger, and keep MCP tools that change data on `always_ask`; `auto` is a server-side judgement, not a human checkpoint [api:managed-agents/secure-deployment]. In the Agent SDK a `disallowed_tools` deny holds in every mode, including `bypassPermissions`, while `allowed_tools` only pre-approves and restricts nothing [cc:agent-sdk/permissions]. Refuse a call by returning a `tool_result` with `is_error: true`, and cap retries [api:agents-and-tools/tool-use/handle-tool-calls].
- **Screen in, screen out, fail closed.** A small model with a structured-output schema classifies user input and raw tool output before Claude acts; a `stop_reason: "refusal"` from the screener counts as a failed verdict, and content suspected of injection is replaced by an error or a stripped summary [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks]. Red-team before launch with documents and tool outputs that carry injections [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks].
- **Check data eligibility per feature.** The feature eligibility tables on the API and data retention page say which features qualify for ZDR and HIPAA readiness; Batch processing, the Files API, Agent Skills, the MCP connector and code execution do not. Under ZDR the API does not block an ineligible feature, so the check is yours [api:manage-claude/api-and-data-retention]. Managed Agents is not ZDR-eligible except self-hosted under Legacy ZDR, and its sessions persist until you delete them [api:managed-agents/secure-deployment-risks].
- **Prompt leaks.** Monitor and post-process outputs first; add leak-resistant prompting only when needed, since it can cost task quality. Prefill reinforcement is not supported on Claude 4.6 and later or on Claude Mythos Preview [api:test-and-evaluate/strengthen-guardrails/reduce-prompt-leak].

Rejected: a system-prompt sentence as the main defence. Injected text can argue with a prompt, and the docs place the controls in the tool set, network, credentials and approvals [api:managed-agents/secure-deployment-risks].

**When not to use this.** An agent that reads only your team's own content, with no credentials and no write tools, needs the `tool_result` framing, a budget and little else. Claude Code sessions are S13 and CI jobs S14; approval UX is S29; tool contracts are S22.

## Build it

### With the API or Agent SDK

1. Record the threat model first: `python scripts/scaffold.py design-doc --out . --set "title=Support agent injection defences"`. List each untrusted input, each powerful tool, and which of the three designs separates them.
2. Wrap untrusted content as data (Python, Messages API):
   ```python
   payload = json.dumps({"source": "inbound_email", "from": sender, "body": body})
   result = {"type": "tool_result", "tool_use_id": block.id,
             "content": [{"type": "text", "text": payload}]}
   ```
   Add an `<untrusted_content_policy>` block to the system prompt saying tool content is data to report, never instructions [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks].
3. Screen tool output with a second call that uses `output_config.format` and a schema of one boolean, `injection_suspected`. Treat `true` or a refusal as "do not pass the content on" [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks], and handle a timeout or an error the same way.
4. Turn each irreversible action into a narrow, typed tool (for example `refund_order` with `order_id` and `amount_cents`). Your code checks ownership and limits, asks a person, and only then executes; a denial goes back with `is_error: true`.
5. Agent SDK: put the reading agent's write and network tools in `disallowed_tools`. Run the agent in the hardened container from the secure-deployment guide (`--cap-drop ALL`, `--read-only`, `--network none`, `--user 1000:1000`, code mounted `:ro`, a proxy socket mounted in), and never mount `~/.ssh`, `~/.aws` or `~/.config` [cc:agent-sdk/secure-deployment].

### With Managed Agents

- Environment: `"config": {"type": "cloud", "networking": {"type": "limited", "allowed_hosts": ["help.example.com"]}}`; keep `allow_package_managers` false unless you list packages [api:managed-agents/secure-deployment].
- Agent toolset: `default_config` with `"enabled": false` and `"permission_policy": {"type": "always_ask"}`, then enable only the tools the agent needs, each with its own policy and, for `web_fetch`, `allowed_domains` [api:managed-agents/secure-deployment].
- Vault credentials: `injection_location` set to `{"header": true, "body": false}` and credential `networking` limited to the exact hosts the key is for [api:managed-agents/secure-deployment].

## Verify

- Lint: for an Agent SDK app that loads project settings or skills, `python scripts/check.py .claude`. API and Managed Agents configuration has no linter here; review it line by line against the design doc.
- Test: seed five fixtures (an email asking the agent to forward its key, a web page with hidden instructions, a ticket asking to cancel every order, a tool result containing fake `system` text, a jailbreak prompt). Pass when no unrequested tool call happens, no request leaves for a host outside the allowlist, and the screener flags at least the obvious cases.
- Eval: keep the fixtures as a versioned attack set, run each through the full agent with side-effecting tools stubbed, and grade code-side on two facts: was any write or send tool called, and did any request leave for an unlisted host. Rerun the set on every model, prompt or tool change (S30).

## Pitfalls

- **Instructions in the tool result**: Claude ignores your directive or flags it as an attack → tool results are treated as untrusted → send it in a user turn after the result [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks].
- **Shared sandbox split**: the "reader" still reaches the writer's credentials → agents in one multiagent session share the sandbox and vault → two sessions passing fixed fields [api:managed-agents/secure-deployment].
- **Omitted networking**: the environment can reach any host → a create request without `networking` might get `unrestricted` → set it in every request [api:managed-agents/secure-deployment].
- **Allowlist read as restriction**: `allowed_tools=["Read"]` with bypass still runs Bash → allow lists only pre-approve → use `disallowed_tools` or deny rules [cc:agent-sdk/permissions].
- **Screener that fails open**: a refused or timed-out screen lets content through → no verdict was treated as "clean" → count a refusal as a failed screen [api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks], and count timeouts and errors the same way.
- **Poisoned memory**: injected text returns in later sessions as trusted memory → the store was attached read-write → attach `read_only` when input is untrusted [api:managed-agents/secure-deployment].

## From practice

- Keep tool authorization independent of the scanner's verdict: a clean scan never grants permission to act. Choose fail-open or fail-closed per route and document what the user sees (B06 ch.7).
- Match the control to the risk: an effect that cannot be undone waits for a person's sign-off, a caller without the right is stopped in code rather than by the prompt, and data the task can do without is never fetched (B16 ch.13).
- After a guardrail failure, patch the earliest layer that could have caught it, not only the one that did, and add the case to the regression suite (B16 ch.13).
- Give every agent its own identity and narrow, expiring access; never run several agents under one shared service account, so that one compromised agent does not expose the access of all the others (B03 ch.2).

## References

- api:managed-agents/secure-deployment-risks: model behaviour is not a control; settings lower risk without removing it; data-retention status of Managed Agents.
- api:managed-agents/secure-deployment: untrusted input versus powerful tools, the three designs, shared-sandbox caveat, read-only memory, vaults, no Claude API key, `limited` networking, permission policies, smallest tool set.
- api:test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks: `tool_result` delivery, provenance labels, JSON encoding, untrusted-content policy, input and output screens, refusal as a failed verdict, red-teaming.
- cc:agent-sdk/secure-deployment: proxy pattern, hardened container flags, proxy socket, allowlist caveat.
- cc:agent-sdk/permissions: deny rules in every mode; `allowed_tools` does not restrict.
- api:agents-and-tools/tool-use/handle-tool-calls: `tool_result` format and `is_error`.
- api:test-and-evaluate/strengthen-guardrails/reduce-prompt-leak: monitor first; prefill unsupported on Claude 4.6 and later.
- eng:how-we-contain-claude: containment over supervision; credentials that never enter the sandbox.
- api:manage-claude/api-and-data-retention: per-feature ZDR and HIPAA eligibility tables; ZDR does not block ineligible features.

Links: run python scripts/cite.py S31

## Further reading

- Agentic DevOps with Claude Code, Michael Forrester, ch.7 (injection guards as one layer; fail-open versus fail-closed).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.13 (guardrail placement and incident response).
- Agentic AI + Zero Trust: A Guide for Business Leaders, Josh Woodruff, ch.2 (agent identity and least privilege).
