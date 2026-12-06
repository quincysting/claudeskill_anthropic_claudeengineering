---
id: S15
title: Share one Claude Code setup across a team
audience: claude-code
tags: [team, permissions, skills, mcp]
triggers: [roll out Claude Code to the team, managed settings, managed-settings.json, plugin marketplace, share skills across repos, settings developers can't override, same setup for every developer, block MCP servers org-wide, who owns CLAUDE.md, org policy for Claude Code, pin plugin versions, extraKnownMarketplaces, strictKnownMarketplaces, allowManagedPermissionRulesOnly]
summary: Committed project files for one repo, a SHA-pinned plugin marketplace for what many repos share, and a short managed policy for the rules that must bind everyone, with one named owner who prunes what stops earning its place.
official_refs: [cc:settings, cc:settings-reference, cc:managed-settings, cc:plugins/overview, cc:plugins/create-marketplace, cc:plugins/marketplace-reference, cc:plugins/org, cc:managed-mcp, cc:permissions, cc:plugin-evals, blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start]
further_reading: [B16 ch.16, B13 ch.12, B13 ch.25, B11 ch.22, B17 ch.10]
verified_on: 2026-12-06
---
# Share one Claude Code setup across a team

## You are here when

- "Every developer configured Claude Code differently and nobody knows which setup works."
- The same skills and hooks are copied by hand into a dozen repositories and drift apart.
- Security wants rules no developer can switch off: no bypass mode, no reading `.env`, no unknown plugins.
- A committed allow rule or marketplace "does nothing" on a teammate's machine.
- An MCP server or plugin has to be blocked across the company.
- Nobody can say who approves a change to the shared CLAUDE.md.

## Decide first

1. **Must the rule bind everyone, whatever they set locally?** Default: only security and compliance rules go in managed settings; everything else is a committed project file a developer may override in `.claude/settings.local.json`.
2. **How does managed policy reach machines?** Default: the MDM you already run (Jamf, Intune, Group Policy); else server-managed settings from the claude.ai admin console, the only channel cloud sessions read; else a `managed-settings.json` your config tooling places.
3. **Who uses the shared skills, hooks and MCP servers?** Default: one repo commits them under `.claude/`; several repos install one plugin from a team marketplace pinned to a reviewed commit.
4. **Who owns the setup?** Default: one named person owns settings, permission policy, the marketplace and CLAUDE.md conventions before broad access starts.

## Recommended design

Put each setting at the narrowest scope that still binds everyone it must.

- **Repo layer: commit it.** `.claude/settings.json` carries the team's permissions, hooks, plugins and needed env vars; a teammate overrides it for themselves in `.claude/settings.local.json`, which Claude Code keeps out of git when it writes the file [cc:settings]. List keys such as `permissions.allow` merge across files instead of replacing each other [cc:settings]. Committed `deny` and `ask` rules apply at once, but `allow` rules, `extraKnownMarketplaces` and most `env` values wait until each teammate trusts the folder, and some keys never apply from a repo file at all [cc:settings].
- **Many-repo layer: one plugin from your own marketplace.** A plugin packages skills, agents, hooks and MCP servers as one unit, updated from its marketplace [cc:plugins/overview]. A marketplace is a repo holding `.claude-plugin/marketplace.json` with `name`, `owner` and `plugins`; host it in a private repo for a private marketplace [cc:plugins/create-marketplace]. `extraKnownMarketplaces` registers it for everyone who opens the repo, `enabledPlugins` turns the plugin on, and project-scope enabling does not install it [cc:settings-reference], so each developer runs `claude plugin install <name>@<marketplace> --scope project` once [cc:plugins/org]. Set the marketplace `ref` to a full commit SHA so refreshes and auto-updates cannot move off reviewed code [cc:plugins/marketplace-reference]. Each enabled plugin keeps the description of every skill and agent Claude may invoke in context on every turn, used or not [cc:plugins/overview], so ship small plugins and retire unused ones.
- **Org layer: a short managed policy.** Nothing in user, project, local or `--settings` files overrides a managed key [cc:settings]. A developer can still change `model`, `permissions.defaultMode` and `effortLevel` by flag or command; limit them with `deniedModels` or `availableModels`, `permissions.disableBypassPermissionsMode` and `maxEffortLevel` [cc:managed-settings]. Lists merge, so a developer can still add allow entries until you set the matching `allowManaged*Only` lock [cc:managed-settings]. `allowManagedPermissionRulesOnly` makes Claude Code ignore allow, ask and deny rules from every non-managed file and from `--allowedTools` [cc:settings-reference], so the deny and ask rules you rely on must move into the managed policy too [cc:managed-settings], and repo allow rules no longer spare anyone a prompt.
- **Plugin, hook and MCP control.** `strictKnownMarketplaces` allowlists marketplace sources (an empty array blocks every source, Anthropic's included) and `blockedMarketplaces` blocks sources before anything downloads; a managed `enabledPlugins` entry force-enables a plugin, or blocks it everywhere when `false` [cc:managed-settings] [cc:settings-reference]. Under `allowManagedHooksOnly` only managed hooks, SDK hooks and hooks from force-enabled plugins run, so a hook that must bind everyone ships in a force-enabled plugin [cc:settings-reference]. MCP servers follow the same pattern through `managed-mcp.json`, `allowedMcpServers` and `deniedMcpServers` [cc:managed-mcp].
- **Know what each channel reaches.** Server-managed settings are fetched at startup and hourly, MDM policy is rechecked every 30 minutes, and a file reloads when it changes [cc:managed-settings]. Sessions in Anthropic-hosted cloud environments read only server-managed settings; Agent SDK sessions read managed settings even when `settingSources` leaves out user and project [cc:managed-settings]. Teams can each own a file in `managed-settings.d/`, ordered by a numeric prefix; their lists combine and a later file's single values win [cc:managed-settings].
- **An owner before the rollout.** The rollouts that spread fastest had one person or a small team wire up plugins and MCP servers before broad access. The minimum is a DRI with authority over settings, permission policy, the marketplace and CLAUDE.md conventions; start with approved skills, required code review and limited access, then widen [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start].

Rejected: a wiki page telling each developer what to configure. It drifts per machine; Claude Code reads files in git and managed policy, not the wiki [cc:settings].

**When not to use this.** A team on one repo needs only the repo layer; stop there. Add the marketplace when a second repo needs the same skills, and managed settings only when security names a rule that must survive a developer's override. Writing the permission rules themselves is S13, one hard rule as a hook is S08, packaging a skill is S09, a monorepo's per-package files are S04, and a setting that does not take effect is S16.

## Build it

### In Claude Code

1. Repo baseline: `python scripts/scaffold.py claude-md --out .`, then `python scripts/scaffold.py permissions --out . --set "test_command=npm test *"` and merge the snippet into `.claude/settings.json`. For a shared tool, `python scripts/scaffold.py mcp-config --out . --set server=internal-api --set token_var=INTERNAL_API_TOKEN` writes a `.mcp.json` whose credential each developer supplies from the environment. Commit all of it.
2. Marketplace: create `team-plugins/.claude-plugin/marketplace.json` with `name`, `owner` and one entry per plugin. Write each `source` as a path from the folder that holds `.claude-plugin/`, such as `"./plugins/team-standards"`, and keep each entry `name` equal to the `name` in that plugin's `plugin.json` [cc:plugins/create-marketplace]. Run `claude plugin validate ./team-plugins`, then `claude plugin marketplace add ./team-plugins` and `claude plugin install team-standards@team-plugins` on your own machine before you push. Give the marketplace a distinctive `name`: nobody can add two marketplaces with the same name [cc:plugins/create-marketplace].
3. Repo wiring, for teams without managed policy, in `.claude/settings.json`:
   ```json
   {"extraKnownMarketplaces": {"team-plugins": {"source": {"source": "github", "repo": "acme-corp/team-plugins", "ref": "<full 40-character commit SHA>"}}},
    "enabledPlugins": {"team-standards@team-plugins": true}}
   ```
   Every machine needs v2.1.324 or later to load a SHA-pinned marketplace, and a plugin entry with its own remote source needs its own `sha` [cc:plugins/marketplace-reference]. Third-party marketplaces do not auto-update unless the entry sets `"autoUpdate": true` [cc:settings-reference].
4. Managed policy: keep its source in an admin repo as `org-policy/settings.json`, reviewed like code, and let MDM or file tooling ship it as `managed-settings.json` to `/Library/Application Support/ClaudeCode/` (macOS), `/etc/claude-code/` (Linux, WSL) or `C:\Program Files\ClaudeCode\` (Windows) [cc:managed-settings]:
   ```json
   {"allowManagedPermissionRulesOnly": true,
    "permissions": {"disableBypassPermissionsMode": "disable",
                    "deny": ["Read(./.env)", "Read(./.env.*)", "Read(./secrets/**)"],
                    "allow": ["Bash(npm test *)"]},
    "strictKnownMarketplaces": [{"source": "github", "repo": "acme-corp/team-plugins"}],
    "extraKnownMarketplaces": {"team-plugins": {"source": {"source": "github", "repo": "acme-corp/team-plugins", "ref": "<full commit SHA>"}}},
    "enabledPlugins": {"team-standards@team-plugins": true}}
   ```
   The anthropics/claude-code repository keeps starter MDM templates (Jamf, Iru, Intune, Group Policy) under `examples/mdm` [cc:managed-settings].
5. Push the policy to one pilot machine first: a managed file that is not valid JSON makes Claude Code refuse to start [cc:managed-settings].
6. When you block an MCP server, tell the affected users; it disappears for them with no sign that policy is the reason [cc:managed-mcp].

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude/settings.json .mcp.json org-policy/settings.json`, and `claude plugin validate ./team-plugins` for the marketplace [cc:plugins/create-marketplace].
- Test: on the pilot machine run `/status`; the `Setting sources` line must read `Enterprise managed settings` with your channel in parentheses, such as `(file)` or `(remote)`, and `claude doctor` lists any entry it dropped [cc:managed-settings]. Then start `claude --dangerously-skip-permissions` in a fresh clone: it must open in another mode [cc:settings-reference]. Accept the trust dialog, check `claude plugin list` shows `team-standards@team-plugins` enabled, and ask Claude to open `.env`: its Read call must be denied [cc:permissions].
- Eval: give each team plugin a suite and rerun it before you move the pinned SHA. Start a case with `python scripts/scaffold.py eval-case --out team-plugins/plugins/team-standards --set name=review-style --set skill=team-review --set "prompt=Review the changes on this branch against our team standards."`, run `claude plugin eval .` in the plugin folder, and promote the new commit only if the with-plugin score and its lead over the no-plugin baseline hold [cc:plugin-evals].

## Pitfalls

- **Committed allow that never applies**: teammates still see prompts and get no plugins → `allow` rules and `extraKnownMarketplaces` wait for workspace trust, and an untrusted folder ignores the marketplace without a message, even in a `-p` run → each person accepts the trust dialog once [cc:settings] [cc:settings-reference].
- **Deny rules gone under the lock**: after `allowManagedPermissionRulesOnly`, `.env` reads work again and test runs prompt → project and user allow, ask and deny rules are all ignored → copy every rule you depend on into the managed policy [cc:settings-reference].
- **Marketplace install errors**: `not found in marketplace`, or `Source path does not exist` after validation passed → entry name differs from the manifest name, or a relative path starts in the wrong folder → make the names equal, and write paths from the marketplace root without `..` [cc:plugins/create-marketplace].
- **Silent drift**: a plugin changes under the team with no review → `ref` names a branch or tag → pin a full SHA and bump it by pull request [cc:plugins/marketplace-reference].
- **Policy that skips a surface**: cloud sessions ignore the MDM profile → only server-managed settings reach them → deliver what cloud sessions need server-side [cc:managed-settings].
- **Skills-directory plugins stop loading**: right after you set `strictKnownMarketplaces` → the allowlist has no `{"source": "skills-dir"}` entry → add it [cc:plugins/marketplace-reference].

## From practice

- Pilot a few workflows with a small group first; record which permissions they asked for, which hooks failed, which skills they used and which commands they still ran by hand, tighten the shared files, then widen (B16 ch.16).
- Before adding any MCP server, skill, hook or plugin, answer: what workflow it improves, who owns it, what access it needs, how it updates, how a developer knows to use it, how a failure gets diagnosed, and whether an existing tool already covers it (B16 ch.16).
- A permission policy nobody can explain, or a hook nobody can fix, is enforced but unowned, and the first hard week is when someone turns it off; name a person who can explain and repair each control (B16 ch.16).
- Promote a rule to the org layer only when three independent repos already carry it and it would survive a change of stack or of process; three repos cloned from one template count once (B13 ch.25).
- Prune on a cadence: ask of each rule whether the codebase still demonstrates it, and archive failures with a date and reason instead of deleting them (B13 ch.12).
- Write down the layering you chose (baseline plus overlay, team profiles, per-environment overrides) and link the note from the override file; drift will happen, and the note makes it diagnosable (B11 ch.22).
- Change the shared CLAUDE.md only by pull request with a senior approver, since it steers every teammate's agent (B17 ch.10).

## References

- cc:settings: the four scopes, local overrides, list merging, managed keys above every file, trust-gated keys, cloud sessions.
- cc:settings-reference: `allowManagedPermissionRulesOnly` effects, `enabledPlugins` by scope, `extraKnownMarketplaces` and `autoUpdate`, `strictKnownMarketplaces` lockdown, `allowManagedHooksOnly`, `disableBypassPermissionsMode`.
- cc:managed-settings: delivery channels and timing, file paths, MDM templates, what a developer can still change, `allowManaged*Only` locks, moving deny and ask rules under the lock, `managed-settings.d/`, surfaces, `/status`, `claude doctor`, refusal on invalid JSON.
- cc:plugins/overview: what a plugin bundles; per-turn context cost of enabled plugins.
- cc:plugins/create-marketplace: `marketplace.json` fields, relative paths, entry and manifest names, validate and install loop, distinctive names.
- cc:plugins/marketplace-reference: `ref` pinned to a full SHA, v2.1.324 requirement, entry `sha`, `skills-dir` in the allowlist.
- cc:plugins/org: each contributor installs a project-enabled plugin with `--scope project`.
- cc:managed-mcp: managed MCP controls; blocked servers disappear without a signal.
- cc:permissions: a `Read` deny rule stops Claude's file tools from reading the path.
- cc:plugin-evals: `claude plugin eval` and the no-plugin baseline.
- blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start: tooling before access, a DRI as the minimum owner, approved skills and limited initial access.

Links: run python scripts/cite.py S15

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.16 (staged rollout, vetting new tools, owned controls).
- Harness Engineering, Ian Johnson, ch.12 and ch.25 (auditing rules; promoting rules to an org charter).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.22 (documenting the configuration layering).
- The Claude Code Operating Model, Jia Huang, ch.10 (CLAUDE.md as reviewed team code).
