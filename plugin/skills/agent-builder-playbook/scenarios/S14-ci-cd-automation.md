---
id: S14
title: Run Claude Code in CI/CD and automate code review
audience: claude-code
tags: [automation, permissions, security, cost]
triggers: [GitHub Actions with Claude, claude-code-action, claude -p in CI, headless mode, review every PR automatically, GitLab CI with Claude, nightly job, scheduled tasks, cron with Claude, output-format json, json-schema, my CI run hangs on a permission prompt, CI job uses no tools]
summary: A non-interactive Claude Code run with an explicit tool allowlist, turn and budget caps, schema-checked JSON output and a CI-owned credential, started by the GitHub Action, a GitLab job, a pipeline step or a cloud scheduled task.
official_refs: [cc:headless, cc:permission-modes, cc:permissions, cc:cli-reference, cc:agent-sdk/agent-loop, cc:agent-sdk/typescript, cc:github-actions, cc:gitlab-ci-cd, cc:code-review, cc:routines, cc:scheduled-tasks, cc:security]
further_reading: [B16 ch.16, B14 ch.7, B17 ch.7, B19 ch.17]
verified_on: 2026-12-06
---
# Run Claude Code in CI/CD and automate code review

## You are here when

- "I want Claude to review every pull request automatically."
- "My `claude -p` step finishes green but never ran the tests."
- "The CI job hangs, or every tool call is denied."
- "I need a nightly job that triages issues or updates dependencies."
- "A script has to read Claude's answer, not parse prose."
- "We run GitLab, not GitHub."

## Decide first

1. **What starts the run?** Default: pull request and issue events use the GitHub Action (or the GitLab job); a recurring job that needs no local files uses a cloud scheduled task; a build step uses `claude -p`.
2. **Read-only or writing?** Default: start read-only (review, triage, summaries). Writes arrive only as a branch or PR; the job never pushes directly to the default branch.
3. **Who reads the output?** Default: a script, so use `--output-format json` with `--json-schema`.
4. **Did you write the repository the job runs in?** Default: treat any PR branch as untrusted and run with `--bare` or `--setting-sources user`.
5. **Whose credential?** Default: a Claude Console API key stored as a CI secret, not a personal OAuth token.

## Recommended design

- **Pick the runner by trigger.** `anthropics/claude-code-action@v1` runs in interactive mode when the workflow gives no `prompt` (it waits for `@claude`) and in automation mode when it does, on any GitHub event including `schedule` [cc:github-actions]. On GitLab the integration is a beta maintained by GitLab: one job in `.gitlab-ci.yml` plus a masked `ANTHROPIC_API_KEY` variable [cc:gitlab-ci-cd]. A cloud scheduled task runs on a fresh clone with your machine off, at most once an hour, pushes to `claude/`-prefixed branches, and starts in auto mode [cc:scheduled-tasks] [cc:routines]. `/loop` needs an open session on your machine, so it is not a CI scheduler [cc:scheduled-tasks].
- **If you only want PR review, try the managed product first.** Code Review (Team and Enterprise) runs on Anthropic infrastructure with read-only repository access and never builds or runs your code; it takes `REVIEW.md` only from the target or default branch, never from the PR itself; an Owner sets Quick, Standard or Deep for the organization, with per-repository overrides [cc:code-review]. Build your own workflow when you need your prompt, model, triggers or GitLab [cc:code-review].
- **Grant tools explicitly.** From v2.1.302, `claude -p` with no mode set starts in Manual and denies every call that needs approval unless an allow rule, hook or `--permission-prompt-tool` approves it [cc:permission-modes]. The documented CI shape is `--permission-mode dontAsk` plus `--allowedTools` naming exactly what the job may run [cc:permission-modes]. In a folder never trusted, which is every CI checkout, committed `permissions.allow` rules are not used, while deny and ask rules are [cc:permissions]. In the Action a plain-text prompt has no shell or GitHub API access until `--allowedTools` in `claude_args` grants it [cc:github-actions].
- **Keep the repository from configuring the runner.** Without `--bare`, `claude -p` runs the project's hooks and connects its `.mcp.json` servers with no trust dialog [cc:headless]. `--bare` skips hooks, skills, subagents, MCP servers, auto memory and CLAUDE.md but still reads settings files and their permission rules; it never reads OAuth, so it needs `ANTHROPIC_API_KEY`, or an `apiKeyHelper` passed in the `--settings` JSON, and you pass context back with `--append-system-prompt-file` or `--settings` [cc:headless]. The project's `env` block still applies under `--bare` [cc:permissions]. The other option, `--setting-sources user`, skips the project's `.mcp.json` and its settings files, deny rules included [cc:permissions].
- **Bound every run and read how it ended.** `--max-turns` and `--max-budget-usd` work in print mode only; the budget is checked against a client-side estimate and can be exceeded, so leave headroom [cc:cli-reference]. A capped run ends with subtype `error_max_turns` or `error_max_budget_usd`, and only `success` carries a `result` [cc:agent-sdk/agent-loop]. The result message a `-p` run emits [cc:headless] has the fields listed under `SDKResultMessage`, `subtype` and `structured_output` among them [cc:agent-sdk/typescript]. With `--json-schema`, the answer lands in `structured_output`, and the field is absent when the run produced no valid output [cc:headless].
- **Credentials belong to the pipeline.** Store keys as CI secrets; for a secret shared across repositories use a Console API key, because an OAuth token from `claude setup-token` is tied to the person who made it [cc:github-actions]. PR titles, bodies and diffs are written by whoever opened the PR, and the docs advise against piping untrusted content straight into Claude [cc:security], so keep a review job read-only with a short tool list.

Rejected: `--dangerously-skip-permissions` to stop the hangs on an ordinary runner. Bypass belongs only in an isolated container or VM [cc:permission-modes], and `dontAsk` with an allowlist ends the hang without it.

**When not to use this.** On a Team or Enterprise plan with GitHub, turn on Code Review and stop unless it misses something you need. For polling while you are at the keyboard, `/loop` is enough. When the job needs approval callbacks, streaming or custom tools, move to the Agent SDK (S33). Org-wide rules for every developer are S15; permission and sandbox detail is S13.

## Build it

### A pipeline step with the CLI

1. Run the step locally first, with `ANTHROPIC_API_KEY` set:
   ```bash
   git diff origin/main...HEAD > pr.diff
   claude --bare -p "Review pr.diff for defects. Report only real bugs." \
     --append-system-prompt-file .claude/review-rules.md \
     --permission-mode dontAsk --allowedTools "Read" \
     --max-turns 8 --max-budget-usd 2 --output-format json \
     --json-schema '{"type":"object","properties":{"verdict":{"type":"string","enum":["pass","fail"]},"findings":{"type":"array","items":{"type":"string"}}},"required":["verdict","findings"]}' \
     > result.json
   jq -e '.subtype == "success" and has("structured_output")' result.json
   ```
2. List what the job must never touch: `python scripts/scaffold.py permissions --out . --set "test_command=npm test"` writes a snippet with `Read` denies for `.env` files and `secrets/**`. Committed deny rules apply in CI, but they come from the branch under review, so pass the same rules in the job with `--disallowedTools "Read(./.env)" "Read(./secrets/**)"` [cc:cli-reference], and pass every allow on the command line.

### GitHub Actions

1. In the repository run `/install-github-app` (repo admin, github.com only); it adds `claude.yml` and, if chosen, `claude-code-review.yml` [cc:github-actions].
2. For your own review logic, scaffold a skill and run it as the `prompt`: `python scripts/scaffold.py skill --out .claude/skills --set name=pr-review --set "what=Reviews a pull request diff for defects and posts inline comments" --set "when=a CI job asks for a pull request review"`. Check out the repo before the action step so the skill exists on the runner; the skill's `allowed-tools` grants its tools [cc:github-actions].
3. In the workflow, keep `permissions` minimal with `id-token: write`, add `--max-turns` to `claude_args`, set `timeout-minutes` and a `concurrency` group per PR [cc:github-actions]. To post inline comments, keep `--allowedTools "mcp__github_inline_comment__create_inline_comment"` in `claude_args`; that server only starts when named there [cc:github-actions].

### Scheduled jobs

- No local files needed: `/schedule nightly triage of new issues at 7am` creates a cloud scheduled task; protect the default branch so its `claude/` branches go through review [cc:routines].
- Repo-adjacent: a GitHub `schedule` trigger with a `prompt` runs the Action in automation mode; grant the tools the job needs in `claude_args` [cc:github-actions].

## Verify

- Lint: `python scripts/check.py .claude .claude/skills/pr-review`.
- Test: run step 1 on a branch with a planted bug. Pass if `jq -e` exits 0 and `verdict` is `fail`. Rerun with `--max-turns 1` and confirm your script fails the job on `error_max_turns` instead of passing it.
- Eval: commit a few fixture diffs, some with one planted bug each and some clean, run the step 1 command on each in CI, and post bugs caught versus false alarms on every PR that edits `.claude/review-rules.md`. Step 1 runs in `--bare`, which skips skills [cc:headless], so measure a `pr-review` skill through the Action instead.

## Pitfalls

- **Silent denial**: the job ends green and no test ran → `-p` starts in Manual and committed allow rules are unused in an untrusted checkout → pass `--allowedTools` and `--permission-mode` on the command line [cc:permission-modes] [cc:permissions].
- **Truncated run read as success**: partial output, green job → turn or budget cap reached → gate on `subtype == "success"` and on `structured_output` being present [cc:agent-sdk/agent-loop] [cc:headless].
- **Branch configures the runner**: a hook or MCP server from the PR branch executes → `-p` shows no trust dialog → `--bare` or `--setting-sources user` [cc:headless].
- **Bare mode cannot log in**: auth error on the first call → `--bare` never reads OAuth or the keychain → set `ANTHROPIC_API_KEY`, or pass an `apiKeyHelper` in the `--settings` JSON; bare mode ignores one in settings files [cc:headless] [cc:permissions].
- **One person's token**: every repo's workflow breaks when someone leaves → the OAuth token belongs to their subscription → an org secret holding a Console API key [cc:github-actions].
- **Quiet schedule**: the nightly cloud task stopped running → its GitHub connection expired, and after 72 hours without one the task turns off → reconnect GitHub, turn the task back on, and ask `/schedule` why a run did nothing [cc:routines].

## From practice

- Before an unattended job may write, settle seven things: trigger and who can fire it, exact prompt, tools, budget, output kind, a review gate it cannot bypass, and which secrets it needs (B16 ch.16).
- Green means the session started and exited. Fail the job unless the process exited 0 and the prompt's own completion line appears in the log (B14 ch.7).
- Hand the result to the next step through a file, never by interpolating it into a shell string, and gate on a fixed sentinel token rather than grepping prose for "critical" (B17 ch.7).
- Path filters that start the job only when source files change, and one run per PR with cancel-in-progress, save more than per-run caps (B17 ch.7).
- If the job opens pull requests or adds labels with the workflow's default `GITHUB_TOKEN`, GitHub starts no workflow runs from those events, so CI never checks the agent's PR. Give the job's writes a GitHub App or bot token (B19 ch.17).
- Send every run that ends without success, whether a non-zero exit, a turn or budget cap, or a goal judged impossible, to one place, such as a `needs-human` label with a comment saying where the run stopped (B19 ch.17).

## References

- cc:headless: `-p`, `--bare` and what it skips, flags that pass context back, untrusted-folder warning, `--output-format json`, `--json-schema`, `structured_output`, the `result` message.
- cc:permission-modes: Manual default for `claude -p`, denied calls, the `dontAsk` plus `--allowedTools` CI setup, bypass only in isolation.
- cc:permissions: what runs before a folder is trusted, unused project allow rules, `env` under `--bare`, `--setting-sources user`.
- cc:cli-reference: `--max-turns` and `--max-budget-usd`, print mode only, estimate-based budget; `--disallowedTools`.
- cc:agent-sdk/agent-loop: result subtypes and when `result` is present.
- cc:agent-sdk/typescript: `SDKResultMessage` fields: `subtype` values and `structured_output`.
- cc:github-actions: interactive and automation modes, `claude_args`, skills as prompts, inline-comment tool, secrets, API key versus OAuth token, scheduled workflows, cost controls.
- cc:gitlab-ci-cd: GitLab beta integration, job plus masked variable.
- cc:code-review: managed PR review: plans, read-only access, levels and who sets them, `REVIEW.md` source branch.
- cc:routines: cloud scheduled tasks, `/schedule`, `claude/` branches, auto mode in runs, the 72-hour GitHub reconnect window.
- cc:scheduled-tasks: comparison of cloud, Desktop and `/loop` scheduling.
- cc:security: avoid piping untrusted content straight into Claude.

Links: run python scripts/cite.py S14

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.16 (decisions before an unattended job writes).
- Build the Dreaming Loop: Obsidian + Claude Code, J Cook, ch.7 (green runs that did nothing; completion signals).
- The Claude Code Operating Model, Jia Huang, ch.7 (headless CI patterns, gating, cost controls).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.17 (an agent's own GitHub identity; one destination for failed runs).
