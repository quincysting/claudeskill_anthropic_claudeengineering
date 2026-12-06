---
title: Behaviour that changed recently
verified_on: 2026-12-06
official_refs: [cc:permissions, cc:permission-modes, cc:cli-reference, cc:hooks, cc:settings, cc:skills, api:agents-and-tools/agent-skills/overview, cc:commands, cc:plugins/manifest-reference, cc:sub-agents, cc:model-config, cc:agent-sdk/agent-loop, cc:sandboxing, cc:settings-reference, cc:scheduled-tasks, cc:plugin-evals, cc:mcp, api:build-with-claude/effort, api:build-with-claude/prompt-engineering/claude-prompting-best-practices, api:agents-and-tools/tool-use/define-tools, api:build-with-claude/compaction-threshold, api:build-with-claude/context-windows, cc:output-styles, cc:agent-teams, api:build-with-claude/handling-stop-reasons]
---
# Behaviour that changed recently

Older guides, books and blog posts (and model training data) still describe these the old way.
Each line was checked against the cited docs page on the date above. When a user's setup or an
answer depends on one of them, say so and link the page, because the products keep changing.

## Claude Code permissions and settings

- A `.claudeignore` file has no effect. Use `Read` deny rules [cc:permissions].
- A `Read` deny rule also blocks Edit and Write on that path (the Write check needs v2.1.228 or later) [cc:permissions].
- Auto mode is the built-in default on every plan from v2.1.283; admins can turn it off, and a session starts in Manual when the model does not support auto mode (some providers support fewer models). The old `--enable-auto-mode` flag was removed; use `--permission-mode auto` [cc:permission-modes] [cc:cli-reference].
- There is no `--sandbox` CLI flag. Turn the sandbox on with `/sandbox` or the `sandbox.enabled` setting [cc:sandboxing].
- `allowManagedPermissionRulesOnly` makes managed settings the only source of permission rules: allow, ask and deny rules in user, project and local files are ignored, so move deny rules into managed settings [cc:settings-reference].
- Settings files are watched and most edits apply to the running session without a restart [cc:settings].
- In Claude Code on the Anthropic API, fast mode runs on Fable 5.2, Opus 5.5 and Opus 5; on Google Cloud's Agent Platform, `/fast` switches to Fable 5.2 instead [cc:settings-reference].
- A new output style applies from your next message (before v2.1.251, only after `/clear` or a new session), and `/output-style [style]` switches it from v2.1.269 [cc:output-styles] [cc:commands].

## Hooks

- The default timeout is 600 seconds for command, http and mcp_tool hooks (not 60 or 30); timeouts are in seconds [cc:hooks].
- Some events use a shorter default: 30 seconds on UserPromptSubmit, PreModelSwitch and PostModelSwitch, 10 on MessageDisplay. All SessionEnd hooks get one 1.5-second budget, which a longer per-hook `timeout` can raise to at most 60 seconds [cc:hooks].
- A PreCompact hook that exits 0 without blocking has its stdout used as instructions for the compaction summary, up to 10,000 characters per hook [cc:hooks].
- A timed-out command, http or mcp_tool hook does not block; the call continues through normal permissions unless the hook sets `onFailure: "block"` [cc:hooks].
- A PreToolUse `"allow"` only skips the permission prompt; deny and ask rules are still evaluated [cc:hooks].
- Hook entries merge across settings levels; a higher level does not replace a lower one [cc:hooks].
- The hooks reference lists 34 events; exit code 2 blocks only on events that can block, such as PreToolUse, UserPromptSubmit and Stop [cc:hooks].

## Skills, commands and plugins

- `allowed-tools` pre-approves the listed tools; it does not restrict Claude to them. Use `disallowed-tools` to remove tools [cc:skills].
- Skill directories are watched, and `/reload-skills` rescans skill and command folders, so most changes need no restart [cc:skills] [cc:commands].
- A project command `.claude/commands/deploy.md` runs as `/deploy` (no `project:` prefix); a subfolder adds `folder:` [cc:skills].
- In Claude Code a skill's `name` need not match its folder; when `description` is missing, the first non-empty line of the body is used [cc:skills].
- Each installed skill costs about 100 tokens of metadata until it is used [api:agents-and-tools/agent-skills/overview].
- In `plugin.json`, `name` is the only required key, and the manifest file itself is optional [cc:plugins/manifest-reference].
- `/cost` is now an alias for `/usage` [cc:commands].
- `claude plugin eval` does not git-ignore its `results/` folder; add it to `.gitignore` [cc:plugin-evals].

## Subagents, sessions and automation

- Subagents nest at most three layers below the main conversation by default (not five) [cc:sub-agents].
- In the Agent SDK, size `maxTurns` as the number of tool-calling turns plus one more for the closing answer; set it too low and the run ends `error_max_turns` with no final answer [cc:agent-sdk/agent-loop].
- Recurring scheduled tasks in a session expire 30 days after creation (7 days before v2.1.330) [cc:scheduled-tasks].
- `/loop` without an interval lets Claude pick each delay, from one minute to one hour. Each run of a recurring task can start up to half its interval late, capped at 30 minutes; a `*/5` schedule is not delayed [cc:scheduled-tasks].
- `teammateDefaultModel` was removed in v2.1.234. A teammate's model comes from the spawn prompt, then its subagent definition's `model`, then `CLAUDE_CODE_SUBAGENT_MODEL` unless it is `inherit`, then the lead's current model [cc:agent-teams].
- Only `ultrathink` is recognized as a thinking keyword; "think" and "think hard" do nothing special [cc:model-config].
- Default `/effort` depends on the model: `medium` on Fable 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5, `xhigh` on Opus 4.7, `high` elsewhere. `/effort ultracode` changes planning, not the effort level [cc:model-config].
- MCP tool output over `MAX_MCP_OUTPUT_TOKENS` (default 25,000) is saved to a file and replaced by its path, not truncated [cc:mcp].

## Claude API and models

- Prefilling the last assistant turn returns a 400 error on Claude 4.6 and later models; use structured outputs or a tool with a constrained schema [api:build-with-claude/prompt-engineering/claude-prompting-best-practices].
- Forcing a tool with `tool_choice` `any` or `tool` returns 400 on several current models; check the define-tools page before relying on it, and prefer structured outputs or strict tool use [api:agents-and-tools/tool-use/define-tools].
- Tool names may be up to 128 characters (`^[a-zA-Z0-9_-]{1,128}$`) [api:agents-and-tools/tool-use/define-tools].
- On the API the default effort is `high` for most models and `medium` for Opus 5.5 and Haiku 5.5 [api:build-with-claude/effort].
- Server-side threshold compaction (`compact_20260112`) starts at 150,000 input tokens by default [api:build-with-claude/compaction-threshold].
- Current models have a 1M-token context window; 200K applies to older models [api:build-with-claude/context-windows].
- On the API, retrying a refused request on another model works for Fable 5.2, Fable 5.1, Fable 5, Opus 5.5, Opus 5, Sonnet 5.5 and Haiku 5.5. Haiku 5.5 has no server-side fallback, so retry it from your client; for a `reasoning_extraction` refusal, change the prompt instead [api:build-with-claude/handling-stop-reasons].
