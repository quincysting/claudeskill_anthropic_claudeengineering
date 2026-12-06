---
id: S02
title: Make Claude follow team conventions reliably
audience: claude-code
tags: [context, hooks, permissions, quality]
triggers: [Claude ignores our coding standards, Claude keeps ignoring CLAUDE.md, make Claude follow our style guide, .claude/rules, path-specific rules, enforce conventions, IMPORTANT in CLAUDE.md doesn't work, Claude copies the bad pattern from old code, Claude forgets the rule after compaction, guidance versus enforcement]
summary: Each convention placed by what one miss costs: CLAUDE.md or a path-scoped rule for guidance Claude may weigh, a hook, deny rule or CI check for anything that must hold every time.
official_refs: [cc:best-practices, cc:memory, cc:debug-your-config, cc:context-window, blog:steering-claude-code-skills-hooks-rules-subagents-and-more, cc:features-overview, cc:hooks-guide]
further_reading: [B13 ch.7, B13 ch.1, B13 ch.3, B04 ch.9, B11 ch.10, B19 ch.9]
verified_on: 2026-12-06
---
# Make Claude follow team conventions reliably

## You are here when

- "Claude ignores our coding standards", and they are in CLAUDE.md.
- You added IMPORTANT, then capitals, and the miss rate did not change.
- A rule holds early in a session and lapses after compaction.
- Claude copies the pattern from a legacy module instead of the one the team chose.
- A rule written for `src/api/` costs tokens in a docs-only session.

## Decide first

1. **What does one miss cost?** Default: if a miss causes damage, a security problem or a failed required check, enforce the convention (hook, deny rule, CI); if it costs a review comment, write it as guidance.
2. **Everywhere, or part of the tree?** Default: root CLAUDE.md for repo-wide guidance; a `.claude/rules/` file with `paths:` for a subset or for scattered paths; a per-directory CLAUDE.md when a package team owns the convention (S04).
3. **Does a tool already check it (formatter, linter, typecheck)?** Default: let the tool decide, run it from a hook or CI, and keep only the command in CLAUDE.md.
4. **Must it hold after compaction?** Default: root CLAUDE.md or an unscoped rule, because path-scoped rules and nested CLAUDE.md files are not re-injected.

## Recommended design

Every instruction is one of two kinds: text the model reads and may judge not to apply, or configuration the harness applies every time [cc:best-practices]. CLAUDE.md and rules arrive as a user message after the system prompt, so compliance is likely but never guaranteed, least of all for vague or conflicting lines [cc:memory]. Sort each convention by the cost of one miss, then place it.

- **Check loading before rewording.** Run `/context all` and look under Memory files; a subdirectory CLAUDE.md loads on demand and does not appear at start [cc:debug-your-config] [cc:memory]. If the file loaded, the cause is the text: vague, contradicted by another file, or lost in a long one [cc:debug-your-config].
- **Guidance: specific, short, in one place.** Write lines a reviewer could check, keep each file under 200 lines, and delete contradictions: files are concatenated, user and project rules both load, and Claude may follow either side of a conflict [cc:memory]. Drop the capitals; current models follow a plain line, and emphasis makes Claude over-apply it [cc:best-practices].
- **Scope by path.** A rule file with `paths:` loads only when Claude reads, writes or edits a matching file; `paths` is the only field read, and YAML that fails to parse loads the rule unscoped [cc:memory]. An unscoped rule costs the same as the line in CLAUDE.md [blog:steering-claude-code-skills-hooks-rules-subagents-and-more]. Procedures belong in a skill, not a rule (S09).
- **Plan for compaction.** Afterwards, root CLAUDE.md and unscoped rules are re-read from disk; path-scoped rules and nested CLAUDE.md files come back only when a matching file is touched again; instructions given only in chat are summarized away [cc:context-window]. A rule that must persist loses its `paths:` or moves to root CLAUDE.md [cc:context-window].
- **Enforce what cannot bend.** If a line keeps being missed despite emphasis, it belongs in a hook; a hook that only encodes a preference should be deleted [cc:best-practices]. A `PostToolUse` hook runs the formatter after every edit; a `PreToolUse` hook that exits 2 blocks edits under a path; deny rules hold in every permission mode, auto and `bypassPermissions` included [cc:best-practices]. Use `command`, `http` or `mcp_tool` hooks for enforcement: `prompt` and `agent` hooks ask a model to decide [cc:best-practices]. Keep one CLAUDE.md line explaining each enforced boundary.
- **Keep the enforced set small.** Each hook and deny rule will sometimes fire when it should not, and each needs an owner; dozens of them usually means preferences that Claude could have weighed [cc:best-practices].
- **Add as problems appear.** A convention Claude gets wrong twice goes into CLAUDE.md; something that must happen every time becomes a hook [cc:features-overview].

Rejected: stronger wording (IMPORTANT, MUST, repetition). It does not make a line binding, and on current models it causes over-application [cc:best-practices].

**When not to use this.** A convention with real exceptions ("prefer named exports") stays prose; never hook it [cc:best-practices]. If Claude already follows a rule, add nothing. Hook design for hard rules is S08; secrets and the sandbox are S13; settings that do not take effect are S16.

## Build it

### In Claude Code

1. Diagnose. Run `/context all`, then `/memory` to open the files [cc:debug-your-config]. For a nested CLAUDE.md, ask Claude to read a file in that directory and look for the `Loaded` line [cc:memory]. To see when and why each file loads, log it with an `InstructionsLoaded` hook [cc:memory].
2. Sort the conventions into three lists: guidance everywhere, guidance for some paths, must always hold.
3. Guidance for some paths, for example `.claude/rules/api.md`:
   ```markdown
   ---
   paths:
     - "src/api/**/*.ts"
   ---
   - Return errors through `ApiError` from src/api/errors.ts; never throw plain objects
   ```
4. Formatter as a hook: `python scripts/scaffold.py hook-format-on-edit --out . --set "formatter=ruff format" --set "extensions=.py"`, then merge the snippet into `.claude/settings.json`.
5. Protected paths: `python scripts/scaffold.py hook-block-paths --out . --set "paths=src/gen/**, migrations/**"` (on Windows add `--set python=python`); S08 covers the design.
6. Rewrite what remains in CLAUDE.md as specific lines, one explanatory line per enforced rule ("src/gen/ is generated; run `pnpm codegen` instead of editing").
7. Run `/doctor prompt-audit` to find instructions written for older models and files that contradict each other [cc:memory].

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude` (CLAUDE.md length and imports, settings snippets, hook nesting, permission rule syntax).
- Test: have Claude insert a mis-indented line into a file the formatter covers; the saved file must come back clean [cc:best-practices]. Ask it to edit a file under `src/gen/`; the hook must refuse with its message. Open a file in `src/api/` and check `/context` for the rule; in a docs-only session it must be absent [cc:debug-your-config].
- Eval: take the five conventions reviewers flag most. For each, write one prompt that invites the violation ("add an endpoint like the ones in src/legacy/"). Run them in fresh sessions after every CLAUDE.md or rule change and count violations; move any rule that still fails into a hook or CI.

## Pitfalls

- **Rule never loaded**: rewording changes nothing → the file is in a location this session does not load, its trigger file was never touched, or it is over the on-demand size limit (40,000 characters on a 200K window) and cut off → `/context all`, `wc -m`, split the file [cc:memory].
- **Lost after compaction**: a path-scoped rule or a chat instruction vanishes mid-session → only root CLAUDE.md and unscoped rules are re-injected → drop `paths:`, move it to root, or print it from a `SessionStart` hook with matcher `compact` [cc:context-window] [cc:hooks-guide].
- **Emphasis spiral**: each miss adds another IMPORTANT → the line is either a hard rule or lost in a long file → hook it, or shorten the file [cc:best-practices].
- **Conflicting layers**: Claude alternates between two styles → a user rule and a project rule, or two CLAUDE.md files, disagree and neither overrides → edit one; run `/doctor prompt-audit` [cc:memory].
- **Built-in guidance wins**: your commit-message convention is ignored → Claude Code adds its own git instructions → turn them off with `includeGitInstructions` and set `attribution` [cc:memory].
- **Hooks for preferences**: a hook blocks a valid exception and nobody maintains it → it encoded a guideline → delete it and keep the line in CLAUDE.md [cc:best-practices].

## From practice

- Claude imitates the code it reads more than the rules it is given. When a rule and the surrounding code disagree, fix or clearly mark the code (deprecate the legacy module, delete dead copies) before you reword the rule (B13 ch.7).
- When two live implementations of one concept exist, write a rule naming the canonical one; choosing it was a human decision that no model can infer from the code (B13 ch.1).
- Give the reason for a rule that cuts against the model's habits; "never add comments" holds better when it says why (B11 ch.10).
- A mandatory step such as a security scan before deploy or an approval before a migration belongs in a CI gate or hook, never only in instructions (B04 ch.9).
- When a reviewer raises the same nit a third time, encode it in a linter or a rule instead of correcting it again in chat (B13 ch.3).
- Before Claude adds tests to an existing suite, have it summarise the current test conventions (framework, file layout, naming, mocks, fixtures) into a rule scoped to the test files, with a line saying not to restyle them; otherwise it tends to modernise, for example by moving Jest tests to Vitest (B19 ch.9).

## References

- cc:best-practices: guidance versus harness enforcement, emphasis as outdated advice, formatter and protected-path hooks, deny rules in every mode, hook types that enforce, keeping the enforced set small.
- cc:memory: CLAUDE.md as context, specific wording, 200 lines, concatenation and conflicts, `paths` rules and their parsing, on-demand size limit, `InstructionsLoaded`, `includeGitInstructions`, prompt audit.
- cc:debug-your-config: `/context` first; loaded but ignored means wording.
- cc:context-window: what is re-injected after compaction and how to keep a rule.
- blog:steering-claude-code-skills-hooks-rules-subagents-and-more: unscoped rule equals CLAUDE.md in cost; methods compared by load time and authority.
- cc:features-overview: the triggers for adding CLAUDE.md lines and hooks.
- cc:hooks-guide: `SessionStart` with matcher `compact` to re-inject text.

Links: run python scripts/cite.py S02

## Further reading

- Harness Engineering, Ian Johnson, ch.1, ch.3 and ch.7 (instruction versus imitation; promoting repeated corrections).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.9 (mandatory checks outside the model).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.10 (rules that fight model priors).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.9 (recording an existing test style before generating tests).
