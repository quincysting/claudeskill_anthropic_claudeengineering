---
id: S28
title: Get reliable structured output
audience: agent-builder
tags: [api, quality, prompting]
triggers: [guaranteed JSON, structured outputs, JSON schema with Claude, extract fields from documents, parse Claude's output, strict tool use, validation and retry, prefill no longer works, output_config.format, improve extraction quality, classification labels, structured_output is missing]
summary: Schema-valid JSON from `output_config.format` or `strict: true` tools instead of prefill or forced tools, a schema kept inside the supported subset, code checks for what the schema cannot express, and explicit handling of the refusal, truncation and casing cases the guarantee does not cover.
official_refs: [api:build-with-claude/structured-outputs, api:agents-and-tools/tool-use/strict-tool-use, api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:agents-and-tools/tool-use/define-tools, api:test-and-evaluate/strengthen-guardrails/increase-consistency, api:build-with-claude/citations, cc:agent-sdk/structured-outputs, cc:headless]
further_reading: [B16 ch.5, B04 app. C]
verified_on: 2026-12-06
---
# Get reliable structured output

## You are here when

- "My JSON parse fails one time in fifty."
- Code that prefilled `{` or forced a fake `extract` tool started returning 400 after a model upgrade.
- I need fields pulled out of invoices, emails or tickets into our database.
- A classifier sometimes answers `Positive` when the labels are lowercase.
- The schema has a `minimum` and Claude still returns values below it.

## Decide first

1. **Final answer or tool arguments?** Default: a fixed-shape answer uses `output_config.format`; arguments to your functions use `"strict": true` on the tool. One request can use both.
2. **Rules the schema cannot express (ranges, sums, cross-field checks)?** Default: enforce them in code, retry at most twice with the error, then send the case to review.
3. **Do you also need citations?** Default: not in the same request; ask for cited `field: value` lines and parse them, or extract with citations first and structure second.
4. **Does the task need an agent loop?** Default: one turn without tools uses the Messages API; a loop with tools uses the Agent SDK's structured output option.
5. **Legacy code with prefill or a forced tool?** Default: replace it with structured outputs; for classification, an `enum` field.

## Recommended design

Structured outputs use constrained decoding: with `output_config.format` set to `{"type": "json_schema", "schema": ...}`, the reply parses, has the declared types and carries every required field, so no parse-and-retry loop is needed [api:build-with-claude/structured-outputs]. `"strict": true` gives tool inputs the same guarantee, and the two features combine in one request [api:agents-and-tools/tool-use/strict-tool-use] [api:build-with-claude/structured-outputs].

- **Retire the old tricks.** A prefilled final assistant turn gets a 400 on Claude 4.6 and later models and on Claude Mythos Preview [api:build-with-claude/prompt-engineering/claude-prompting-best-practices], and prefill does not combine with JSON outputs anyway [api:build-with-claude/structured-outputs]. Forcing a "fake" extraction tool fails too: `tool_choice` `any` or `tool` returns 400 on Claude Fable 5.2, Claude Mythos 5.2, Claude Opus 5.5, Claude Sonnet 5.5, Claude Fable 5.1 and Claude Mythos 5.1, and errors on any model with manual extended thinking; `auto` with a strict tool still works [api:agents-and-tools/tool-use/define-tools]. For classification, use structured outputs or a tool with an `enum` of valid labels [api:build-with-claude/prompt-engineering/claude-prompting-best-practices], left on `tool_choice` `auto`. Prompt-only format techniques remain for loose consistency, not for guaranteed conformance [api:test-and-evaluate/strengthen-guardrails/increase-consistency]. The old top-level `output_format` parameter is deprecated and returns 400 without the `structured-outputs-2025-11-13` beta header [api:build-with-claude/structured-outputs].
- **Design inside the supported subset.** Objects need `additionalProperties: false`; `enum` and `const` take scalars only; use `anyOf`, not `oneOf` or `not`; no recursion, numeric bounds, string lengths or `minItems` above 1. Unsupported keywords return 400 [api:build-with-claude/structured-outputs]. SDK helpers move unsupported constraints into field descriptions; only a helper that validates the response enforces them, so check yours or validate in code [api:build-with-claude/structured-outputs].
- **Know the shape rules.** A map or dict field has no listed keys, so Claude can only return `{}`; use an array of `{key, value}` objects. Required properties come first in the output, then optional ones [api:build-with-claude/structured-outputs].
- **Stay under the complexity limits.** Per request: 20 strict tools, 24 optional parameters and 16 union-typed parameters across all strict schemas, plus internal grammar limits and a 180-second compile timeout. To cut complexity, make only critical tools strict, make parameters required, flatten nesting, or split requests [api:build-with-claude/structured-outputs].
- **Handle what the guarantee leaves out.** A safety refusal returns HTTP 200 with `stop_reason: "refusal"` and may not match the schema; `max_tokens` can cut the JSON short; string `enum` values may differ in capitalisation [api:build-with-claude/structured-outputs]. Do not include a property that asks for step-by-step reasoning, which risks a `reasoning_extraction` refusal, and request a brief explanation field instead [api:build-with-claude/structured-outputs].
- **Mind cost and caching.** The first request with a new schema waits for grammar compilation; grammars stay cached 24 hours from last use, and changing the schema structure recompiles. The format adds an injected system prompt, and changing `output_config.format` invalidates the prompt cache for that conversation [api:build-with-claude/structured-outputs].
- **Citations need another route.** Citations plus `output_config.format` is a 400. Ask for one `field: value` line per field, each cited, and parse the lines in code; a prompt that demands JSON only can come back with few or no citations [api:build-with-claude/citations].

Rejected: a JSON schema pasted into the prompt plus parse-and-retry; it costs a retry loop the API now removes, and prefill no longer rescues it [api:build-with-claude/structured-outputs].

**When not to use this.** If a human reads the output, ask for the format in the prompt; constrained decoding is for code that parses. If you need Claude to act rather than report, use tools (S22). Add code checks only for rules your labelled set shows failing, and prefer a code check to a second model call.

## Build it

### With the API

1. Model the schema as a type with every field required; express "absent" as a nullable type and closed sets as lowercase literals. Call `parse()`, check the stop reason, then read the result [api:build-with-claude/structured-outputs]:
   ```python
   from typing import Literal, Optional
   from pydantic import BaseModel
   import anthropic

   class Invoice(BaseModel):
       vendor: str
       invoice_number: str
       total: float
       currency: Literal["usd", "eur", "gbp"]
       due_date: Optional[str]          # null when the document shows none

   client = anthropic.Anthropic()
   resp = client.messages.parse(model=MODEL, max_tokens=4096, output_format=Invoice,
       messages=[{"role": "user", "content": f"Extract the invoice fields.\n<document>{text}</document>"}])
   if resp.stop_reason != "end_turn":
       route_to_review(resp)            # refusal, max_tokens or another stop
   else:
       invoice = resp.parsed_output
   ```
   `MODEL` is a current model id from the models overview. Without the helper, send `output_config={"format": {"type": "json_schema", "schema": SCHEMA}}` and read the JSON from the text block [api:build-with-claude/structured-outputs].
2. Run business rules in code (totals match line items, dates parse, IDs exist). On failure, append the response and a user message naming the failing fields, and ask for a corrected answer. Cap retries and send what still fails to review.
3. For tool arguments in the same request, add `"strict": true` beside `name`, `description` and `input_schema` on the tools whose inputs drive side effects [api:agents-and-tools/tool-use/strict-tool-use].

### With the Agent SDK or Claude Code

- **Agent SDK:** pass `output_format={"type": "json_schema", "schema": schema}` (TypeScript `outputFormat`). Read `structured_output` from the result message only when `subtype` is `success`, `is_error` is false and the field is present; `error_max_structured_output_retries` means no attempt validated. The SDK validates with JSON Schema draft-07, so convert Zod schemas with `target: "draft-7"`, and skip the `StructuredOutput` tool calls when you log steps [cc:agent-sdk/structured-outputs].
- **Headless Claude Code:** `claude -p "..." --output-format json --json-schema '<schema>'` puts the result in `structured_output`; the field is absent when no valid output was produced, so check for it [cc:headless].

## Verify

- Lint: check.py does not read request code. If the extractor runs through Claude Code in CI, `python scripts/check.py .` still catches literal secrets in that repo's settings and `.mcp.json`.
- Test: run 20 real documents, including one with a missing due date, one with an unusual currency and one run with `max_tokens` set to 50. Pass if every `end_turn` response parses, the missing date comes back `null` rather than invented, currency matches case-insensitively, and the short run is routed to review instead of parsed.
- Eval: score a labelled set of documents with expected values per field by exact match, and count refusals and `max_tokens` stops; rerun it on every schema or model change. Record a case with `python scripts/scaffold.py eval-case --out . --set name=invoice-missing-due-date --set "prompt=Extract the invoice fields from the attached PDF; it has no due date."`, keep `prompt.md` and `graders/criteria.md`, delete `graders/skill-fired.md`, and replay it through your extractor.

## Pitfalls

- **Prefill after an upgrade**: every request returns 400 → the code prefills the last assistant turn → move the format to `output_config.format` and preamble rules to the system prompt [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- **Forced fake tool**: 400 after moving to Opus 5.5, Sonnet 5.5, or Fable or Mythos 5.1 and later → `tool_choice` forces an extraction tool → structured outputs, or `auto` with a strict tool [api:agents-and-tools/tool-use/define-tools].
- **Empty map**: a dict field always comes back `{}` → no keys listed under `additionalProperties: false` → an array of `{key, value}` items [api:build-with-claude/structured-outputs].
- **Parsing a refusal**: the parser crashes or stores junk → `refusal` or `max_tokens` treated as success → branch on `stop_reason` first; raise `max_tokens` for truncation [api:build-with-claude/structured-outputs].
- **Casing drift**: `Neutral` is not in your lowercase enum → capitalisation is not guaranteed → compare case-insensitively and avoid labels that differ only by case [api:build-with-claude/structured-outputs].
- **Schema too complex**: 400 "Schema is too complex for compilation" → too many optional or union parameters across strict schemas → make fields required, flatten, or split the request [api:build-with-claude/structured-outputs].

## From practice

- Use required-plus-nullable for every extraction field. A field that is not required may be skipped when Claude is unsure; one that is required but not nullable invites a made-up value; required and nullable gives an honest `null` (B16 ch.5).
- Bound the retry at two and send back the failing output with its exact validation error. Retry only when the model misread the source; when the document itself disagrees, such as a printed total that differs from the sum of the lines, keep both values and route the case to review instead of asking again (B16 ch.5).
- Schema-valid is not correct or allowed: a well-formed record can still name the wrong account or an action the caller may not take. Check targets and permissions in code before anything acts on the output (B04 app. C).
- Report accuracy per field and per document type, not one overall number; a strong average can hide a field that fails on one supplier's layout (B16 ch.5).

## References

- api:build-with-claude/structured-outputs: `output_config.format`, guarantees, JSON Schema subset, SDK transformation, map fields, property order, complexity limits, invalid outputs, grammar and prompt caching, deprecated `output_format`, prefill incompatibility.
- api:agents-and-tools/tool-use/strict-tool-use: `strict: true` on tool definitions.
- api:build-with-claude/prompt-engineering/claude-prompting-best-practices: prefill 400 from Claude 4.6 and Mythos Preview; migrations for format, preambles and classification.
- api:agents-and-tools/tool-use/define-tools: models and the manual-thinking setting that reject forced `tool_choice`; `auto` with strict tools instead.
- api:test-and-evaluate/strengthen-guardrails/increase-consistency: structured outputs for guaranteed conformance; prompt techniques for loose consistency.
- api:build-with-claude/citations: citations with `output_config.format` is a 400; cited `field: value` lines; JSON-only prompts lose citations.
- cc:agent-sdk/structured-outputs: SDK option, result checks, `error_max_structured_output_retries`, draft-07, `StructuredOutput` tool.
- cc:headless: `--json-schema` and the `structured_output` field.

Links: run python scripts/cite.py S28

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.5 (prompt engineering and structured output).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, appendix C (prompt engineering).
