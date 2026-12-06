---
id: S27
title: Ground an agent in a knowledge base
audience: agent-builder
tags: [context, api, architecture, evals]
triggers: [RAG with Claude, knowledge base agent, contextual retrieval, chunking strategy, embeddings with Claude, hybrid search with BM25, agent answers from our docs, vector database, retrieval quality, company knowledge bot, reranking, search_result blocks]
summary: A retrieval design sized to the corpus (whole corpus in a cached prompt, agentic search, or contextual retrieval with hybrid search and reranking), served to Claude as citable search results, with retrieval and answers scored separately.
official_refs: [eng:contextual-retrieval, eng:effective-context-engineering-for-ai-agents, api:build-with-claude/embeddings, api:build-with-claude/search-results, api:build-with-claude/prompt-caching, api:build-with-claude/context-windows, api:build-with-claude/token-counting, api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations, blog:how-anthropic-enables-self-service-data-analytics-with-claude]
further_reading: [B13 ch.36, B04 ch.7, B12 ch.7]
verified_on: 2026-12-06
---
# Ground an agent in a knowledge base

## You are here when

- "I want Claude to answer from our docs, wiki and tickets."
- The answer exists in the knowledge base, but retrieval never surfaces it.
- Questions with exact identifiers (an error code, a SKU) fail while paraphrased ones work.
- Retrieved chunks lack their context: "revenue grew 3%" with no company or quarter attached.
- "Which embedding model does Claude use?"

## Decide first

1. **How big is the corpus?** Default: under about 200,000 tokens, no retrieval at all; the whole corpus goes in a cached prompt.
2. **Code or prose?** Default: code and other live files get agentic search (grep, glob, read); prose asked about in paraphrase gets embeddings plus BM25.
3. **Do queries carry exact identifiers?** Default: yes, so add lexical search next to embeddings.
4. **How fast does it change?** Default: fast-changing knowledge is fetched on demand from the system that owns it; slow, high-stakes knowledge gets a curated index with a named owner.
5. **Must answers cite?** Default: yes. Return chunks as `search_result` blocks; citation design is S37.

## Recommended design

Retrieval exists to put the few right tokens in front of Claude. More chunks raise the chance the answer is present but can distract the model [eng:contextual-retrieval], and recall degrades as the context grows [api:build-with-claude/context-windows]. Climb only as far as the corpus forces you.

- **Small corpus: skip RAG.** Below about 200,000 tokens (roughly 500 pages), Anthropic's advice is to put the entire knowledge base in the prompt and cache it [eng:contextual-retrieval]. Place the documents above the question, wrap each in `<document>` with `<source>` and `<document_content>`, and ask for relevant quotes before the answer; a question at the end scored up to 30 percent better on multi-document inputs [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Windows now reach 1M tokens on current models [api:build-with-claude/context-windows], but test before raising the line.
- **Cache the corpus.** Prefixes cache in the order tools, system, messages up to a `cache_control` breakpoint; put the breakpoint at the end of the corpus, not on the changing question. Content below the model's minimum (512 to 4,096 tokens) is silently uncached [api:build-with-claude/prompt-caching].
- **Code and live data: search, not an index.** Claude Code loads CLAUDE.md up front and finds the rest with glob and grep at runtime, which avoids stale indexes; the cost is slower exploration that needs good tools [eng:effective-context-engineering-for-ai-agents].
- **Large prose corpus: contextual retrieval.** Chunk to a few hundred tokens. For each chunk, have Claude write 50 to 100 tokens that place it in its document, and prepend that text before embedding and before building the BM25 index. Query both indexes, fuse and deduplicate the ranks, rerank about 150 candidates and pass the top 20 [eng:contextual-retrieval]. In Anthropic's tests, top-20 retrieval failures fell 35% with contextual embeddings, 49% adding contextual BM25, and 67% adding reranking; 20 chunks beat 5 or 10 [eng:contextual-retrieval]. Generating the chunk context is cheap because the whole document is cached once and reused for each of its chunks [eng:contextual-retrieval].
- **Embeddings come from a provider.** Anthropic has no embedding model of its own; the docs name Voyage AI as one provider [api:build-with-claude/embeddings].
- **Serve results as `search_result` blocks.** Each carries a stable `source` (a URL or an ID such as `kb://article-1234`), a `title` and text `content` blocks; Claude cites them as it cites web results. Return only the most relevant results, and when a search finds nothing return a plain text block saying so instead of raising an error [api:build-with-claude/search-results].
- **Distil past work instead of indexing it raw.** Anthropic's data team found retrieval over thousands of raw past queries barely moved accuracy; per-domain reference docs owned by people did better [blog:how-anthropic-enables-self-service-data-analytics-with-claude]. Governed vocabulary is S03.
- **Let it say "not found".** Explicit permission to say it does not know, and an instruction to use only the provided material, cut hallucinations [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations].

Rejected: a vector database as the first step; a small corpus fits in a cached prompt and code is better served by search over the live tree [eng:contextual-retrieval] [eng:effective-context-engineering-for-ai-agents].

**When not to use this.** If the knowledge already sits behind a search API, expose that API as a tool (S22, S23) before building an index. Context levers for long runs are S26, citations and conflicting sources S37, retrieval evals in depth S30.

## Build it

### With the API or Agent SDK

1. **Size the corpus** with the token counting endpoint against the model you will run; Claude 4.7 and later produce about 30 percent more tokens for the same text, so do not reuse old counts [api:build-with-claude/token-counting].
2. **Under the line:** put the role in the first system block, the corpus in a second system block ending in `cache_control`, and the question in the user turn with a request to quote first [api:build-with-claude/prompt-caching] [api:build-with-claude/prompt-engineering/claude-prompting-best-practices]. Stop here if the evals pass.
3. **Over the line, code:** give the agent read-only search tools over the live tree and skip the index [eng:effective-context-engineering-for-ai-agents].
4. **Over the line, prose:** run the contextual retrieval pipeline offline with a small current model and the document cached per call; index embeddings and BM25 on the contextualized chunks; fuse, rerank, keep about 20 [eng:contextual-retrieval].
5. **Expose one search tool** whose result is only `search_result` blocks:
   ```json
   {"type": "tool_result", "tool_use_id": "toolu_...", "content": [
     {"type": "search_result", "source": "kb://refund-policy/v7", "title": "Refund policy v7 (effective 2026-10-01)",
      "content": [{"type": "text", "text": "Refunds are issued within 14 days of approval."}],
      "citations": {"enabled": true}}]}
   ```
   Every block in that `tool_result` must be a `search_result`, and citation settings must match across all results in the request [api:build-with-claude/search-results].
6. **Instruct:** tell Claude to answer only from the results, cite them, and say when they do not contain the answer [api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations].
7. Record the choice: `python scripts/scaffold.py design-doc --out . --set "title=Knowledge grounding for the support agent"`, with corpus size, change rate and the rejected option in the Decisions table.

## Verify

- Lint: if the distilled reference docs ship as a skill, for example `.claude/skills/kb-reference`, run `python scripts/check.py .claude/skills/kb-reference`. check.py does not test retrieval.
- Test: ask one question that hinges on an exact identifier, one paraphrase of a known answer, and one the corpus cannot answer. Pass if the first two cite the right chunk and the third says the answer is not in the knowledge base.
- Eval: score retrieval and answers separately. For retrieval, use the metric Anthropic used, 1 minus recall@20: the share of relevant chunks missing from the top 20 [eng:contextual-retrieval]; for answers, grade faithfulness to the retrieved chunks. Rerun after each pipeline stage and keep only stages that lower the failure rate (S30).

## Pitfalls

- **Exact-match miss**: "error TS-999" returns generic error pages → embeddings alone blur identifiers → add BM25 next to embeddings [eng:contextual-retrieval].
- **Orphan chunk**: the right chunk is found but the answer names the wrong company or quarter → the chunk lost its document context → prepend generated chunk context [eng:contextual-retrieval].
- **Window flood**: answers get worse as top-k rises → extra chunks distract the model → rerank and compare 5, 10 and 20 on your evals [eng:contextual-retrieval].
- **Mixed tool result**: validation error on the tool result → a text block sits next to `search_result` blocks → move the text inside one result's `content`, where it also becomes citable [api:build-with-claude/search-results].
- **Uncached corpus**: every question bills the full corpus at input price → breakpoint on the changing question, or corpus under the minimum length → breakpoint at the corpus end; confirm `cache_read_input_tokens` is non-zero [api:build-with-claude/prompt-caching].

## From practice

- Retrieve wide, rerank narrow: a cheap first pass with generous recall, then a reranker that keeps a few; raising k to fix misses floods the window with distractors (B13 ch.36).
- Diagnose which half failed before tuning: a fact that never reached the window needs better retrieval, while confident use of an outdated document needs that document corrected, not a new reranker (B13 ch.36).
- Give each source a staleness budget (zero for live state), a `last_verified` field on curated entries and a retrieved-at stamp on fetched passages, and act on a breach (B13 ch.36).
- For prose another system owns, try its own search API through MCP before building an index; the staleness problem stays with the data's owner (B13 ch.36).
- Choose retrieval by volatility: a curated index for slow, accuracy-critical knowledge, on-demand retrieval for fast-changing knowledge, graph retrieval only for stable, multi-hop relations (B04 ch.7).
- Build retrieval test questions from chunks, add distractor chunks that share wording but lack the answer, and cross-tabulate retrieval hits against answer correctness (B12 ch.7).

## References

- eng:contextual-retrieval: the 200,000-token line, contextual embeddings and BM25, rank fusion, reranking 150 to 20, measured failure reductions, cached context generation, chunk-count trade-off.
- eng:effective-context-engineering-for-ai-agents: just-in-time search over the live tree versus pre-built indexes.
- api:build-with-claude/embeddings: no Anthropic embedding model; Voyage AI as a provider.
- api:build-with-claude/search-results: `search_result` schema, stable sources, result limits, empty results, tool-result and citation rules.
- api:build-with-claude/prompt-caching: prefix order, breakpoint placement, minimum cacheable length.
- api:build-with-claude/context-windows: 1M windows and degradation as context grows.
- api:build-with-claude/token-counting: counting per model and the newer tokenizer.
- api:build-with-claude/prompt-engineering/claude-prompting-best-practices: documents first, query last, document tags, quotes first.
- api:test-and-evaluate/strengthen-guardrails/reduce-hallucinations: permission to say "I don't know", restricting to provided documents.
- blog:how-anthropic-enables-self-service-data-analytics-with-claude: raw past-query retrieval barely helped; distilled, owned reference docs.

Links: run python scripts/cite.py S27

## Further reading

- Harness Engineering, Ian Johnson, ch.36 (retrieval as a harness job).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.7 (context engineering, RAG variants and on-demand retrieval).
- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.7 (evaluating retrieval and generation).
