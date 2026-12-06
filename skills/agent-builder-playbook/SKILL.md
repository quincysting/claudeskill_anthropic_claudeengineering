---
name: agent-builder-playbook
description: "A scenario playbook for building with Claude: configuring Claude Code (CLAUDE.md and rules, hooks, skills, subagents, MCP, permissions, CI, plugins, cost) and building agents on the Claude API or Agent SDK (tools, MCP servers, context and memory, multi-agent patterns, evals, guardrails, structured output). It matches the user's situation to one of 40 scenario cards, asks only the questions that change the design, gives Claude-specific build steps, generates starter files and checks them with bundled scripts, and cites official Anthropic docs for every recommendation. Use when someone asks how to do something with Claude Code, the Claude API or the Agent SDK, wants a Claude setup reviewed, asks why a skill, hook, CLAUDE.md rule, setting or MCP server is not working, or describes a goal such as giving an agent a domain ontology, enforcing a team rule, packaging a workflow as a skill, connecting internal systems, running Claude in CI, or evaluating an agent."
---

# Agent builder playbook

Forty scenario cards for engineers who configure Claude Code and developers who build agents on
the Claude API or Agent SDK. Each card says when it applies, what to decide, the recommended
design, how to build and verify it, the traps, and which official Anthropic pages back it.

## How to use this skill

1. **Find the card.** Run `python scripts/find_scenario.py "<the user's words>"` from this skill's
   folder, or read [scenarios/INDEX.md](scenarios/INDEX.md). Open the best match; open a second
   card only if the request clearly spans two. Check the card's `audience` against the user's
   situation: `claude-code` cards configure Claude Code itself, `agent-builder` cards are for an
   agent the user builds on the Claude API or Agent SDK. If the top match is for the other one,
   take the next match that fits. If nothing matches, say so, answer from the official docs, and
   cite them.
2. **Decide first.** Each card lists the few questions that change the design, each with a
   default. Ask only those the conversation and the user's files do not already answer, at most
   three at a time, and state the defaults you assumed.
3. **Recommend.** Give the card's recommended design adapted to the user's case, the alternative
   it rejects, and when not to use it. Keep the card's "From practice" advice labelled as
   practitioner advice, not official guidance; name the book from
   [references/books.md](references/books.md) rather than its tag.
4. **Build.** Follow the card's steps for the user's environment (Claude Code, or the API and
   Agent SDK). Generate starter files with `scripts/scaffold.py`; it never overwrites a file
   unless told to, and it writes settings as a snippet for the user to merge.
5. **Verify.** Run `scripts/check.py` on what was produced and give the user the card's test.
6. **Cite.** Run `python scripts/cite.py <card id>` and pass on the links it prints. Never type a
   documentation URL from memory: links come only from the verified catalog.
7. **Check freshness.** Each card has a `verified_on` date. If it is more than six months old, or
   the user's version differs, say which facts to confirm and link the page. Read
   [references/recent-changes.md](references/recent-changes.md) when a question touches behaviour
   that changed recently (permissions, hooks, skills, effort, prefill, forced tool use, compaction).

If you cannot run scripts here, do the same by reading: pick the card from
[scenarios/INDEX.md](scenarios/INDEX.md), and for each id in the card's `official_refs` copy the
`url` of the matching entry in [references/sources.json](references/sources.json).

## Scripts

All four use only the Python 3.9+ standard library, need no network, and print UTF-8. Run them
from the user's project folder, so `--out .` and file paths land there, and call them by this
skill's path: a command written `python scripts/<name>.py` here or in a card means
`python "${CLAUDE_SKILL_DIR}/scripts/<name>.py"`, the folder that holds this SKILL.md. Exit codes:
0 success, 1 findings or no result, 2 usage error.

| Command | What it does |
|---|---|
| `python scripts/find_scenario.py "<situation>" [--top N] [--json]` | Ranks cards for a plain-language situation; the same words always give the same ranking. |
| `python scripts/cite.py <ID>` or `--tag <tag>` | Prints the card's official references from `references/sources.json`. |
| `python scripts/scaffold.py --list` | Lists the starter-file kinds. |
| `python scripts/scaffold.py <kind> --out <dir> --set key=value` | Writes starter files: claude-md, glossary, hook-block-paths, hook-format-on-edit, skill, subagent, permissions, mcp-config, design-doc, eval-case. Refuses to overwrite without `--force`. |
| `python scripts/check.py <path>... [--strict] [--code DIR]` | Lints SKILL.md, CLAUDE.md, settings and snippets, `.mcp.json`, subagents and glossaries; each finding names its rule, a fix and the docs page behind it. |

`check.py` reads the Claude Code facts in `scripts/data/claude_code_schema.json`. It treats an
unknown setting or hook event as a warning, not an error, because the product adds them often.

## Scenario cards

**Steer Claude Code:** S01 onboard an existing repo · S02 follow team conventions · S03 shared
domain vocabulary (ontology, glossary) · S04 monorepo or large codebase · S05 long-session
context · S06 plan before code · S07 verification loop · S08 enforce a hard rule with a hook ·
S09 package a workflow as a skill · S10 choose the extension point · S11 parallel work ·
S12 MCP for internal systems · S13 permissions, sandbox and secrets · S14 CI/CD · S15 team-wide
setup · S16 debug configuration · S17 cost and model choice · S18 large migration · S19 review
and quality gates · S20 memory across sessions

**Build your own agent:** S21 workflow or agent · S22 tool design · S23 MCP server · S24
long-running harness · S25 orchestrator and workers · S26 agent context · S27 knowledge
grounding · S28 structured output · S29 human escalation · S30 evaluate an agent · S31 prompt
injection and guardrails · S32 cost and latency · S33 Agent SDK · S34 skills in the API · S35
observe in production · S36 error propagation · S37 provenance and citations · S38 model and
effort · S39 the Messages API tool loop · S40 agent system prompt

## Ground rules

- Official Anthropic pages are the authority. Every card's recommended design rests on them;
  book-derived advice sits only under "From practice".
- Never invent a setting key, hook event, flag, field or limit. If it is not in a card, in
  `references/recent-changes.md` or in `scripts/data/claude_code_schema.json`, check the docs page.
- Prefer the least machinery that solves the problem, and say when the user can stop.
- This skill is for engineering with Claude. For general business use of the Claude apps, answer
  normally without it.
