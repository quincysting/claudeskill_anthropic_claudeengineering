---
id: S12
title: Connect Claude Code to internal systems with MCP, safely
audience: claude-code
tags: [mcp, security, permissions, context]
triggers: [connect Claude Code to Jira, connect Claude Code to Sentry, connect to our database, add an MCP server, .mcp.json, MCP server won't connect, MCP is eating my context, share MCP servers with the team, MCP OAuth, is this MCP server safe, claude mcp add, give Claude access to our internal API]
summary: The lightest connection that works (a CLI, a remote server, or a local stdio server) at the right scope, with credentials kept out of committed files through ${VAR} expansion, tool search left on, and permission rules that name the tools Claude may call.
official_refs: [cc:costs, cc:mcp, cc:mcp-quickstart, cc:permissions, cc:security, cc:sub-agents, cc:debug-your-config, cc:headless, cc:agent-sdk/typescript, cc:managed-mcp, blog:building-agents-that-reach-production-systems-with-mcp]
further_reading: [B16 ch.10, B06 ch.7, B05 ch.4, B19 ch.7, B19 ch.11]
verified_on: 2026-12-06
---
# Connect Claude Code to internal systems with MCP, safely

## You are here when

- "Connect Claude Code to our issue tracker and the reporting database."
- A teammate's `.mcp.json` holds an API token in plain text.
- `/mcp` lists a server as connected with zero tools, or not at all.
- Tool definitions from servers you rarely use crowd the context.
- Security asks which systems Claude can reach and what it can change there.

## Decide first

1. **Is there a good CLI?** Default: let Claude run it; add MCP for systems without one, or when you need OAuth sign-in or reach beyond your machine.
2. **Who needs the server?** Default: personal credentials at local scope (the default); a team tool in project `.mcp.json` with `${VAR}` references; your own tool for every project at user scope.
3. **Read or write?** Default: read-only credentials; tools that change data stay on a permission prompt.
4. **How many tools?** Default: leave tool search on; a heavy server that one task needs goes in that subagent's `mcpServers`.
5. **Does the organization need control?** Default: a managed allowlist (S15).

## Recommended design

- **CLI first, remote server second.** CLIs such as `gh`, `aws`, `gcloud` and `sentry-cli` add no per-tool listing to context [cc:costs]. A CLI stays on your machine and uses its own credential file; MCP standardizes auth and discovery, and one remote server reaches any compatible client. When a vendor offers a remote server, use it: it is the only kind that also runs for web, mobile and cloud agents [blog:building-agents-that-reach-production-systems-with-mcp].
- **Scope by audience.** Local scope is private to you in this project and stored in `~/.claude.json`; project scope is `.mcp.json` at the repository root, committed, with an approval prompt per teammate; user scope covers all your projects [cc:mcp]. Scope is fixed when you add a server: remove and re-add to change it [cc:mcp-quickstart]. When one server is defined in several places, the highest source wins whole, without merging fields: local, project, user, then plugin servers and claude.ai connectors [cc:mcp].
- **No secrets in committed files.** `.mcp.json` expands `${VAR}` and `${VAR:-default}` in `command`, `args`, `env`, `url` and `headers` [cc:mcp]. An unset variable without a default leaves the literal text and a warning in `claude mcp list`. Credential variables such as `ANTHROPIC_API_KEY`, your cloud provider's keys and `NPM_TOKEN` always read as empty when referenced in a remote server's `url` or `headers`, so a config cannot send them to a server [cc:mcp].
- **Name the tools Claude may call.** `mcp__<server>__<tool>` matches one tool and `mcp__<server>__*` the whole server. A settings file skips any `mcp__` rule written with parentheses; to match an MCP tool's input, pass a deny rule with `--disallowedTools` [cc:permissions]. Allow read tools by name, deny destructive ones, and let the rest prompt. A deny rule naming a whole tool removes it from Claude's context [cc:permissions].
- **Keep idle servers cheap.** Tool search is on by default, so only tool names and server instructions load at start [cc:mcp]. Disable servers you are not using in `/mcp` [cc:costs]. A server defined inline in a subagent's `mcpServers` connects when that subagent starts and never puts its tool descriptions in the main conversation [cc:sub-agents]. By default a result over 25,000 tokens (`MAX_MCP_OUTPUT_TOKENS`) is saved to a file and replaced by its path [cc:mcp].
- **Treat servers as code you chose to run.** Anthropic checks Directory connectors against its listing criteria, yet does not security-audit or manage any server, and reviewing `.mcp.json` does not show servers from other scopes, connectors or plugins [cc:security]. A server that fetches external content adds prompt-injection risk [cc:mcp].
- **Unattended runs skip approval.** In `claude -p`, Agent SDK and cloud sessions, project servers load without the prompt; `disabledMcpjsonServers` or `--strict-mcp-config` keeps them out [cc:mcp]. Organization-wide allow and deny lists live in managed settings [cc:managed-mcp].

Rejected: pasting a token into the `env` block of a committed `.mcp.json`. Use local scope for servers whose credentials stay out of version control, or a `${VAR}` reference [cc:mcp].

**When not to use this.** If a CLI covers the job, stop there. S10 covers whether MCP is the right extension point at all, and how to pair it with a skill that holds your schema and query patterns. Building the server itself is out of scope here.

## Build it

### In Claude Code

1. Remote server with sign-in: `claude mcp add --transport http issues <url>`. `claude mcp list` then shows `! Needs authentication`; sign in with `claude mcp login issues` or from `/mcp` [cc:mcp-quickstart] [cc:mcp].
2. Local server shared with the team: `python scripts/scaffold.py mcp-config --out . --set server=reports --set command=reports-mcp --set token_var=REPORTS_TOKEN`. It writes `.mcp.json` with `"env": {"REPORTS_TOKEN": "${REPORTS_TOKEN}"}`; each developer exports the variable. Use absolute paths for scripts in `command` or `args`: relative ones resolve against the directory Claude Code was started in [cc:debug-your-config].
3. Narrow permissions in `.claude/settings.json`:
   ```json
   {"permissions": {
     "allow": ["mcp__reports__run_saved_query", "mcp__issues__get_issue"],
     "deny": ["mcp__issues__delete_issue"]}}
   ```
4. A server only one agent needs, in that subagent's frontmatter [cc:sub-agents]:
   ```yaml
   mcpServers:
     - warehouse:
         type: stdio
         command: warehouse-mcp
   ```
5. Start Claude Code, approve the project servers, and check `/mcp`. For CI, add `--strict-mcp-config` and pass the servers you intend with `--mcp-config` [cc:mcp].

## Verify

- Lint: `python scripts/check.py .mcp.json .claude` (literal secrets in `env` or `headers`, permission rule syntax).
- Test: `claude mcp list` shows `✔ Connected` [cc:mcp-quickstart] and no missing-variable warning [cc:mcp]. In a session, name the server: "Use the issues server to list open P1 bugs". The tool call must carry the server's name; otherwise another tool such as web fetch answered [cc:mcp-quickstart]. Then ask it to delete an issue: no delete call may run, because the denied tool is not in Claude's context [cc:permissions].
- Eval: a CI smoke step that runs `claude -p` with `--mcp-config .mcp.json --output-format stream-json --verbose` and one prompt naming each server. Fail it when the `system/init` event has an `mcp_server_errors` key, when a server in `mcp_servers` has status `failed` or `needs-auth`, or when the transcript lacks that server's tool call [cc:headless] [cc:agent-sdk/typescript]. Run it before any agent eval, so a dead server is not mistaken for a weak agent.

## Pitfalls

- **Token in the file**: a secret ends up in git history → literal value in `env` or `headers` → `${VAR}` reference or local scope; rotate the token [cc:mcp].
- **Dismissed approval**: a project server never appears → its one-time prompt was dismissed → `claude mcp reset-project-choices`, restart, approve [cc:debug-your-config].
- **Relative path**: the server starts from one directory and fails from another → `command` or `args` resolve against the launch directory → absolute paths [cc:debug-your-config].
- **Credential that reads as empty**: a remote server answers 401 with `Bearer ${ANTHROPIC_API_KEY}` in `headers` → such names never expand toward a remote server → copy the value into a variable of your own name [cc:mcp].
- **Rule with a specifier**: Claude is still prompted on every call → settings files skip `mcp__` rules with parentheses, and `claude doctor` lists them → allow by tool name; block specific inputs with `--disallowedTools` or a hook (S08) [cc:permissions].
- **Silent connect in CI**: a `-p` run in a cloned repo connects every server in its `.mcp.json` → no approval prompt outside interactive sessions → `--strict-mcp-config`, or `disabledMcpjsonServers` [cc:mcp] [cc:headless].

## From practice

- Choose MCP when something has to discover the capability, such as several hosts or tools that change at runtime. A fixed call inside a pipeline you own is cheaper as a direct integration (B16 ch.10).
- Split read and write across separate servers or credentials, so a routing mistake cannot turn a diagnostic agent into one that changes data (B06 ch.7).
- Add a CLAUDE.md line saying which questions a server answers, then check after a restart and `/clear` that Claude reaches for it (B05 ch.4).
- Before adding a server named in an older tutorial, check that its package is still published and maintained. Several early reference servers, among them the Slack, GitHub, Postgres and Puppeteer ones, are deprecated; look for a maintained plugin in the official marketplace instead (B19 ch.7).
- When database tables hold personal data, have Claude query aggregates such as counts and averages rather than raw rows. Read-only access does not help here: whatever reaches the context stays there (B19 ch.11).

## References

- cc:costs: CLIs are more context-efficient than MCP; disable unused servers.
- cc:mcp: scopes and precedence, `${VAR}` expansion, credential names that read as empty, tool search default, output limits, prompt-injection warning, approval skipped in `-p` and SDK runs, `--strict-mcp-config`, sign-in.
- cc:mcp-quickstart: scope fixed at add time, `claude mcp list` statuses, naming the server to test it.
- cc:permissions: `mcp__<server>__<tool>` rules; `mcp__` rules with parentheses skipped; `--disallowedTools` for MCP inputs; bare-name denies remove the tool.
- cc:security: Anthropic does not audit MCP servers; `.mcp.json` is not the full list.
- cc:sub-agents: inline `mcpServers` keeps a server out of the main context.
- cc:debug-your-config: dismissed approvals, relative paths.
- cc:headless: `-p` connects project servers without a trust prompt; `mcp_servers` and `mcp_server_errors` in `system/init` for a CI gate.
- cc:agent-sdk/typescript: MCP server status values (`connected`, `failed`, `needs-auth`, `pending`, `disabled`).
- cc:managed-mcp: organization allow and deny lists.
- blog:building-agents-that-reach-production-systems-with-mcp: CLI, direct API and MCP compared; remote servers for reach.

Links: run python scripts/cite.py S12

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.10 (MCP or direct integration).
- Agentic DevOps with Claude Code, Michael Forrester, ch.7 (read and write split across identities).
- Agentic Coding with Claude Code, Eden Marco, ch.4 (adding and scoping MCP servers; recording server use in project memory).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.7 and ch.11 (deprecated reference servers; database access that keeps personal data out of context).
