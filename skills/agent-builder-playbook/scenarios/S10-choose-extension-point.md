---
id: S10
title: Choose the right extension point
audience: claude-code
tags: [architecture, skills, hooks, subagents, mcp]
triggers: [skill or subagent, hook or CLAUDE.md, MCP or skill, which Claude Code feature should I use, when to use subagents, plugin or skill, output style, slash command or skill, where does this go in .claude, custom tool or built-in tool, rules or skills, CLI or MCP]
summary: One decision path that puts each need in the lightest Claude Code feature that does the job, CLAUDE.md or a rule, skill, subagent, hook or permission rule, CLI or MCP server, output style, and a plugin to ship them, with the card that builds each.
official_refs: [cc:features-overview, cc:claude-directory, blog:steering-claude-code-skills-hooks-rules-subagents-and-more, cc:costs, cc:output-styles, cc:skills, blog:building-agents-that-reach-production-systems-with-mcp, cc:debug-your-config]
further_reading: [B16 ch.16, B13 ch.20]
verified_on: 2026-12-06
---
# Choose the right extension point

## You are here when

- "Should this be a skill or a subagent?"
- "Hook, or a line in CLAUDE.md?"
- "Do I need an MCP server, or can Claude just run the CLI?"
- A feature you added costs context every session, or never fires.
- A second repository needs the same setup.

## Decide first

1. **Must it happen every time, whatever Claude decides?** Default: a hook or a permission rule (S08).
2. **Does nearly every task need it?** Default: CLAUDE.md; only for some files, a rule with `paths:`; only sometimes, a skill.
3. **Would the work flood the main conversation?** Default: a subagent that returns a summary.
4. **Does it need live data or an authenticated system?** Default: an existing CLI; otherwise an MCP server (S12), plus a skill for how to use it.
5. **Do other repositories or people need it?** Default: package it as a plugin (S15).

## Recommended design

Ask two questions of every need: does Claude have to use judgment, and when must the need be in context? Hooks fire on their event without Claude deciding; CLAUDE.md, rules, skills and output styles are instructions Claude follows, so none of them is enforced [cc:features-overview]. Place each need by its row:

| The need | Put it in | Context cost |
| :- | :- | :- |
| Build commands, "always do X", project layout | CLAUDE.md, under 200 lines | Every request |
| Guideline for one directory or file type | `.claude/rules/` file with `paths:` | Only when matching files are read |
| Procedure, checklist, reference needed sometimes | Skill (S09) | Description each request, body when used |
| Side task that reads many files or logs | Subagent | Own window; only the summary returns |
| Must happen, or must never happen | Hook or permission rule (S08) | None unless the hook returns output |
| External system or live data | CLI if one exists, else MCP server (S12) | Tool names only, with tool search |
| Length, tone or format of every reply; a non-coding role | Output style | Every request |
| The same setup in another repo | Plugin (S15) | Whatever it bundles |

Costs and loading are from [cc:features-overview]; file locations follow the `.claude` directory map [cc:claude-directory].

- **Lifetime matters as much as cost.** On compaction root CLAUDE.md is re-read and unscoped rules are re-injected; path-scoped rules and subdirectory CLAUDE.md files are gone until a matching file is touched; invoked skills come back within a shared budget; hooks are unaffected [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].
- **Skill or subagent.** A skill adds content to your window and runs in front of you; a subagent works in a separate window and returns a summary. Use a subagent for isolation, a skill when you want to watch and steer each step [blog:steering-claude-code-skills-hooks-rules-subagents-and-more]. They combine: a subagent can preload skills with `skills:`, and a skill can run isolated with `context: fork` [cc:features-overview].
- **Commands are skills now.** A `.claude/commands/` file still runs as `/name`; write new ones as skills [cc:claude-directory].
- **CLI before MCP, MCP plus a skill.** CLIs such as `gh`, `aws` and `sentry-cli` add no per-tool listing to context [cc:costs]. A CLI is fast and local, but it struggles to reach web, mobile or cloud-hosted agents that have no shell, and it signs in through its own credential file; MCP standardizes auth and discovery, and one remote server reaches any compatible client [blog:building-agents-that-reach-production-systems-with-mcp]. Either way, a skill holds the method: schema, query patterns, formatting rules [cc:features-overview].
- **Output styles change the role.** A custom style drops Claude Code's software-engineering instructions unless it sets `keep-coding-instructions: true`; try the built-in Proactive, Concise, Explanatory and Learning styles first [cc:output-styles].
- **Layers resolve differently.** CLAUDE.md files add up; skills and subagents override by name; MCP servers override by name, local over project over user; hooks from every source all fire [cc:features-overview].
- **Add features when a trigger appears.** A convention Claude gets wrong twice becomes a CLAUDE.md line; an opening prompt you keep typing becomes a user-invoked skill; data you keep copying from a browser tab calls for an MCP server; something you want every time becomes a hook [cc:features-overview].

Rejected: putting everything in CLAUDE.md. Every line costs tokens in every session and dilutes the lines that matter, and a "never" line there is still only a request [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].

**When not to use this.** The built-in tools cover most coding tasks [cc:features-overview]: if Claude already does it right, add nothing. Once the destination is clear, go to its card: conventions S02, hooks S08, skills S09, parallel workers S11, MCP S12, team rollout S15, configuration that does not apply S16.

## Build it

### In Claude Code

1. Write each need as one sentence with the trigger behind it: "Claude ran npm instead of pnpm twice", "I paste the release checklist every Friday".
2. Answer the five questions above in order and stop at the first yes. If two rows fit, combine them instead of choosing one, for example a `PostToolUse` lint hook plus a `/fix-lint` skill, an MCP connection plus a skill with your schema [cc:features-overview].
3. Scaffold the destination:
   - CLAUDE.md: `python scripts/scaffold.py claude-md --out . --set "build_command=pnpm build" --set "test_command=pnpm test"`
   - Skill: `python scripts/scaffold.py skill --out .claude/skills --set name=release-checklist --set "what=Walks the release checklist and reports each item as done or blocked" --set "when=the user asks to cut, prepare or check a release"` (S09)
   - Subagent: `python scripts/scaffold.py subagent --out . --set name=ci-log-reader --set "description=Reads CI logs and returns the failing step, the first error and the file it points to. Use when a CI run fails." --set "tools=Read, Grep, Glob"`
   - Hook: `python scripts/scaffold.py hook-format-on-edit --out .` or `hook-block-paths` (S08)
   - MCP server: `python scripts/scaffold.py mcp-config --out . --set server=issues --set command=issues-mcp --set token_var=ISSUES_TOKEN` (S12)
4. Put each file where Claude Code reads it: `CLAUDE.md`; `permissions` and `hooks` in `.claude/settings.json` (merge the `.claude/settings.*.snippet.json` files the hook scaffolds write); `.claude/skills/<name>/SKILL.md`; `.claude/agents/*.md`; `.mcp.json` at the project root, not under `.claude/`; `.claude/output-styles/*.md` [cc:claude-directory].
5. Run `/context all` before and after: the change should appear where the table says, at the size you expected [cc:debug-your-config].

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude .mcp.json`.
- Test: for each new piece, provoke its trigger once in a fresh session. A path-scoped rule appears in `/context` only after Claude reads a matching file; a skill shows a Skill call; a subagent returns a summary and its file reads stay out of your window; a hook acts with no prompt from you.
- Eval: list your extension points with their trigger and owner. Each quarter, check which fired (`/skill-doctor` lists skills never invoked [cc:skills]) and demote or delete the rest.

## Pitfalls

- **Procedure in CLAUDE.md**: every session pays for a 30-line runbook used weekly → it is a procedure, not a fact → move it to a skill [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].
- **Guardrail as prose**: "never edit `.env`" is ignored late in a session → instructions are requests → hook or deny rule [cc:features-overview].
- **Unscoped rule**: a rule for `src/api/` loads in docs-only work → no `paths:` → scope it; unscoped it costs the same as CLAUDE.md [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].
- **Subagent where a skill fits**: you cannot see or steer the steps, and only the final message comes back → isolation was not needed → run it as a skill in the main thread [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].
- **Custom style that stops coding well**: Claude no longer scopes changes or runs tests → the style replaced the coding instructions → `keep-coding-instructions: true`, or a built-in style [cc:output-styles].
- **MCP for a CLI-shaped job**: tool definitions and setup for something `gh` already does → no discovery or remote reach needed → let Claude run the CLI [cc:costs].

## From practice

- Promote by the lowest rung that closes the gap: a prompt typed by several people becomes a command, a command that grew phases and checks becomes a skill, a skill stable across repos becomes a plugin. A shell sequence Claude keeps retyping becomes a script it runs (B13 ch.20).
- Keep a placement table: non-negotiable security in managed settings, repo conventions in project CLAUDE.md or settings, multi-step procedures in skills, personal preferences in user settings, experiments in local settings (B16 ch.16).

## References

- cc:features-overview: the feature table, build-over-time triggers, skill versus subagent, CLAUDE.md versus rules versus skills, MCP versus skill, hook versus skill, layering, context cost by feature, combinations.
- cc:claude-directory: which file holds each kind of change; commands written as skills.
- blog:steering-claude-code-skills-hooks-rules-subagents-and-more: compaction behaviour per method; procedures and never-rules misplaced in CLAUDE.md; unscoped rules; skill versus subagent visibility.
- cc:costs: CLIs are more context-efficient than MCP servers.
- cc:output-styles: built-in styles; `keep-coding-instructions`.
- cc:skills: `/skill-doctor` for skills that are never invoked.
- blog:building-agents-that-reach-production-systems-with-mcp: direct API, CLI and MCP compared.
- cc:debug-your-config: `/context` and `/context all` to confirm what loaded.

Links: run python scripts/cite.py S10

## Further reading

- Harness Engineering, Ian Johnson, ch.20 (the promotion ladder from prompt to plugin).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.16 (placement by rule family and scope).
