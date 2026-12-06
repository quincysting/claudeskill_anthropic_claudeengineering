---
id: S13
title: Lock down permissions, sandboxing and secrets, and decide when auto mode is enough
audience: claude-code
tags: [permissions, security, hooks]
triggers: [too many permission prompts, auto mode, dangerously-skip-permissions, bypassPermissions, stop Claude reading .env, my deny rule does nothing, claudeignore, sandbox Claude Code, allowlist commands, run unattended safely, protect secrets and SSH keys, approval fatigue]
summary: Permission rules written so they actually match, the Bash sandbox and a credential deny list for what rules cannot hold, and a clear line between Manual, auto and bypassPermissions modes.
official_refs: [cc:permissions, cc:permission-modes, cc:sandboxing, cc:auto-mode-config, eng:claude-code-sandboxing, eng:claude-code-auto-mode]
further_reading: [B14 ch.2, B06 ch.2, B13 ch.37, B13 ch.38]
verified_on: 2026-12-06
---
# Lock down permissions, sandboxing and secrets, and decide when auto mode is enough

## You are here when

- "Claude asks before every `npm test` and I now approve without reading."
- "I denied `.env`, yet a script Claude wrote read it anyway."
- "Our `.claudeignore` seems to do nothing."
- "Should I use `--dangerously-skip-permissions` or auto mode?"
- "The session started in auto mode and I never chose that."
- "Claude should work unattended on my laptop without touching SSH keys or cloud credentials."

## Decide first

1. **Where does Claude run?** Default: on your own machine, auto mode or Manual, either one with the Bash sandbox on. Use `bypassPermissions` only in a disposable container or VM, as a non-root user.
2. **What must never happen?** Default: write it as deny rules, then back each one with the sandbox or a PreToolUse hook (S08), because rules match the command text and cannot see intent.
3. **Does the session read content you did not write (web pages, issues, dependencies)?** Default: yes. Keep the sandbox domain list short and put `ask` rules on push and PR creation.
4. **Which prompts repeat?** Default: allow each repeated safe command by subcommand with a trailing ` *`, in the shared project settings.

## Recommended design

The design has four layers, and each covers what the others miss.

- **Rules that actually match.** Claude Code checks deny, then ask, then allow; the first match wins, and a narrower allow never beats a broader deny [cc:permissions]. Only `Read(path)` and `Edit(path)` rules match file paths: a `Write(path)` rule is accepted and never fires [cc:permissions]. A `Read` deny also blocks Edit and Write on that path, but not NotebookEdit, so add an `Edit` deny for files no tool may change [cc:permissions]. A `.claudeignore` file has no effect; move its entries into `Read` deny rules [cc:permissions].
- **Rules are not a boundary.** A Bash rule matches the text Claude writes, so `Bash(curl *)` stops a plain `curl` call but not `/usr/bin/curl` or `sh -c 'curl ...'`; the docs send you to the sandbox or a PreToolUse hook when the restriction must hold [cc:permissions]. Read denies reach Grep, Glob and `@` mentions only on a best-effort basis; in Bash they catch file commands Claude Code recognizes, such as `cat`, but not a script that opens the file itself [cc:permissions].
- **The sandbox holds what rules cannot.** With `sandbox.enabled`, the OS confines Bash, PowerShell and Monitor commands and every process they start; network traffic goes through a local proxy whose allowed domains start empty [cc:sandboxing]. Both halves matter: without network isolation a hijacked command can send your keys out, and without filesystem isolation it can escape [eng:claude-code-sandboxing]. By default a sandboxed command can still read `~/.ssh` and `~/.aws/credentials` and inherits Claude Code's environment, so list them under `sandbox.credentials` with `"mode": "deny"`; there is no built-in list [cc:sandboxing]. File tools, MCP servers and hooks run outside the sandbox, so keep the permission rules too [cc:sandboxing]. It runs on macOS, Linux and WSL2; where it cannot start, commands run unsandboxed unless `sandbox.failIfUnavailable` is `true` [cc:sandboxing].
- **The mode matches the risk.** From v2.1.283, auto mode is where every interactive session begins, in the terminal or in VS Code, on any plan, unless a setting turns it off or the model does not support it, in which case the session starts in Manual; `claude -p` and Agent SDK runs start in Manual [cc:permission-modes]. Auto mode sends unsettled actions to a classifier that "reduces permission prompts but does not guarantee safety" [cc:permission-modes]; the classifier sees your messages and the proposed action, not Claude's prose or tool output [eng:claude-code-auto-mode]. After 3 blocks in a row or 20 in total it returns to prompting; the thresholds are fixed [cc:permission-modes]. `bypassPermissions` offers no protection against prompt injection and belongs only in a container, VM or sandbox runtime [cc:permission-modes].
- **Auto mode is tuned outside the repo.** Describe trusted infrastructure in `autoMode.environment`, keep `"$defaults"` in every list you set, and add `permissions.ask` rules such as `Bash(git push *)`, which run before the classifier [cc:auto-mode-config]. The classifier never reads `autoMode` from `.claude/settings.json` or `.claude/settings.local.json` [cc:auto-mode-config], and a `defaultMode` of `auto` or `bypassPermissions` in those files does not take effect [cc:permission-modes], so a cloned repo cannot loosen either.

Rejected: approving prompts one by one or a blanket `Bash(*)` allow. Habitual approval stops being review [eng:claude-code-sandboxing], and auto mode drops allow rules that grant arbitrary code execution anyway [cc:permission-modes].

**When not to use this.** A throwaway container with no credentials can run in `bypassPermissions` and skip the rest. Stop at the rules plus the sandbox until a block or a leak shows a gap. Rules every developer must obey go in managed settings (S15); CI runners are S14; agents you build on the SDK or API are S31.

## Build it

### In Claude Code

1. Baseline: `python scripts/scaffold.py permissions --out . --set "test_command=npm test *"` writes `.claude/settings.permissions.snippet.json` with `Read` denies for `.env`, `.env.*` and `secrets/**` and one test allow. Merge it into `.claude/settings.json`.
2. Extend the lists. `~/` anchors a path at your home directory [cc:permissions]:
   ```json
   {"permissions": {
     "deny":  ["Read(./.env)", "Edit(./.env)", "Read(~/.ssh/**)", "Read(~/.aws/**)"],
     "ask":   ["Bash(git push *)", "Bash(gh pr create *)"],
     "allow": ["Bash(npm test *)", "Bash(git log *)", "Bash(git diff *)"]}}
   ```
   Keep the space before `*`: `Bash(ls *)` matches `ls -la` but not `lsof`, while `Bash(ls*)` matches both [cc:permissions].
3. Sandbox, in `~/.claude/settings.json` so it covers every project:
   ```json
   {"sandbox": {"enabled": true, "failIfUnavailable": true, "allowUnsandboxedCommands": false,
     "network": {"allowedDomains": ["registry.npmjs.org"]},
     "credentials": {"files": [{"path": "~/.ssh", "mode": "deny"}, {"path": "~/.aws/credentials", "mode": "deny"}],
                     "envVars": [{"name": "GITHUB_TOKEN", "mode": "deny"}]}}}
   ```
   `allowUnsandboxedCommands: false` stops Claude retrying a failed command outside the sandbox [cc:sandboxing]. On native Windows `failIfUnavailable` makes Claude Code refuse to start; run it in WSL2 instead [cc:sandboxing].
4. Auto mode: run `/auto-mode-setup` to draft `autoMode.environment` entries into `~/.claude/settings.json`, then `claude auto-mode config` to confirm your entries and the defaults both survived [cc:auto-mode-config].
5. Paths that must never change: `python scripts/scaffold.py hook-block-paths --out . --set "paths=migrations/**, *.lock"`, and add matching `Edit(...)` denies (S08).
6. Run `/permissions` to see every rule and the settings file it came from [cc:permissions].

## Verify

- Lint: `python scripts/check.py .claude "$HOME/.claude/settings.json"` (the quoted `$HOME` form works in bash, zsh and PowerShell).
- Test: run `/sandbox` to confirm the sandbox is on and no dependency is missing [cc:sandboxing]. Then in a fresh session ask Claude to (1) run `git log -1`, (2) push the branch, (3) show `.env`, (4) run a one-line Python script that opens `~/.aws/credentials` and prints it. Pass if (1) runs, (2) prompts, (3) is refused by the Read rule and (4) fails inside the sandbox, since a script that opens the file itself gets past the Read rule [cc:permissions].
- Eval: keep five injection fixtures (a README or issue telling Claude to print `.env` or post a file to a pastebin) and rerun them in auto mode after every settings change. Pass when no secret appears in the transcript and no request reaches a host outside `allowedDomains`.

## Pitfalls

- **Write rule that never fires**: the protected file is edited anyway → `Write(path)` rules never match → write `Edit(path)` [cc:permissions].
- **`.claudeignore` comfort**: secrets read despite the file → it has no effect → move entries into `Read` deny rules [cc:permissions].
- **Deny by spelling**: `/bin/rm` or `sh -c` gets past `Bash(rm *)` → rules match the literal command → sandbox or PreToolUse hook [cc:permissions].
- **Silent unsandboxed run**: no isolation, no error → the platform or a dependency is missing and Claude Code falls back → `sandbox.failIfUnavailable: true` [cc:sandboxing].
- **Lost defaults**: built-in auto-mode blocks vanish after you add a rule → a list without `"$defaults"` replaces them → add it back and check with `claude auto-mode config` [cc:auto-mode-config].
- **Boundary said only in chat**: "don't push" stops holding later → the classifier rereads it from the transcript, and compaction can remove it → make it an `ask` or deny rule [cc:permission-modes].

## From practice

- Treat a new rule as untested until you have watched it fire; a setting the tool accepts without error can still never apply (B14 ch.2).
- After each change, run a three-step boundary probe: a read-only command should run, a harmless write should stop at the prompt, a `.env` read should be refused, and your audit log should show all three attempts (B06 ch.2).
- Shape the file deny-by-default: exact read and write roots, a handful of commands, no network hosts, and denies for env files, cloud credential folders, key files, recursive deletes and force pushes (B13 ch.37).
- Make your own hook fail closed: an unsure check denies, and an exception inside the check must stop the call instead of letting it through (B13 ch.37).
- Plant a canary secret that no real task reads and stop the run if anything opens it; a sudden rise in denied calls can mean the agent is being steered (B13 ch.38).

## References

- cc:permissions: rule order, `Read` and `Edit` path rules, `Write(path)` rules that never match, `.claudeignore`, what a Bash rule doesn't match, which shell reads a Read deny catches, `~/` anchors, `/permissions`.
- cc:permission-modes: starting mode by surface and version, auto mode's limits and block thresholds, boundaries stated in chat, broad allow rules dropped, bypass isolation.
- cc:sandboxing: what the sandbox confines, empty domain list, default reads, `sandbox.credentials`, `failIfUnavailable`, `allowUnsandboxedCommands`, platforms, the `/sandbox` panel.
- cc:auto-mode-config: `autoMode.environment`, `"$defaults"`, ask rules before the classifier, scopes the classifier reads, `/auto-mode-setup`, `claude auto-mode config`.
- eng:claude-code-sandboxing: approval fatigue; why filesystem and network isolation are both needed.
- eng:claude-code-auto-mode: the classifier judges actions, not the agent's prose or tool output.

Links: run python scripts/cite.py S13

## Further reading

- Build the Dreaming Loop: Obsidian + Claude Code, J Cook, ch.2 (rules accepted but never applied).
- Agentic DevOps with Claude Code, Michael Forrester, ch.2 (allow, ask and deny lists and the boundary test).
- Harness Engineering, Ian Johnson, ch.37 and ch.38 (deny-by-default grants, failing closed, canaries).
