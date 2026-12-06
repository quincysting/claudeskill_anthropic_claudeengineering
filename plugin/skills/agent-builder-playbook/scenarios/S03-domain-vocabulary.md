---
id: S03
title: Give the agent a shared domain vocabulary
audience: both
tags: [architecture, context, skills, api]
triggers: [ontology, glossary, domain model, business terms, terminology, semantic layer, bounded context, data dictionary, canonical metric definitions, taxonomy, domain-driven design, wrong meaning of customer]
summary: A human-owned glossary that Claude Code loads through CLAUDE.md and a router skill, or that an API agent reads through a cached prompt and a lookup tool, so every domain term resolves to one governed meaning.
official_refs: [blog:how-anthropic-enables-self-service-data-analytics-with-claude, api:agents-and-tools/agent-skills/best-practices, cc:memory, cc:skills, cc:agent-sdk/skills, cc:agent-sdk/modifying-system-prompts, api:agents-and-tools/tool-use/define-tools, api:agents-and-tools/tool-use/strict-tool-use, api:build-with-claude/structured-outputs, api:build-with-claude/prompt-caching, cc:plugin-evals]
further_reading: [B13 ch.15, B04 ch.19]
verified_on: 2026-12-05
---
# Give the agent a shared domain vocabulary

## You are here when

- "I want to apply an ontology to my agent but don't know how."
- Claude reads "customer" as a login user in one task and a paying account in the next.
- Answers look right but use a near-duplicate table or metric, not the governed one.
- New code adds a second name for a concept the codebase already has.
- A data dictionary, semantic layer or wiki of definitions exists, and the agent never consults it.

## Decide first

1. **Where does the agent run?** Default: Claude Code, or the Agent SDK over a repo, gets a glossary file plus a router skill. A Messages API agent gets the core terms in its cached system prompt plus a term-lookup tool.
2. **How many terms?** Default: up to a few dozen core terms in one glossary imported from CLAUDE.md. Beyond that, or across several domains, use a router skill with one reference file per domain.
3. **Who owns each definition?** Default: a named person per domain. Claude may draft wording; a human approves the meaning.
4. **Is there a machine-readable source of truth (semantic layer, schema, typed domain model)?** Default: rank it first and tell the agent to query it before reading glossary prose.
5. **Must code identifiers match the terms?** Default: yes, checked in CI with `check.py --code`.

## Recommended design

Most wrong answers start with mapping a word in the request to the wrong entity; once that mapping is right, the query or edit is the easy part. Anthropic's data team traces its errors to three causes: ambiguous concept-to-entity mapping, knowledge going stale, and the agent not finding what is documented [blog:how-anthropic-enables-self-service-data-analytics-with-claude]. Each layer below targets one of them.

- **One governed meaning per term, owned by a human.** Shrink the candidates: keep one canonical source per concept and deprecate near-duplicates [blog:how-anthropic-enables-self-service-data-analytics-with-claude]. Claude drafts descriptions; a person owns the definition, because metric definitions an LLM generated from raw tables and query logs carried the ambiguity forward and scored worse on Anthropic's evals than a smaller curated set [blog:how-anthropic-enables-self-service-data-analytics-with-claude]. Use one term per concept in everything the agent reads [api:agents-and-tools/agent-skills/best-practices].
- **A trust order the agent must follow.** Machine source first, curated reference second, raw exploration last. Write "query the canonical source first" as a required step and list the usual excuses for skipping it, each with its rebuttal. Answer agents end each reply with the source tier, data freshness and owner, so readers know what to double-check [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **Load by scope, not all at once.** CLAUDE.md is context loaded every session, an `@path` import loads with it and saves nothing, and each file should stay under 200 lines [cc:memory]. So import only the core glossary. Terms that matter in one directory go in a `.claude/rules/` file with `paths:`, which loads when Claude reads, writes or edits a matching file [cc:memory]. Domain detail goes in a knowledge skill: its description decides when Claude loads it, and a thin SKILL.md routes to one reference file per domain, each linked directly from SKILL.md and read only when needed [cc:skills] [api:agents-and-tools/agent-skills/best-practices].
- **Reference files written for retrieval.** Per domain: what it means in plain words, what one record represents, how the same concept is named in different tables or modules, when to use each source and when not, and known traps. Distill past queries and tickets into these files; raw access to thousands of old queries barely moved accuracy in Anthropic's ablation [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **Docs change in the same PR as the code.** Keep the glossary and reference files in the repo beside the models or modules they describe, and flag any change to a governed model that leaves its doc untouched. Anthropic's accuracy fell sharply within a month before it did this [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **API agents get the same content through other channels.** Put the core glossary in the system prompt ahead of a cache breakpoint: the cached prefix runs `tools`, `system`, `messages` in that order, and an edit at one level invalidates it and every level after [api:build-with-claude/prompt-caching]. Serve detail through a lookup tool whose description says when to call it and when not [api:agents-and-tools/tool-use/define-tools], with the term parameter limited to canonical names by an `enum` under `"strict": true` [api:agents-and-tools/tool-use/strict-tool-use].

Rejected: generating the ontology from schemas or logs, or pointing retrieval at raw past work; Anthropic measured the first as net-negative and the second as flat [blog:how-anthropic-enables-self-service-data-analytics-with-claude].

**When not to use this.** If the code already names a handful of terms clearly and Claude reads them right, one CLAUDE.md line per term is enough. Stop at the imported glossary until an eval shows a domain failing, then add the router skill. A glossary is guidance, not enforcement [cc:memory]: a rule that must always hold belongs in a hook or CI (S08).

## Build it

### In Claude Code

1. Create the glossary: `python scripts/scaffold.py glossary --out . --set domain=billing` writes `docs/glossary.md` with the columns Term, Meaning, Code identifier, Banned synonyms. Fill in the ten terms Claude gets wrong most often. Each Meaning says what the term excludes; each Code identifier is the name the code really uses.
2. Load the core: add the line `@docs/glossary.md` to CLAUDE.md. If there is no CLAUDE.md yet, run `python scripts/scaffold.py claude-md --out .` first.
3. Scope a local term with a rule file, for example `.claude/rules/billing-terms.md`:
   ```markdown
   ---
   paths:
     - "src/billing/**"
   ---
   In this directory "account" means `BillingAccount`, never the login `User`.
   ```
4. Past a few dozen terms, add the router skill: `python scripts/scaffold.py skill --out .claude/skills --set name=domain-knowledge --set "what=Routes business terms and metrics to the governed definition and the domain reference file" --set "when=the user names a business term, metric or entity such as account, customer or ARR"`. Replace its body with a router:
   ```markdown
   ## Step 1: canonical source first
   Resolve every metric through the semantic-layer tool. Use the files below only when it has no match.
   ## Domains: read only the one you need
   - Billing: invoices, ARR, billing accounts → [references/billing.md](references/billing.md)
   - Growth: active users, retention → [references/growth.md](references/growth.md)
   ## Ask before answering
   - "account" can mean BillingAccount or the login User.
   ```
   Replace `references/details.md` with one file per domain, and give any file over 100 lines a table of contents [api:agents-and-tools/agent-skills/best-practices].
5. Add the drift check to CI: `python scripts/check.py docs/glossary.md --code src --strict`. It fails on a term defined twice and, with `--strict`, on a banned synonym found in code. Add a review rule that a change to a governed model or module must also touch its reference file [blog:how-anthropic-enables-self-service-data-analytics-with-claude].

### With the API or Agent SDK

- **Agent SDK:** reuse the same files. CLAUDE.md and project skills load from the `project` setting source, which default `query()` options include [cc:agent-sdk/modifying-system-prompts]. If you set sources yourself, keep it: `ClaudeAgentOptions(setting_sources=["user", "project"], skills="all")` [cc:agent-sdk/skills].
- **Messages API:** put the role and the core glossary in the first system block and mark that block with `cache_control`; per-request context goes after it [api:build-with-claude/prompt-caching]. Change the glossary in releases, not per request. Add the lookup tool:
  ```json
  {"name": "lookup_term",
   "description": "Returns the governed definition, code identifier, canonical source and owner of one business term. Call it before using a listed term in a query, edit or answer, and when the user's word may be a synonym of one. Do not call it for ordinary words. If nothing fits, tell the user and ask instead of guessing.",
   "strict": true,
   "input_schema": {"type": "object", "additionalProperties": false, "required": ["term"],
     "properties": {"term": {"type": "string", "enum": ["billing_account", "active_customer", "arr"]}}}}
  ```
  For a vocabulary too large for an enum, accept a free-text `query` and resolve synonyms in your own code.
- **One source, many surfaces:** publish from the repo on merge, so IDE users, hosted agents and MCP clients all read the same files [blog:how-anthropic-enables-self-service-data-analytics-with-claude].

## Verify

- Lint: `python scripts/check.py CLAUDE.md docs/glossary.md .claude/skills/domain-knowledge --code src --strict`.
- Test: in a fresh session run `/context all` and confirm CLAUDE.md is listed under Memory files [cc:memory]. Then ask "How many active customers did we have last month?" Pass if Claude names the governed definition or asks which one you mean, opens only the growth reference file, and uses the code identifier from the glossary.
- Eval: keep a few dozen question and answer pairs per domain, pinned to a data snapshot or graded on the query rather than the number, and post the before and after scores in every PR that edits the glossary or a reference file [blog:how-anthropic-enables-self-service-data-analytics-with-claude]. If the skill ships in a plugin, start from `python scripts/scaffold.py eval-case --out . --set name=active-customer --set skill=domain-knowledge --set "prompt=How many active customers did we have last month?"`, run `claude plugin eval .`, and judge the difference between the WITH and W/OUT columns, not the raw score [cc:plugin-evals].

## Pitfalls

- **Generated ontology**: definitions read well but evals get worse → an LLM wrote them from tables and logs → a human owns each definition; Claude drafts wording only [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **Glossary rot**: accuracy slides weeks after launch → the docs live away from the code and nobody updates them → same-PR rule, review flag, `check.py` in CI [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **CLAUDE.md that keeps growing**: adherence drops and every session pays for hundreds of terms → imports cost the same as inline text → keep the core under 200 lines and move domains into skill references [cc:memory].
- **Nested references**: Claude previews a file with `head` and misses the definition → reference files point to further reference files → link every file directly from SKILL.md [api:agents-and-tools/agent-skills/best-practices].
- **Skipped canonical source**: the agent hand-writes a filter the semantic layer already defines → the skill presents the source as optional → make it the required first step and rebut the usual excuses [blog:how-anthropic-enables-self-service-data-analytics-with-claude].
- **Enum casing**: the tool receives `Active_customer` with no error → structured outputs don't guarantee the capitalization of enum values → use lowercase identifiers and compare case-insensitively [api:build-with-claude/structured-outputs].

## From practice

- Give each entry four parts: the term in the code's exact casing, a definition a domain expert and an engineer would both sign that says how it differs from its neighbours, the canonical identifiers, and a list of near-miss terms (B13 ch.15).
- One concept, one name: put the losing synonym on the banned list with a tracked rename, or the agent copies it from old files (B13 ch.15).
- The agent trusts the code over the glossary. When an entry and an identifier disagree, it follows the file it is editing, so ship the rename first or mark the entry transitional with an owner and a date (B13 ch.15).
- Scope each glossary to a single bounded context, inside which every term has exactly one meaning; write the translation where two contexts meet, in the port or adapter name (B13 ch.15; B04 ch.19).
- Record relations as well as definitions (cardinality, lifecycle), each with what enforces it, and mark unenforced ones as unverified (B13 ch.15).
- Name one curator, start with terms that already caused a mistake, and audit by grep after any rename, merge or split; a stale definition misleads more than a missing one (B13 ch.15).

## References

- blog:how-anthropic-enables-self-service-data-analytics-with-claude: the three failure causes, canonical sources, human-owned definitions, trust order, router and reference files, same-PR docs, provenance footer, eval practice.
- api:agents-and-tools/agent-skills/best-practices: one term per concept, per-domain reference files linked one level deep, table of contents past 100 lines.
- cc:memory: CLAUDE.md as context, the 200-line target, `@path` imports and their cost, path-scoped rules, `/context all`.
- cc:skills: the description decides loading; supporting files are read only when needed.
- cc:agent-sdk/skills: the SDK finds skills through setting sources; `skills="all"`.
- cc:agent-sdk/modifying-system-prompts: the SDK loads CLAUDE.md from the `project` source by default.
- api:agents-and-tools/tool-use/define-tools: detailed tool descriptions; `enum` in an input schema.
- api:agents-and-tools/tool-use/strict-tool-use: `strict: true` keeps tool input valid against the schema.
- api:build-with-claude/structured-outputs: enum values may differ in capitalization.
- api:build-with-claude/prompt-caching: prefix order `tools`, `system`, `messages`; what invalidates the cache.
- cc:plugin-evals: `claude plugin eval` and the no-plugin baseline.

Links: run python scripts/cite.py S03

## Further reading

- Harness Engineering, Ian Johnson, ch.15 (ontologies as the authored domain model).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.19 (building codebases for agents).
