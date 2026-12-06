---
id: S16
title: Debug configuration that does not take effect
audience: claude-code
tags: [debugging, context, hooks, mcp, skills]
triggers: [CLAUDE.md is ignored, my hook doesn't fire, skill not triggering, setting has no effect, MCP server shows no tools, subagent not loading, plugin not loading, deny rule does nothing, why isn't my config working, claude --safe-mode, works for my teammate but not me, settings precedence]
summary: A layered check (loaded, overridden, written clearly, enforced) that uses /context, /status, the per-feature commands, safe mode and the debug log to find what actually loaded and from where, before anything is reworded.
official_refs: [cc:debug-your-config, cc:settings, cc:hooks, cc:hooks-guide, cc:skills, cc:mcp, cc:sub-agents, cc:permissions, cc:plugins/troubleshooting]
further_reading: [B16 ch.16, B13 ch.22]
verified_on: 2026-12-06
---
# Debug configuration that does not take effect

## You are here when

- "Claude ignores CLAUDE.md", or one rule in it.
- A hook never fires, or fires and changes nothing.
- A skill is listed but Claude never uses it.
- `/mcp` shows a server connected with zero tools, or no server at all.
- A setting or deny rule works for a teammate and not for you.

## Decide first

1. **Which layer failed?** Default: ask in order whether it loaded, whether something overrode it, whether it is written clearly, and whether it is enforced at all.
2. **Your configuration or the model?** Default: reproduce in `claude --safe-mode`; if the problem goes away, the cause is one of your customizations.
3. **A hook or an MCP server?** Default: run it outside the session first (pipe sample JSON into the hook, `claude mcp list` for servers), then read the debug log.

## Recommended design

Most surprises have one of three causes: the file did not load, it loaded from another location than you expected, or another file overrode it [cc:debug-your-config]. Rewording an instruction that never loaded changes nothing, so walk the layers in order.

- **Loaded?** `/context` lists the system prompt, tools, MCP tools, subagents with their source, memory files and skills; in fullscreen run `/context all` [cc:debug-your-config]. Then the command for the feature: `/memory`, `/skills`, `/hooks`, `/mcp`, `/permissions`, `/status` for the active settings sources, `/doctor` for a checkup [cc:debug-your-config]. A subdirectory CLAUDE.md loads on demand and is absent at start [cc:debug-your-config].
- **Overridden?** Managed settings apply first; among the rest local beats project beats user, and flags and environment variables override again [cc:debug-your-config]. Hooks are the exception: entries merge across levels [cc:hooks]. Skills with the same name resolve enterprise over personal over project, and a skill beats a `.claude/commands/` file [cc:skills]. MCP servers take the whole entry from the highest source: local, then project, then user, then plugin servers and claude.ai connectors [cc:mcp].
- **Written clearly?** If the file loaded and Claude still ignores a line, the wording is the problem: vague, contradicted by another file, or lost in a long one (S02) [cc:debug-your-config].
- **Enforced at all?** CLAUDE.md informs; only permissions and hooks enforce [cc:debug-your-config]. A rule can be valid and still not match: `Bash(rm *)` does not stop `/bin/rm` or `find -delete` [cc:debug-your-config], and `Write(path)`, `Glob(path)` and `Grep(path)` rules are accepted but never match; write `Edit(path)` or `Read(path)` instead [cc:permissions].
- **Bisect.** `claude --safe-mode` switches off your customizations (hooks, MCP servers, plugins, skills and custom commands, CLAUDE.md, agents, output styles) while permissions and built-in tools work normally; some managed configuration stays on [cc:debug-your-config]. If the problem persists, launch from an empty directory with `CLAUDE_CONFIG_DIR=~/claude-clean/config claude --setting-sources user`; if it disappears there, copy your user files back one at a time until it returns [cc:debug-your-config].
- **Read the log.** `claude --debug` (or `--debug=mcp`) writes to `~/.claude/debug/<session-id>.txt`; `/debug` turns logging on mid-session [cc:debug-your-config]. Search it for the exact strings below.

Rejected: rewording or adding emphasis before `/context` confirms the file loaded (S02).

**When not to use this.** Installation, login and PATH failures have their own troubleshooting guide [cc:debug-your-config]. When everything loads and applies but the result is still wrong, the design is the issue: S02 for conventions, S08 for hooks, S09 for skills, S12 for MCP.

## Build it

### In Claude Code

1. Write down the trigger, the expected effect and what happened. Run `/context all` and `/status` once and keep the output.
2. Find the row and run its first check:

| Symptom | First check | Usual cause and fix |
| :- | :- | :- |
| CLAUDE.md ignored | `/context all`, Memory files | Nested file not yet loaded: ask Claude to read a file there. Loaded: rewrite the line (S02) [cc:debug-your-config] |
| Hook never fires | `/hooks` | Hooks in a standalone file, matcher an array or lowercase (`bash`), skill hook before the skill ran [cc:debug-your-config] |
| Hook fires, no effect | `claude --debug` | `Hook output does not start with {` (profile prints first) or `Hook JSON output had unrecognized keys` (field outside `hookSpecificOutput`) [cc:hooks-guide] |
| Global setting ignored | `/status` | Put in `~/.claude.json` instead of `~/.claude/settings.json`, or overridden by `settings.local.json` [cc:debug-your-config] |
| Skill not in `/skills` | file layout | `.claude/skills/name.md` instead of `.claude/skills/name/SKILL.md` [cc:debug-your-config] |
| Skill listed, never used | `/skills` badge | user-only skill, description that misses your phrasing, or frontmatter that did not parse: `claude plugin validate .claude/skills` (S09) [cc:skills] |
| MCP server missing | `claude mcp list` | `.mcp.json` under `.claude/`, a `servers` key, servers in `settings.json`, or a dismissed approval: `claude mcp reset-project-choices` [cc:debug-your-config] |
| MCP connected, zero tools | `/mcp`, Reconnect | Read the server's stderr with `claude --debug=mcp` [cc:debug-your-config] |
| Subagent ignores CLAUDE.md | its definition | Explore and Plan skip CLAUDE.md; `omitClaudeMd` set; restate in the prompt or the agent body [cc:debug-your-config] |
| Subagent field ignored | `claude --debug` | Misspelled field: search `does not recognize or apply` (v2.1.296 or later) [cc:sub-agents] |
| Plugin missing | `/plugin`, Errors tab | The load failure is listed there; match its message [cc:plugins/troubleshooting] |
| Deny rule does nothing | `/permissions` | Rule shape does not match the call; use a hook or the sandbox for a hard guarantee (S08, S13) [cc:debug-your-config] |

3. If no row explains it, run `claude --safe-mode`. If the problem goes away, re-enable one customization at a time. If it stays, use the clean-config launch above, then `/status` for managed settings, and check your shell environment [cc:debug-your-config].
4. Change one thing, then re-run the trigger in a fresh session.

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude .mcp.json`, and `claude doctor` in your shell for settings files that fail to parse [cc:debug-your-config].
- Test: the original trigger now shows its signal: the file under Memory files in `/context`, the hook in `/hooks` and its effect, the server as `✔ Connected` in `claude mcp list` with tools in `/mcp`.
- Eval: keep each fixed problem as a smoke prompt with its expected signal, and rerun the set after Claude Code upgrades. Several behaviours here are version-gated, for example comma-separated matchers from v2.1.191 and edits in a `.claude/` folder created mid-session from v2.1.257 [cc:debug-your-config].

## Pitfalls

- **Wrong global file**: hooks or permissions in `~/.claude.json` never apply → that file holds app state → move them to `~/.claude/settings.json` [cc:debug-your-config].
- **Invalid JSON**: a whole settings file is skipped, without a dialog in `-p` runs → a `//` comment or a trailing comma, since settings files are strict JSON → fix it; `/status` lists affected files and `claude doctor` gives details [cc:settings].
- **One bad matcher, many dead hooks**: unrelated hooks stop firing → an array matcher under `PreToolUse`, `PermissionRequest` or `PreSkillShellCommand` blocks the file's other hooks from loading → one string with `|` [cc:debug-your-config].
- **Stale view**: `/hooks` still shows the old definition → the watcher has a short stability delay → run `/hooks` again; restart only if the change never appears [cc:debug-your-config] [cc:hooks-guide].
- **Safe mode is not clean**: the problem survives safe mode → managed policy and managed hooks stay on → `/status`, then ask the administrator [cc:debug-your-config].
- **Sticky clean config**: later sessions start without your settings → in PowerShell `CLAUDE_CONFIG_DIR` stays set for the window → `Remove-Item Env:CLAUDE_CONFIG_DIR` [cc:debug-your-config].

## From practice

- Map the symptom to a layer before changing anything: ignored conventions point to instructions; a blocked command to a permission rule, sandbox, hook or managed policy; "works for one developer" to scope, local settings, credentials or environment. Change one thing at a time, and never fix by widening access (B16 ch.16).
- Begin long sessions with a short pre-flight of what loaded and how big each file is; seconds of reading catch a missing file before it causes a wrong answer (B13 ch.22).

## References

- cc:debug-your-config: the three causes, `/context` and per-feature commands, settings precedence, MCP and hook checks, safe mode and clean-config launch, common-causes table, debug log path.
- cc:settings: strict JSON; broken files skipped; `/status` and `claude doctor` for details.
- cc:hooks: hook entries merge across levels.
- cc:hooks-guide: debug-log strings for hook output that has no effect; restart when the watcher misses a change.
- cc:skills: skill name precedence; `claude plugin validate` for frontmatter.
- cc:mcp: MCP precedence by source.
- cc:sub-agents: `does not recognize or apply` in the debug log.
- cc:permissions: `Write`, `Glob` and `Grep` path rules are accepted but never match.
- cc:plugins/troubleshooting: the `/plugin` Errors tab lists load failures.

Links: run python scripts/cite.py S16

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.16 (symptom-to-layer triage).
- Harness Engineering, Ian Johnson, ch.22 (a pre-flight of what is loaded).
