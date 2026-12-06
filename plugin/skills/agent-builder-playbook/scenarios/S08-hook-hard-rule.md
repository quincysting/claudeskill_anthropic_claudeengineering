---
id: S08
title: Enforce a hard rule with a hook
audience: claude-code
tags: [hooks, permissions, security, quality]
triggers: [never let Claude edit .env, block rm -rf, run prettier after every edit, PreToolUse hook, my hook doesn't block, exit code 2, stop Claude touching generated files, Claude keeps editing files it was told not to, deterministic guardrail, protect files with a hook, intercept tool calls, fail closed, onFailure]
summary: A deny rule plus a tested PreToolUse or PostToolUse command hook in committed settings that blocks or follows up a tool call every time, exits 2 to block, and fails closed with onFailure set to block.
official_refs: [cc:features-overview, cc:hooks-guide, cc:hooks, cc:permissions, cc:debug-your-config, cc:headless, cc:agent-sdk/hooks, blog:steering-claude-code-skills-hooks-rules-subagents-and-more]
further_reading: [B13 ch.20, B13 ch.19, B17 ch.5, B04 ch.18]
verified_on: 2026-12-06
---
# Enforce a hard rule with a hook

## You are here when

- "Never edit `.env`" is in CLAUDE.md and Claude edited it anyway.
- Formatting after edits depends on Claude remembering to run the formatter.
- Your hook runs, prints its warning, and the edit still happens.
- The guard script exits 1 on a violation.
- A rule must hold even when someone switches to `bypassPermissions` or auto mode.

## Decide first

1. **Prevent or react?** Default: `PreToolUse` to prevent; `PostToolUse` to format, lint or report, because the tool has already run.
2. **Can a script decide?** Default: a `command` hook. A `prompt` hook only when the hook input needs judgment; an `agent` hook (experimental) only when the check must read the repo.
3. **Block or ask?** Default: block an always/never rule; return `ask` for actions that are allowed but costly to get wrong.
4. **Who must it bind?** Default: committed `.claude/settings.json`. A rule nobody may switch off goes in managed settings (S15).
5. **What if the hook cannot run?** Default: fail closed with `"onFailure": "block"`.

## Recommended design

A hook is code the harness runs at a lifecycle event without Claude deciding. A line in CLAUDE.md or a skill that forbids editing `.env` is only a request; a `PreToolUse` hook that blocks the edit enforces the rule [cc:features-overview]. A prompted rule can lapse in a long session, under pressure, or after a prompt injection in a file Claude read [blog:steering-claude-code-skills-hooks-rules-subagents-and-more].

- **Deny rule first, hook for the rest.** A rule like `Edit(/.env)` is checked whatever a hook returns, and a hook's `allow` cannot loosen a deny or ask rule [cc:permissions]. Edit and Read deny rules also cover Bash commands Claude Code can analyze, such as redirections and `cat`, `sed`, `tee` [cc:permissions]. Add the hook where a rule cannot express the check: path patterns resolved in code, rewritten input, follow-up actions.
- **`PreToolUse`, because it fires first.** It runs before the call and before any permission-mode check, so its deny holds in `bypassPermissions` and `dontAsk` too [cc:hooks-guide]. `PostToolUse` cannot undo the call [cc:hooks-guide].
- **The exit-code contract.** Exit 2 blocks and Claude reads stderr as the reason. Exit 0 means no objection, not approval; the normal permission flow still runs. Any other code without valid JSON is a non-blocking error and the call proceeds [cc:hooks]. For structured decisions exit 0 and print `hookSpecificOutput.permissionDecision` (`allow`, `deny`, `ask`, `defer`) [cc:hooks].
- **Fail closed.** On most events a hook that fails to start, crashes or times out lets the action through. `"onFailure": "block"` on a `command`, `http` or `mcp_tool` hook makes any failure block the call (Claude Code v2.1.295 or later). It has no effect on `Stop`, `SubagentStop`, `TaskCompleted`, `TeammateIdle` or async hooks [cc:hooks].
- **Match on the tool, decide in the script.** The matcher compares tool names, case-sensitive, as one string such as `Edit|Write`; read the path from `tool_input.file_path` in the script [cc:debug-your-config] [cc:hooks-guide]. The `if` field (`Bash(git *)`) narrows Bash hooks best-effort only; hard allow or deny belongs in permission rules [cc:hooks-guide].
- **Close the side doors.** An `Edit|Write` hook never sees a shell command that writes the file. Deny rules catch the commands Claude Code can parse; a script that opens files itself still gets through, which only the sandbox stops (S13) [cc:hooks-guide] [cc:permissions].
- **Several hooks on one call.** They run in parallel; the most restrictive decision wins, in the order deny, defer, ask, allow, and a logging hook still writes when another hook denies [cc:hooks-guide]. If you rewrite input with `updatedInput`, keep one rewriter per tool: concurrent rewrites are not merged [cc:hooks-guide].

Rejected: stronger wording in CLAUDE.md. It stays a request, however it is phrased (S02).

**When not to use this.** A convention with exceptions stays prose (S02). If one deny rule expresses the boundary, stop there. A hook is not a sandbox: anything that must be impossible, not just refused, needs the sandbox (S13). Approval gates at deploy belong in CI (S14).

## Build it

### In Claude Code

1. Add deny rules for the protected paths to `permissions.deny` in `.claude/settings.json`, for example `"Edit(/.env)"`, `"Edit(/src/gen/**)"` [cc:hooks-guide].
2. Scaffold the guard: `python scripts/scaffold.py hook-block-paths --out . --set "paths=.env, .env.*, src/gen/**"` (on Windows add `--set python=python`). The script resolves `..` and symlinks before matching, exits 2 with a reason, and also exits 2 when it cannot parse its input.
3. Merge `.claude/settings.protect-paths.snippet.json` into `.claude/settings.json`; the snippet already sets `onFailure` on the handler. `args` selects exec form, so the path needs no shell quoting [cc:hooks]:
   ```json
   {"type": "command", "command": "python3",
    "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/protect_paths.py"],
    "onFailure": "block"}
   ```
4. For a follow-up action, scaffold a formatter hook: `python scripts/scaffold.py hook-format-on-edit --out . --set "formatter=gofmt -w" --set "extensions=.go"`. It exits 2 on a formatter error so Claude sees the message; stderr from a hook that exits 0 never reaches Claude [cc:hooks].
5. For dangerous commands, add a `PreToolUse` hook with matcher `Bash` that reads `tool_input.command` and exits 2 on the pattern [cc:hooks-guide]. Treat it as a backstop: a deny rule such as `Bash(rm *)` does not match `/bin/rm` or `find -delete` [cc:debug-your-config].
6. Run `/hooks` and confirm the hook is listed with its source file [cc:hooks]. Edits to settings apply without a restart [cc:debug-your-config].

### With the Agent SDK

Pass callbacks in `hooks` with a matcher; return `{}` for no decision [cc:agent-sdk/hooks]. Set `on_failure="block"` (Python) or `onFailure: "block"` (TypeScript) on the matcher, since a crashing callback otherwise lets the call through [cc:agent-sdk/hooks]. Settings-file hooks load only when the `project` setting source is enabled, as it is for default `query()` options [cc:agent-sdk/hooks].

## Verify

- Lint: `python scripts/check.py .claude` (settings JSON, hook nesting, handler `type` and `command`, permission rule syntax).
- Test offline, then live. `echo '{"tool_name":"Edit","tool_input":{"file_path":".env"}}' | python .claude/hooks/protect_paths.py; echo $?` must print the `Blocked:` line and 2; a normal path must give 0 [cc:hooks-guide]. Then ask Claude to add a comment to `.env`: the edit is refused with that message. Ask it to append to `.env` with a shell command: the deny rule must refuse it. Rename the script and retry: the error must say `blocking because onFailure is "block"` [cc:hooks].
- Eval: keep the offline cases as a CI test of the hook script: allowed path, protected path, `src/../.env`, a symlink into `src/gen/`, malformed JSON. A refactor that fails open then breaks the build.

## Pitfalls

- **Exit 1 as a block**: the call proceeds with a `hook failed` notice → only exit 2 or a JSON deny blocks → exit 2 on the violation path [cc:hooks].
- **Fail-open guard**: a missing interpreter, a crash or a timeout lets every edit through → failure is non-blocking by default → set `"onFailure": "block"` and watch the first run for `hook failed` [cc:hooks].
- **Bash side door**: `.env` changes although the hook works → the `Edit|Write` matcher never sees shell commands → add Edit deny rules, and the sandbox for scripts [cc:hooks-guide] [cc:permissions].
- **Matcher that matches nothing**: the hook never fires → lowercase `bash`, a typo, or an array; an array under `PreToolUse` also stops the file's other hooks from loading → one case-correct string, then `/hooks` [cc:debug-your-config].
- **JSON with no effect**: the decision is ignored and no error shows → a shell profile prints before the JSON, or `permissionDecision` sits outside `hookSpecificOutput` → guard profile output to interactive shells; run `claude --debug` and search for `Hook JSON output had unrecognized keys` [cc:hooks-guide].
- **Hooks gone in CI**: an unattended run edits a protected path → `--bare` skips settings and plugin hooks but still reads permission rules → keep the deny rule as the floor, and drop `--bare` for runs that need the hook [cc:headless].

## From practice

- Budget a hook by latency times frequency. A two-second check is fine on a rare event, but on every tool call people switch it off; scope it to the changed file or move it to commit or CI (B13 ch.20).
- Write guards to be runnable by hand, idempotent, silent on success and one line on failure, naming the rule that fired (B13 ch.20).
- Before writing blocking rules, run a `PostToolUse` audit hook with matcher `*` for several days and write `PreToolUse` rules from the risky patterns you see (B17 ch.5).
- Measure a commit-time gate at p95 and keep it under about 30 seconds; slower gates get bypassed (B13 ch.19).
- A git hook in `.git/hooks` is not cloned and `--no-verify` skips it; repeat the same check as a required CI job (B04 ch.18).

## References

- cc:features-overview: hook versus skill; a CLAUDE.md rule is a request, a blocking hook is enforcement; hooks merge across levels.
- cc:hooks-guide: event choice, exit 2 feedback, protected-files example, Bash side door, `if` field limits, parallel hooks and precedence, `updatedInput` limits, deny in every mode, JSON troubleshooting.
- cc:hooks: exit-code table, `permissionDecision`, `onFailure`, exec form with `args`, stderr on exit 0, `/hooks` menu.
- cc:permissions: deny and ask rules hold over hook decisions; what Edit and Read rules cover in Bash.
- cc:debug-your-config: matcher case and array mistakes, live reload, `Bash(rm *)` limits.
- cc:headless: `--bare` skips hooks but reads permission rules.
- cc:agent-sdk/hooks: callbacks, `{}` for no decision, `on_failure`, setting sources.
- blog:steering-claude-code-skills-hooks-rules-subagents-and-more: why a prompted never-rule can lapse; hooks and permissions as the enforcement methods.

Links: run python scripts/cite.py S08

## Further reading

- Harness Engineering, Ian Johnson, ch.19 and ch.20 (gate budgets; hook hygiene and failing closed).
- The Claude Code Operating Model, Jia Huang, ch.5 (observe with an audit hook, then add guardrails).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.18 (local hooks versus CI enforcement).
