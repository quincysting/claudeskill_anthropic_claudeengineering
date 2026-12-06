---
id: S37
title: Preserve provenance and cite sources
audience: agent-builder
tags: [quality, api, context, evals]
triggers: [cite sources, citations API, where did this answer come from, provenance across several sources, conflicting sources, hallucinated facts, research agent with citations, search_result blocks, fact-check the agent, show uncertainty in answers, cited_text, char_location]
summary: Every claim tied to a source span through the Citations API or search_result blocks, conflicts and gaps reported instead of averaged away, and claims without a source dropped.
official_refs: [api:build-with-claude/citations, api:build-with-claude/search-results, blog:introducing-citations-api, api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations, eng:multi-agent-research-system, blog:how-anthropic-enables-self-service-data-analytics-with-claude, blog:claude-tag-guide-for-startups, api:build-with-claude/prompt-caching]
further_reading: [B14 ch.3, B01 ch.11, B01 ch.12, B15 ch.3, B16 ch.10]
verified_on: 2026-12-06
---
# Preserve provenance and cite sources

## You are here when

- "Where did this answer come from?" and nobody can say.
- Reviewers reread a whole contract to check one number.
- The agent states a figure that appears in none of the documents.
- Two sources disagree and the answer quietly picks one, or blends them into a third value.
- A research agent's report links pages that do not support its claims.

## Decide first

1. **Your documents or your retrieval results?** Default: whole files (PDF, text) go in `document` blocks with citations on; chunks from your own search come back as `search_result` blocks.
2. **How fine must a citation be?** Default: sentences, from plain-text documents. For rows, bullets or transcript turns, use custom content documents or one text block per citable unit.
3. **What if sources conflict?** Default: rank your sources. The authoritative one wins and the stale one is named; with no ranking, the answer says the sources disagree and cites both.
4. **Structured output too?** Default: not in the same request; ask for one cited line per field and parse it in code.
5. **What happens to an unsupported claim?** Default: remove it and mark the gap.

## Recommended design

Prompting Claude to cite was inconsistent and expensive to maintain; in Anthropic's evaluations the built-in citations beat most custom implementations, raising recall accuracy by up to 15% [blog:introducing-citations-api]. The API parses each citation into the quoted text and its location in your source [api:build-with-claude/citations], so a reviewer checks a span, not a document.

- **Documents: turn citations on per document.** Set `citations.enabled` on each document; one request cannot mix enabled and disabled documents, and only text is citable, not images [api:build-with-claude/citations]. Plain text cites character ranges (0-indexed, end exclusive), PDFs cite page ranges (1-indexed), custom content cites block indices. `title` and `context` reach the model but are never cited, so `context` is the place for owner, version and date [api:build-with-claude/citations].
- **Your retrieval: `search_result` blocks.** Give each result a stable `source` and a `title`; citations come back as `search_result_location` with `source`, `title`, `cited_text` and block indices, and a whole text block is the smallest unit Claude cites [api:build-with-claude/search-results]. The retrieval side is S27.
- **Choose granularity by how you package content.** One plain-text document per retrieved chunk gives sentence-level citations inside it; custom content documents keep your chunks as they are [api:build-with-claude/citations]; for search results, split content into smaller text blocks [api:build-with-claude/search-results].
- **Cost.** Input tokens rise slightly; `cited_text` counts neither as output nor as input when sent back [api:build-with-claude/citations]. Cache the source documents, not the citation blocks [api:build-with-claude/citations]; switching citations on or off changes the system prompt and invalidates the cache from there [api:build-with-claude/prompt-caching].
- **Structured data with citations.** Citations together with `output_config.format` return 400, and a prompt demanding only JSON yields few or no citations. Ask for one "field: value" line per field, cite each, parse in code, and confirm in code that no field is empty or uncited, since the API promises neither [api:build-with-claude/citations]. Schema work is S28.
- **No source, no claim.** Give Claude permission to say it does not know, ask for exact quotes first on long documents, restrict it to the provided material, and have it check each claim against a supporting quote and retract any it cannot support [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations].
- **Conflicts are reported, not merged.** The company-brain instruction in Anthropic's Claude Tag guide tells Claude to link its sources, settle a disagreement by checking the authoritative source (the code), flag the stale document, and name the owner when unsure; the guide's triage instruction adds keeping what was verified apart from what was inferred [blog:claude-tag-guide-for-startups].
- **Research agents get a citation pass.** Anthropic's research system hands the finished report and its sources to a citation agent that locates support for each claim; its judge scores citation accuracy and source quality, and source-quality guidance stopped agents preferring content farms over authoritative sources [eng:multi-agent-research-system].
- **Say how far to trust the answer.** Anthropic's analytics agent ends each reply with the source tier, data freshness and owner; the footer cannot make an answer right, though it tells the reader what to double-check [blog:how-anthropic-enables-self-service-data-analytics-with-claude].

Rejected: asking the model to write its own reference list, since prompted citations were less consistent and less accurate than the built-in feature [blog:introducing-citations-api].

**When not to use this.** A creative or conversational reply with no factual claims needs none of it. When a citation must also gate an action (sending, paying), add approval (S29); multi-agent fan-out is S25.

## Build it

### With the API or Agent SDK

1. **Send documents with citations on**, metadata in `context`:
   ```json
   {"type": "document",
    "source": {"type": "text", "media_type": "text/plain", "data": "Refunds are issued within 14 days of approval. ..."},
    "title": "Refund policy v7",
    "context": "owner: billing-ops; effective: 2026-10-01; authority: canonical",
    "citations": {"enabled": true}}
   ```
   Large files can be referenced from the Files API with `"source": {"type": "file", "file_id": ...}` [api:build-with-claude/citations].
2. **Rows and bullets:** use a custom content source, `{"type": "content", "content": [{"type": "text", "text": "..."}]}`, one block per citable unit [api:build-with-claude/citations].
3. **Retrieval tools** return only `search_result` blocks with citations enabled on all of them; with the web search tool in the same request, citations must be on for every result [api:build-with-claude/search-results].
4. **System prompt rules:** answer only from the sources; cite every factual sentence; if sources disagree, prefer the one marked canonical and name the other; otherwise say they disagree and cite both; say "not in the sources" rather than guess [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations] [blog:claude-tag-guide-for-startups].
5. **Post-check in code:** read text blocks in order; any sentence carrying a number, date or name without a citation is sent back for a supporting quote or removed. Streaming delivers citations as `citations_delta` events [api:build-with-claude/citations].
6. **Footer:** render source titles, versions from `context`, and freshness under each answer [blog:how-anthropic-enables-self-service-data-analytics-with-claude].

## Verify

- Lint: if the grounding rules ship as a skill named `grounded-answers`, run `python scripts/check.py skills/grounded-answers`; check.py does not inspect API responses.
- Test: for every `char_location` citation, assert that the source text sliced by `start_char_index` and `end_char_index` equals `cited_text`; then ask a question the documents cannot answer. Pass if every slice matches and the answer says the information is missing, with no uncited figure.
- Eval: grade each answer on factual accuracy and citation accuracy (does the cited span support the claim), as Anthropic's research judge does [eng:multi-agent-research-system]; include a conflict case where two documents disagree and one is marked canonical. If the rules ship as a plugin skill, start from `python scripts/scaffold.py eval-case --out . --set name=conflicting-sources --set skill=grounded-answers --set "prompt=What is our refund window? Check both policy files."` (S30).

## Pitfalls

- **Mixed citation settings**: the request fails → some documents or search results have citations on and others off → enable on all or none [api:build-with-claude/citations] [api:build-with-claude/search-results].
- **Citations with a schema**: 400 → `output_config.format` in the same request → one cited line per field, parsed in code [api:build-with-claude/citations].
- **JSON-only prompt**: almost no citations → the prompt asks for nothing but JSON → use the line-per-field prompt [api:build-with-claude/citations].
- **Citation too coarse**: each citation returns a whole page or chunk → one large block, or a PDF where sentence chunking is not what you need → split into smaller blocks or use custom content [api:build-with-claude/search-results] [api:build-with-claude/citations].
- **Uncited figure ships**: a number with no source reaches the reader → no check after generation → require a citation per factual line and retract the rest [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations].
- **Content-farm sources**: a research answer cites low-quality pages → no source-quality guidance → add source-ranking heuristics and judge source quality [eng:multi-agent-research-system].

## From practice

- Give every fact a state: current, superseded or disputed. A disputed fact is reported as disputed first, with both sources, and no winner is chosen (B14 ch.3).
- Record provenance on each claim and rank it by how re-checkable it is: code and commits strong, chat medium, inferred weakest. Never invent a source reference; write "unknown", flag the fact as inferred, and say so in any answer that relies on it (B14 ch.3).
- Draw claims only from a folder of mirrored authoritative sources kept physically apart from secondary material, and omit any fact you cannot trace to a file there (B01 ch.11; B01 ch.12).
- Ask the model to label each statement as a sourced fact, its own assumption or a recommendation, so the output carries its provenance (B15 ch.3).
- When you need JSON and citations, generate the cited answer first and restructure it in a second call (B16 ch.10).

## References

- api:build-with-claude/citations: enabling per document, no mixing, document types and index formats, `title` and `context`, chunking per document, token costs, structured-output conflict and the line-per-field method, caching documents, Files API sources, `citations_delta`.
- api:build-with-claude/search-results: `search_result` schema, `search_result_location` fields, block granularity, all-or-nothing citations, web search rule.
- blog:introducing-citations-api: built-in citations versus prompted ones, the up-to-15% recall gain.
- api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations: "I don't know", quotes first, verify and retract, restrict to documents.
- eng:multi-agent-research-system: citation agent, judge rubric with citation accuracy and source quality, content-farm bias.
- blog:how-anthropic-enables-self-service-data-analytics-with-claude: provenance footer with tier, freshness and owner.
- blog:claude-tag-guide-for-startups: link sources, check the authoritative source on conflict, flag stale docs, separate verified from assumed, tag the owner.
- api:build-with-claude/prompt-caching: the citations toggle invalidates the cache.

Links: run python scripts/cite.py S37

## Further reading

- Build the Dreaming Loop: Obsidian + Claude Code, J Cook, ch.3 (fact states and provenance).
- 101 Claude Code Tips: A Battle-Tested Field Guide for Agentic Coding, Zenva Academy, ch.11 and ch.12 (sourced content and source-of-truth folders).
- Practical Claude for Business, Anton Voroniuk, ch.3 (research with verified facts kept apart from assumptions).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.10 (citations in integration).
