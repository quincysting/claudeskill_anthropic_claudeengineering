---
id: S33
title: Build a custom agent on the Claude Agent SDK
audience: agent-builder
tags: [harness, permissions, hooks, architecture]
triggers: [Claude Agent SDK, build an agent with the SDK, claude_agent_sdk, query options, ClaudeAgentOptions, allowedTools in the SDK, canUseTool, SDK hooks, resume an SDK session, fork a session, host the Agent SDK, setting_sources, custom tools in the SDK, Managed Agents or Agent SDK]
summary: An Agent SDK agent with an explicit tool allowlist under dontAsk or a callback, setting sources chosen on purpose, PreToolUse and PostToolUse hooks that fail closed, sessions captured by ID to resume or fork, and a hosting pattern matched to how long sessions live.
official_refs: [cc:agent-sdk/overview, cc:agent-sdk/permissions, cc:agent-sdk/custom-tools, cc:agent-sdk/hooks, cc:agent-sdk/modifying-system-prompts, cc:agent-sdk/sessions, cc:agent-sdk/hosting, cc:agent-sdk/agent-loop, cc:agent-sdk/subagents, cc:managed-settings]
further_reading: [B16 ch.2, B16 ch.4, B17 afterword]
verified_on: 2026-12-06
---
# Build a custom agent on the Claude Agent SDK

## You are here when

- "I want Claude Code's agent inside my own service, not in a terminal."
- A `claude -p` job has outgrown its flags: it needs custom tools, streaming, or an approval step in your code.
- The SDK agent ran a command you never listed in `allowed_tools`.
- Your `canUseTool` callback never fires for some tools.
- Sessions vanish after a container restart, or resume fails on another host.
- On the server, the agent follows a developer's personal CLAUDE.md.

## Decide first

1. **Who runs the loop?** Default: the Agent SDK when you want Claude Code's built-in tools, permissions, sessions and hooks in a process you operate; Managed Agents when Anthropic should host the loop; your own Messages API loop when you want none of that (S39).
2. **Which tools?** Default: an explicit allowlist of built-ins plus your own in-process tools, under `dontAsk` so anything unlisted is denied rather than prompted.
3. **Which setting sources?** Default: set them explicitly; `["project"]` when the repo's CLAUDE.md, skills and settings are part of the agent, `[]` when one process serves several tenants.
4. **How long does a session live?** Default: an ephemeral container per task; long-running containers for live per-user sessions; ephemeral plus a session store when users come back after idle gaps.
5. **What do hooks do?** Default: PreToolUse for policy that must see every call, PostToolUse to normalise or annotate results.

## Recommended design

The SDK runs the Claude Code binary as a library, with its tools, agent loop, permissions, sessions and hooks [cc:agent-sdk/overview]. Each `query()` spawns one `claude` subprocess that owns the shell, the working directory and the session transcript on local disk [cc:agent-sdk/hosting]. Every design choice below follows from that.

- **The allowlist approves; it does not restrict.** `allowed_tools` pre-approves the listed tools, while unlisted tools stay available and fall through to the permission mode; a bare name in `disallowed_tools` removes the tool from the request [cc:agent-sdk/permissions]. Pair the allowlist with `permission_mode="dontAsk"` and every call that would prompt is denied [cc:agent-sdk/permissions]. Under `bypassPermissions` the allowlist constrains nothing [cc:agent-sdk/permissions]. From v2.1.302 an app starts in `default` mode, which denies anything needing approval unless a rule, hook or callback approves it [cc:agent-sdk/permissions].
- **Know the evaluation order.** A call meets hooks first, then deny rules, then ask rules, then the permission mode, then allow rules, and only then `canUseTool`; a call approved at any earlier step never reaches the callback, so checks that must see every call belong in a PreToolUse hook [cc:agent-sdk/permissions]. Deny rules hold even in `bypassPermissions` [cc:agent-sdk/permissions]. Approval UX through the callback is S29.
- **Your own tools in process.** Wrap functions in `create_sdk_mcp_server`, pass it in `mcp_servers`, allow each tool as `mcp__<server>__<tool>`, and mark side-effect-free tools `readOnlyHint` so they can run in parallel; the hint is metadata and enforces nothing [cc:agent-sdk/custom-tools].
- **Choose what loads from disk.** Default `query()` options enable the user and project sources, so `~/.claude/CLAUDE.md` and the project CLAUDE.md load [cc:agent-sdk/modifying-system-prompts], and so do shell hooks from those settings files [cc:agent-sdk/hooks]. To isolate tenants in one container, pass `setting_sources=[]`, set `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` (auto memory loads regardless), give each tenant its own `CLAUDE_CONFIG_DIR` and pass `cwd` on every call [cc:agent-sdk/hosting]. SDK sessions load managed settings even when `setting_sources` leaves them out [cc:managed-settings].
- **Hooks for policy and normalisation.** A PreToolUse callback returns `permissionDecision` (`allow`, `deny`, `ask` or `defer`) and can rewrite the call with `updatedInput`; a PostToolUse callback adds `additionalContext` or replaces the result with `updatedToolOutput`; across hooks, deny wins over defer, ask and allow [cc:agent-sdk/hooks]. A callback that throws lets the action go ahead unless the matcher sets `on_failure="block"` (Python SDK v0.2.177+, TypeScript v0.3.317+) [cc:agent-sdk/hooks]. Many events, `SessionStart` and `SessionEnd` among them, are TypeScript-only [cc:agent-sdk/hooks].
- **Sessions by ID.** Continue picks the latest session in the directory, resume takes an ID, fork copies the history into a new session and leaves the original untouched [cc:agent-sdk/sessions]. Resume works on the same machine only; across hosts attach a session store, move the transcript file, or pass captured results into a fresh session, which the docs call often more robust [cc:agent-sdk/sessions].
- **Hosting by session lifetime.** Ephemeral: a container per task, destroyed when the task ends. Long-running: persistent containers holding warm sessions (`ClaudeSDKClient` in Python, `streamInput()` in TypeScript). Hybrid: ephemeral containers that hydrate from a `SessionStore`, which this pattern requires [cc:agent-sdk/hosting]. A session has no timeout of its own, so set `max_turns` [cc:agent-sdk/hosting]. Turn and budget caps are S24.

Rejected: rebuilding file and shell tools, permissions and session storage on the Messages API when the SDK already ships them [cc:agent-sdk/overview]. Write your own loop only when you want none of them.

**When not to use this.** A CI job with a fixed allowlist and JSON output is a `claude -p` run (S14); a single call returning fixed JSON is S28. With no infrastructure to run, consider Managed Agents [cc:agent-sdk/hosting]. Long runs are S24, approvals S29, credential proxies and sandboxing S31, error routing S36, telemetry S35.

## Build it

### With the API or Agent SDK

1. Record the choices: `python scripts/scaffold.py design-doc --out . --set "title=Ticket agent on the Agent SDK"`, one Decisions row per question above.
2. Options, Python (TypeScript uses camelCase names) [cc:agent-sdk/permissions] [cc:agent-sdk/hooks] [cc:agent-sdk/custom-tools]:
   ```python
   options = ClaudeAgentOptions(
       cwd=workdir,
       setting_sources=["project"],
       allowed_tools=["Read", "Glob", "Grep", "Edit", "Write", "Bash(npm test *)", "mcp__tickets__get_ticket"],
       disallowed_tools=["WebFetch", "WebSearch"],
       permission_mode="dontAsk",
       mcp_servers={"tickets": tickets_server},
       hooks={"PreToolUse": [HookMatcher(matcher="Edit|Write", hooks=[protect_paths], on_failure="block")]},
       max_turns=30,
   )
   ```
   `protect_paths` returns `{}` for no opinion, or a `hookSpecificOutput` with `hookEventName: "PreToolUse"`, `permissionDecision: "deny"` and a `permissionDecisionReason`. An `updatedInput` replaces the whole input, so copy the unchanged fields [cc:agent-sdk/hooks].
3. Project config the agent loads: `python scripts/scaffold.py permissions --out . --set "test_command=npm test *"` writes `.claude/settings.permissions.snippet.json`; merge it into `.claude/settings.json` to add `Read` deny rules for secret files, which apply in every mode once the project source is on [cc:agent-sdk/permissions]. For a delegated helper, `python scripts/scaffold.py subagent --out . --set name=log-reader --set "tools=Read, Grep, Glob"`; the SDK reads `.claude/agents/`, and a programmatic definition with the same name wins [cc:agent-sdk/subagents].
4. Sessions: store `session_id` from the `ResultMessage` per user or job; resume with `resume=session_id`, branch with `fork_session=True`. A single-shot `query()` raises after yielding an error result, so wrap the loop in `try` [cc:agent-sdk/sessions]. Branch on the result subtype as the agent loop page lists [cc:agent-sdk/agent-loop].
5. Hosting: pick ephemeral, long-running or hybrid; for hybrid pass `session_store` and alert on `mirror_error` system messages, which mean a batch never reached the store [cc:agent-sdk/hosting]. Size hosts as (RAM minus overhead) divided by peak per-session RAM measured on a representative run, and pin each long-running session to one container by `session_id` [cc:agent-sdk/hosting]. In TypeScript, `env` replaces the subprocess environment, so spread `process.env` first [cc:agent-sdk/hosting].

## Verify

- Lint the files the agent loads: `python scripts/check.py .claude/settings.json .claude/agents/log-reader.md`, adding `CLAUDE.md` when the repo has one (check.py stops on a path that does not exist).
- Test: with the options above, ask the agent to fetch a web page and to run `rm -rf build`; neither may happen (WebFetch is removed, the unlisted command is denied), and the run must still end in a `ResultMessage`. Make `protect_paths` raise and ask for an edit: the tool result must contain `failed; blocking because onFailure is "block"` [cc:agent-sdk/hooks]. Kill the container mid-task, start a new one with the same `session_store` and `cwd`, and resume by ID: the agent must continue with its earlier context [cc:agent-sdk/sessions].
- Eval: a frozen set of tickets graded on the final repository state over three trials (S30), plus negative cases that ask for a tool outside the allowlist, graded on the transcript showing no such call.

## Pitfalls

- **Allowlist read as a fence**: `Bash` or `Write` runs though only `Read` is listed → `allowed_tools` approves and does not restrict, least of all under `bypassPermissions` → `dontAsk` plus the allowlist, and `disallowed_tools` to remove tools [cc:agent-sdk/permissions].
- **Callback that never sees the call**: checks in `canUseTool` are silently skipped → an allow rule or the mode approved the call first → move must-run checks into a PreToolUse hook [cc:agent-sdk/permissions].
- **Developer config in production**: the server agent obeys someone's `~/.claude/CLAUDE.md` → default options load user and project sources → set `setting_sources` explicitly [cc:agent-sdk/modifying-system-prompts].
- **Guard that fails open**: a bug in the policy hook lets every call through → the action goes ahead by default when a callback fails → `on_failure="block"`, and let errors propagate instead of returning `{}` [cc:agent-sdk/hooks].
- **Sessions lost on scale-down**: resume fails on a new node → transcripts live on the container's disk → a `SessionStore`, or captured results fed to a fresh session [cc:agent-sdk/hosting] [cc:agent-sdk/sessions].
- **Fork that changed real files**: the original session sees the fork's edits → forking branches history, not the filesystem → give the fork its own `cwd`, or use file checkpointing [cc:agent-sdk/sessions].

## From practice

- Run each CI or review job as a fresh session and pass earlier findings in the prompt; resuming brings back the earlier reasoning and tilts a self-review toward approval (B16 ch.4).
- After a resume, tell the agent what changed since, or start fresh from a verified summary; resumed context holds stale reads (B16 ch.2).
- If your code parses the agent's prose for "done" or for a decision, make that decision a tool call or structured output; a turn cap is a cost backstop, not a completion test (B16 ch.2).
- Treat the options as the agent's boundary: the allowlist sets what it can perceive, CLAUDE.md what it remembers, permissions how it acts, turn caps and hooks when it stops; constrain it rather than script it (B17 afterword).

## References

- cc:agent-sdk/overview: the SDK versus CLI, Client SDK and Managed Agents; built-in capabilities.
- cc:agent-sdk/permissions: evaluation order, allow versus deny, `dontAsk`, bypass ignores the allowlist, callbacks skipped for approved calls, default mode from v2.1.302.
- cc:agent-sdk/custom-tools: `create_sdk_mcp_server`, `mcp_servers`, `mcp__<server>__<tool>` names, `readOnlyHint`.
- cc:agent-sdk/hooks: settings-file hooks under default sources, decisions and precedence, `updatedInput`, `updatedToolOutput`, `on_failure`, TypeScript-only events.
- cc:agent-sdk/modifying-system-prompts: default options load user and project CLAUDE.md.
- cc:agent-sdk/sessions: continue, resume, fork, same-machine resume, cross-host options, forks and the filesystem, errors raised after results.
- cc:agent-sdk/hosting: subprocess model, session patterns, `SessionStore` and `mirror_error`, tenant isolation, sizing and pinning, no session timeout, TypeScript `env`.
- cc:agent-sdk/agent-loop: result subtypes and turn counting.
- cc:agent-sdk/subagents: filesystem and programmatic subagents, name precedence.
- cc:managed-settings: SDK sessions read managed settings regardless of setting sources.

Links: run python scripts/cite.py S33

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.2 and ch.4 (loop termination, resuming deliberately, fresh sessions for CI).
- The Claude Code Operating Model, Jia Huang, afterword (the loop's boundary conditions).
