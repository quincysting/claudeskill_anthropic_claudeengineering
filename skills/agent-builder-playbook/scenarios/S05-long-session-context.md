---
id: S05
title: Keep context healthy in long sessions
audience: claude-code
tags: [context, workflow, cost, commands]
triggers: [context window is full, Claude got worse after a while, /clear or /compact, context rot, Claude forgot instructions after compaction, session is slow and expensive, 1M context, auto-compact, /autocompact, rewind, start a new session, /context shows too much]
summary: A per-turn choice between continue, rewind, compact, clear and delegate, plus steered compaction and instructions placed where compaction keeps them, so long sessions stay accurate and affordable.
official_refs: [blog:using-claude-code-session-management-and-1m-context, cc:best-practices, cc:context-window, cc:checkpointing, cc:sessions, blog:maximizing-the-value-of-your-claude-code-sessions, cc:how-claude-code-works, cc:costs, cc:model-config, cc:hooks-guide, cc:prompt-caching]
further_reading: [B01 ch.14, B04 ch.19, B13 ch.16, B19 ch.4]
verified_on: 2026-12-06
---
# Keep context healthy in long sessions

## You are here when

- "Claude got worse after a while" in the same session.
- After an auto-compact, Claude lost a constraint or the second bug you meant to fix next.
- You are typing the same correction for the third time.
- One session now carries three unrelated tasks, and every turn is slow and expensive.
- "Should I /clear or /compact here?"

## Decide first

1. **Is the next task related?** Default: unrelated means `/clear`; the same task with stale history means `/compact` with a focus.
2. **Did the last turns go the wrong way?** Default: `/rewind` to just after the useful file reads and re-prompt; after two failed corrections, `/clear` and one better prompt.
3. **Will the next step produce output you need only the conclusion of?** Default: hand it to a subagent.
4. **Must an instruction survive compaction?** Default: root CLAUDE.md or an unscoped rule, never chat alone.

## Recommended design

Running out of room is rare now: most current models have a 1M-token window, and Claude Code compacts on its own before it fills [cc:best-practices]. Two problems remain. Quality slips as old, irrelevant content piles up and distracts from the current task [blog:using-claude-code-session-management-and-1m-context]. And every request resends the whole conversation, so you pay for stale history on every turn [cc:best-practices]. Treat each turn as a choice [blog:using-claude-code-session-management-and-1m-context]:

| Situation | Move |
|---|---|
| Same task, everything in context still matters | Continue |
| Claude went down a wrong path | `/rewind` (Esc twice on an empty prompt) to just after the useful reads; re-prompt with what you learned |
| Mid-task, bloated with stale debugging or exploration | `/compact <focus>` |
| A new task | `/clear`, plus a short brief you write |
| Next step is noisy: wide search, long logs, verification | A subagent; only its report comes back |

- **Rewind instead of correcting.** Rewinding drops the failed attempt from context [blog:using-claude-code-session-management-and-1m-context], and because it only cuts the tail, the earlier prefix stays cached; compacting rewrites the whole conversation [blog:maximizing-the-value-of-your-claude-code-sessions]. After two failed corrections, the attempts themselves are noise: run `/clear` and fold the lesson into one new prompt [cc:best-practices].
- **Steer compaction before it is forced.** Auto-compact runs when the model is least sharp, and its summary follows where the work has been, so it can drop what you planned next [blog:using-claude-code-session-management-and-1m-context]. Run `/compact focus on ...` while the direction is clear, or open `/rewind` and pick Summarize from here or Summarize up to here to compress part of the conversation [cc:context-window] [cc:checkpointing]. When the focus is always the same, add a "Compact instructions" section to root CLAUDE.md [cc:how-claude-code-works] [cc:costs].
- **Compact before a break.** `/compact` is itself a large request, and it costs more once the cache has expired [cc:best-practices]; summarizing while the old conversation is still cached is much cheaper [blog:maximizing-the-value-of-your-claude-code-sessions]. When you sign in with a subscription, the cache holds for roughly an hour; with an API key, it holds for five minutes [cc:best-practices].
- **Clear between tasks.** `/clear` costs nothing, and `/clear <name>` names the session you leave so `/resume` can find it [cc:best-practices] [cc:sessions].
- **Know what survives.** Root CLAUDE.md, unscoped rules, auto memory, the plan-mode plan and rebuilt skill descriptions are re-injected; path-scoped rules and nested CLAUDE.md files return only when their files are touched; up to five recently modified files are re-read; chat-only instructions are summarized [cc:context-window]. A `SessionStart` hook with matcher `compact` can print critical text after every compaction [cc:hooks-guide].
- **Delegate noisy work, not everything.** A subagent keeps long output out of your conversation, but it spends its own tokens and may re-read what you already had [cc:best-practices]. Ask whether you need the output again or only the conclusion [blog:using-claude-code-session-management-and-1m-context].
- **Change the trigger only for a reason.** On 1M models, `auto` compacts near 400K tokens to lower cost; `/autocompact 1M` opts out, `/autocompact 500k` picks another point, `/autocompact auto` restores the default [cc:model-config].

Rejected: one endless session that leans on the 1M window and auto-compaction. It works, but you pay for stale history on every turn and get the summary the model guesses at instead of the one you asked for [cc:best-practices] [blog:using-claude-code-session-management-and-1m-context].

**When not to use this.** A short session on one task needs none of it. Work that spans days needs memory and handoff files (S20). Context for an agent you build on the API is S26; cost, model and effort levers are S17.

## Build it

### In Claude Code

1. Measure once: in a fresh session `/context` shows what loads before you type [cc:context-window]; `/usage` shows where spend went [cc:best-practices].
2. Add a compaction focus to root CLAUDE.md (run `python scripts/scaffold.py claude-md --out .` first if there is none):
   ```markdown
   # Compact instructions
   Keep the current objective, files changed, failing tests with their errors, and decisions with their reasons. Drop exploration that led nowhere.
   ```
3. Adopt the habits: `/rename` a session you will come back to; `/clear <name>` between tasks; `/btw` for a side question that adds nothing to history [cc:best-practices]; `/compact <focus>` when a phase ends.
4. Only if one constraint keeps getting lost, re-inject it after each compaction in `.claude/settings.json` [cc:hooks-guide]:
   ```json
   {"hooks": {"SessionStart": [{"matcher": "compact", "hooks": [{"type": "command", "command": "echo 'Migrations are append-only. Run pnpm test before any commit.'"}]}]}}
   ```
5. Ask for isolation by name when the next step is noisy: "use a subagent to check this against SPEC.md and report only the gaps" [blog:using-claude-code-session-management-and-1m-context].

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude`.
- Test: state a constraint only in chat, run `/compact`, then ask Claude which constraints apply; expect it to be missing. Move it to root CLAUDE.md and repeat; it must be present. Compare `/context` totals before and after the compact.
- Eval: replay one long real task twice, once letting it run through auto-compaction, once with `/compact <focus>` or `/clear` plus a brief at each phase end. Compare `/usage` and the number of corrections you had to type.

## Pitfalls

- **Correction pile-up**: the third "no, I meant…" → each failed attempt stays in context for Claude to reread → `/rewind`, or `/clear` and one better prompt [cc:best-practices].
- **Bad auto-compact**: the other warning you meant to fix next is gone from the summary → the summary followed the debugging thread → compact earlier, naming the next steps in the focus [blog:using-claude-code-session-management-and-1m-context].
- **Scoped rule gone after compaction**: a path rule or nested CLAUDE.md no longer applies → only root files and unscoped rules are re-injected → drop `paths:`, move the rule to root, or use the `compact` hook [cc:context-window].
- **Compaction thrashing**: auto-compaction stops with an error → one file or tool output refills the window after every summary → trim that output, use quiet flags, or send the work to a subagent [cc:how-claude-code-works].
- **Expensive return from a break**: the first turn after a long pause costs far more → the cache expired, and a session past about 200K tokens on the one-hour cache is compacted while idle → compact or `/clear` before you leave [cc:best-practices] [blog:maximizing-the-value-of-your-claude-code-sessions].
- **Switching model mid-task**: a `/model` change makes the next turn re-process the whole conversation, and so does an `/effort` change on most models → the cache is tied to the model, and on most models to the effort level as well → choose them at the start or right after `/clear` [blog:maximizing-the-value-of-your-claude-code-sessions]. With an API key or a subscription, on Fable 5.1 and later, Opus 5.5, Sonnet 5.5 and Haiku 5.5 an effort change leaves the cache intact, except in some setups, among them Bedrock, Google Cloud's Agent Platform and a Claude apps gateway [cc:prompt-caching].

## From practice

- When the next task depends on the last one, still `/clear`, and paste a short summary of the outcome into the new opening prompt instead of carrying the whole history (B01 ch.14).
- Before you compact or clear, have Claude write the goal, changes made, key decisions, verification results, open questions and next step to a file, so the next context starts from what you chose (B04 ch.19).
- Decide between compacting and restarting by whether the session can still be trusted: compact when it is on track and merely long; restart with a fresh brief when Claude keeps misreading the code or repeating corrected mistakes (B04 ch.19).
- Compact at phase boundaries, once a durable artifact (findings, plan, review draft) is on disk; if a session bloats mid-phase, write the artifact, `/clear`, and start the next phase clean (B13 ch.16).
- Judge drift by tokens used, not by how much of a 1M window is left: from about 50K tokens Claude may bring back a solution you rejected earlier, and past about 120K it starts to slip on CLAUDE.md rules it kept at the start. Treat either sign as the cue to compact with a focus or clear (B19 ch.4).

## References

- blog:using-claude-code-session-management-and-1m-context: every turn as a choice, the decision table, rewind over correcting, why auto-compacts go bad, the subagent test.
- cc:best-practices: rare context exhaustion, resent history, two-correction rule, `/clear` and `/compact` costs, cache lifetimes, idle compaction, `/btw`, `/usage`, subagent costs.
- cc:context-window: what survives compaction, `/compact` with a focus, partial summaries.
- cc:checkpointing: `/rewind`, Esc twice, Summarize from here and up to here.
- cc:sessions: `/clear` with a name and `/resume`.
- blog:maximizing-the-value-of-your-claude-code-sessions: rewind keeps the cache, compaction rewrites it and is cheaper while cached, model and effort switches re-process the conversation.
- cc:prompt-caching: which current models keep the cache across an effort change, and where they do not.
- cc:how-claude-code-works: the "Compact Instructions" section, thrashing stop.
- cc:costs: compact instructions in root CLAUDE.md.
- cc:model-config: the near-400K default on 1M models and `/autocompact` values.
- cc:hooks-guide: `SessionStart` with matcher `compact`.

Links: run python scripts/cite.py S05

## Further reading

- 101 Claude Code Tips: A Battle-Tested Field Guide for Agentic Coding, Zenva Academy, ch.14 (sessions, context and cost).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.19 (compact versus restart).
- Harness Engineering, Ian Johnson, ch.16 (memory and the token budget; compacting at phase boundaries).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.4 (signs of context rot by token count).
