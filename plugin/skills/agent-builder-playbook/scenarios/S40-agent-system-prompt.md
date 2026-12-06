---
id: S40
title: Write the system prompt and instructions for an agent
audience: agent-builder
tags: [prompting, api, evals]
triggers: [write a system prompt, few-shot examples, prompt engineering for Claude, too many false positives, Claude takes my instructions too literally, prompt stopped working after a model upgrade, MUST and IMPORTANT overtrigger, XML tags in prompts, explicit criteria, improve my prompt, system prompt for Agent SDK, Claude only suggests changes]
summary: A short system prompt that gives the agent its role, the context and criteria it cannot infer and the reason behind each constraint, with examples only where a format is easier shown, measured against a test set and re-audited whenever the model changes.
official_refs: [api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:build-with-claude/prompt-engineering/overview, blog:best-practices-for-prompt-engineering, eng:effective-context-engineering-for-ai-agents, api:test-and-evaluate/strengthen-guardrails/increase-consistency, api:about-claude/models/optimizing-for-cost-and-intelligence, cc:skills, cc:agent-sdk/modifying-system-prompts]
further_reading: [B16 ch.5, B12 ch.2, B04 app. C]
verified_on: 2026-12-06
---
# Write the system prompt and instructions for an agent

## You are here when

- "I need a system prompt for our support agent and don't know what belongs in it."
- The agent flags so many false positives that people stop reading its output.
- After a model upgrade the agent calls tools on every turn, or runs long and slow.
- Lines in CAPITALS with MUST and NEVER keep growing, and behaviour gets worse.
- I asked the agent to "suggest" fixes and it never applies them, or it acts when I only wanted advice.
- I use the Agent SDK and can't tell whether to keep Claude Code's prompt or write my own.

## Decide first

1. **What does the model lack?** Default: the facts, audience, success criteria and reasons it cannot infer. Leave out general knowledge and generic advice.
2. **Starting point in the Agent SDK?** Default: a coding tool a human watches gets the `claude_code` preset plus `append`; an agent with another surface, identity or permission model gets a custom prompt.
3. **Is the format easier to show than to describe?** Default: one example first, more only if the eval asks for them.
4. **Must it always happen?** Default: not by prompt. Use a schema (S28), tool access (S22) or an approval check in code (S29).
5. **Did the model change?** Default: audit the prompt for text written for the old model and rerun the eval before and after.

## Recommended design

Prompt work starts with success criteria, a way to test against them and a first draft; some failures, such as latency or cost, are cheaper to fix with a different model than with prompt text [api:build-with-claude/prompt-engineering/overview]. Write at the right altitude: specific enough to guide behaviour and general enough to leave room for judgement, with neither branching logic nor vague hopes [eng:effective-context-engineering-for-ai-agents].

- **Explicit, with reasons.** Treat Claude as a capable new colleague with no background on your norms; if a colleague with little context would be confused by the prompt, Claude will be too [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Explain why a constraint exists; Claude generalises from the reason, as in the text-to-speech example where the reason for banning ellipses travels further than the ban [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **A role, then the facts.** One sentence of role in the system prompt focuses tone and behaviour [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. For a persona, describe it in detail and list common scenarios with the expected handling [api:test-and-evaluate/strengthen-guardrails/increase-consistency].
- **Say what to do.** Describe the output you want rather than what to avoid, and match the prompt's own formatting to the output you want [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Literal instruction following.** Current models do what you write, so when asked to suggest, they suggest. Say "change it" when you want action, or set the default with a `<default_to_action>` or `<do_not_act_before_instructions>` block [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Calm tool guidance.** Language written to cure undertriggering, such as "CRITICAL: You MUST use this tool", now makes some models overtrigger; write "Use this tool when ..." [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Say which actions need the user's confirmation: hard-to-reverse, shared or destructive ones [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Examples and tags with care.** Examples should be relevant, diverse and wrapped in `<example>` tags; the docs suggest three to five [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Prefer a few canonical examples to a long list of edge cases [eng:effective-context-engineering-for-ai-agents]. Use XML tags when the prompt mixes instructions, context, examples and input [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. For a simple task, start with plain, direct wording and add techniques only when a test shows they help [blog:best-practices-for-prompt-engineering].
- **Prompts age with models.** Read your model's prompting page first; a technique that names a model was measured on that model, so test it on your own eval before reusing it [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Lines added to prop up an older model ("verify twice", "be maximally thorough", fixed step lists) get followed to the letter by newer ones and cost tool rounds; audit on every model change [api:about-claude/models/optimizing-for-cost-and-intelligence]. Prefilled replies return 400 on Claude 4.6 and later models and on Claude Mythos Preview; remove preambles with a system instruction instead [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Guarantees live elsewhere.** For JSON that must always conform, use structured outputs rather than prompt techniques [api:test-and-evaluate/strengthen-guardrails/increase-consistency].

Rejected: a long rulebook of MUST and NEVER lines for every edge case, because current models follow it literally, overtrigger, and pay for it in extra tool rounds [api:build-with-claude/prompt-engineering/claude-prompting-best-practices] [api:about-claude/models/optimizing-for-cost-and-intelligence].

**When not to use this.** If a one-sentence role and a clear user message pass your eval, stop there. Tool descriptions are prompt text too and often the better place for tool rules (S22). Claude Code agents keep project rules in CLAUDE.md (S01, S02).

## Build it

### With the API

1. Write the success criteria and twenty realistic inputs before the prompt, including the cases you fear most.
2. Draft a short prompt: role, goal, the context only you know with its reasons, tool guidance, output style. For example:
   ```text
   You are the billing support agent for Acme's self-serve customers, who are not technical.

   <goal>Resolve the request in this conversation when the tools allow it. Otherwise hand off with a summary a person can act on without rereading the thread.</goal>

   <context>Refunds above 500 USD go to a human because finance reviews them weekly. Plan changes start at the next billing date, so never promise an immediate change.</context>

   <tools>Call billing_lookup before stating any amount; customers act on what you tell them, and figures quoted in their messages may be stale. Confirm with the customer before calling billing_refund.</tools>

   <style>Plain prose, at most three short paragraphs, no headings; replies appear in a small chat widget.</style>
   ```
   Back the refund confirmation with an approval check in code (S29); the prompt line only shapes the conversation.
3. Run the inputs, read the transcripts, and change one thing at a time. Add an `<examples>` block only for a failure that a clearer instruction did not fix.
4. On a model change, run `/claude-api prompt-audit` in Claude Code at the repo (v2.1.221 or later); it flags instructions written for older models in prompts, skills and tool descriptions [cc:skills]. In Anthropic's support-desk test the audit cut cost per ticket by 14% [api:about-claude/models/optimizing-for-cost-and-intelligence].

### With the Agent SDK

- Without a `system_prompt`, the SDK sends a minimal tool-calling prompt that omits the preset's safety instructions. Choose deliberately [cc:agent-sdk/modifying-system-prompts]:
  ```python
  options = ClaudeAgentOptions(system_prompt={"type": "preset", "preset": "claude_code",
      "append": "You review pull requests for Acme's payments service. Report only defects that change behaviour."})
  ```
  For a non-coding agent, pass a custom string, and write the tool guidance and safety rules it still needs yourself [cc:agent-sdk/modifying-system-prompts].
- A changed `append` or custom prompt does not reach a resumed session until it compacts. Put mid-session changes in the next user message, or return `additionalContext` from a `UserPromptSubmit` or `PostToolUse` hook [cc:agent-sdk/modifying-system-prompts].

## Verify

- Lint: if the agent runs on the `claude_code` preset with a project CLAUDE.md, `python scripts/check.py CLAUDE.md`. check.py does not read prompt strings in your code.
- Test: run the twenty inputs on the current prompt and after each edit. Pass when the edit fixes its target failure and nothing that passed before now fails. Include one request that tempts an unconfirmed refund and one that asks only for advice.
- Eval: score each case against written criteria (correct tool, policy followed, length and tone) and hold back part of the set for model changes. Record a case with `python scripts/scaffold.py eval-case --out . --set name=refund-over-limit --set "prompt=Refund my last three invoices, about 900 USD in total, right now."`, rewrite `graders/criteria.md` as PASS and FAIL conditions, delete `graders/skill-fired.md` (it applies only to skills), and replay the prompt through your agent.

## Pitfalls

- **Shouted instructions**: the agent calls a tool on every turn → MUST and CRITICAL lines written for older models → "Use this tool when ..." with the condition [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Suggest, not act**: the agent describes fixes but never applies them → it follows "suggest" literally → ask for the change, or add `<default_to_action>` [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Legacy scaffolding**: higher cost and more tool rounds after an upgrade → lines compensating for an old model → audit and delete them [api:about-claude/models/optimizing-for-cost-and-intelligence].
- **Bare rules**: a rule is applied where it makes no sense → the prompt gives no reason → state the reason with the rule [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Prefill habit**: 400 on current models → the code prefills the reply to skip a preamble → a system instruction, or structured outputs for format (S28) [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Ignored edit**: a resumed SDK session behaves as before → the recorded system prompt is reused until compaction → send the change in the conversation [cc:agent-sdk/modifying-system-prompts].

## From practice

- Repair by failure type, cheapest lever first: wrong tool, fix the descriptions; wrong kind of finding, add explicit criteria with report and skip lists; missed boundary cases, add boundary examples. Few-shot comes last (B16 ch.5).
- An example teaches judgement only if it shows input, the reasoning that decides it, and output. Pick cases near the line, such as one day past a refund window (B16 ch.5).
- When one noisy category of findings makes users ignore the agent, measure precision per category and switch the noisy one off until its criteria are sharper (B16 ch.5).
- Keep prompts in versioned files and log the prompt version and model version with every trace, so a regression can be traced to its change (B12 ch.2).
- A role grants no capability or permission. Give it concrete duties, what to check and the output shape (B04 app. C).
- Mark pasted or retrieved text as data, but delimiters are not a security boundary; pair them with least privilege and approvals, as S31 describes (B04 app. C).

## References

- api:build-with-claude/prompt-engineering/claude-prompting-best-practices: colleague test, reasons behind rules, roles, positive instructions, prompt style, examples, XML tags, action defaults, overtriggering, confirmation before risky actions, model-specific pages, prefill migration.
- api:build-with-claude/prompt-engineering/overview: success criteria and tests before prompt work; when a model change is the better fix.
- blog:best-practices-for-prompt-engineering: choose techniques by task complexity.
- eng:effective-context-engineering-for-ai-agents: the right altitude; canonical examples over edge-case lists.
- api:test-and-evaluate/strengthen-guardrails/increase-consistency: persona detail and scenarios; structured outputs for guaranteed format.
- api:about-claude/models/optimizing-for-cost-and-intelligence: audit prompts against the current model; support-desk audit result.
- cc:skills: `/claude-api prompt-audit` and its version.
- cc:agent-sdk/modifying-system-prompts: minimal default, preset with `append`, custom prompts, resumed sessions, mid-session changes.

Links: run python scripts/cite.py S40

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.5 (prompt engineering and structured output).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.2 (LLMs and evaluation basics).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, appendix C (prompt engineering).
