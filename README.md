# Agent Builder Playbook

A Claude skill that turns "I want to do X with Claude and don't know how" into a design you can
build, with every recommendation linked to the official Anthropic page behind it.

It covers two jobs:

- Steering Claude Code: CLAUDE.md and rules, hooks, skills, subagents, MCP, permissions and
  sandboxing, CI, plugins, team settings and cost.
- Building your own agent on the Claude API or the Agent SDK: tools, MCP servers, context and
  memory, multi-agent patterns, long-running harnesses, structured output, guardrails, evals,
  observability, and the choice of model and effort.

The skill matches your situation to one of 40 scenario cards and asks only the questions whose
answers change the design. It then gives build steps for Claude Code or your own agent, writes
starter files, lints them and cites the docs page behind each claim.

> Community project. Not affiliated with, endorsed by or maintained by Anthropic. "Claude" and
> "Claude Code" are Anthropic's product names; the official documentation is the authority on how
> they work.

## How it works

![A request goes to SKILL.md, which ranks the 40 scenario cards with find_scenario.py. The chosen card drives the answer: scaffold.py writes starter files, check.py lints them, and cite.py adds official links from a catalog of 184 sources.](docs/how-it-works.png)

1. `find_scenario.py` ranks the 40 cards against your request, and the same words always give the
   same ranking. Claude checks that the card is for your setup (Claude Code or your own agent)
   before it uses the card.
2. Each card opens with the few questions whose answers change the design. Every question has a
   default, so a missing answer never blocks you.
3. Claude adapts the card's recommended design and build steps to your project, and `scaffold.py`
   writes starter files: CLAUDE.md, a glossary, hooks, a skill, a subagent, permissions, an MCP
   config, a design doc or an eval case.
4. `check.py` lints what was written: SKILL.md, CLAUDE.md, settings, `.mcp.json`, subagents and
   glossaries. Each finding names its rule, a fix and the docs page behind it. Every card also
   gives a test you can run and an eval to keep.
5. `cite.py` prints the card's official links from a catalog of 184 Anthropic sources whose links
   have been checked. Claude does not write links from memory.

## Install

### Claude Code, as a plugin (recommended)

```bash
claude plugin marketplace add quincysting/claudeskill_anthropic_claudeengineering
claude plugin install agent-builder-playbook@agent-builder-playbooks
```

Inside a session you can run the same two steps as `/plugin marketplace add ...` and
`/plugin install ...`. To pick up a newer version later, run `/plugin marketplace update agent-builder-playbooks`
in a session.

### Claude Code, as a plain skill

Copy the skill folder into your personal or project skills directory:

```bash
git clone https://github.com/quincysting/claudeskill_anthropic_claudeengineering
cp -r claudeskill_anthropic_claudeengineering/plugin/skills/agent-builder-playbook ~/.claude/skills/
# or, for one repository only: .claude/skills/agent-builder-playbook
```

### Claude apps and the Claude API

- **claude.ai**: zip the `plugin/skills/agent-builder-playbook` folder and upload it as a custom skill.
  Custom skills need a paid plan with code execution turned on.
- **Claude API**: upload the folder through the Skills API (`/v1/skills`) and include the code
  execution tool in your requests.

The scripts use only the Python 3.9+ standard library and never touch the network, so they run in
the sandboxed containers these surfaces provide.

## How to use it

You don't need to name the skill. Describe what you are trying to do and Claude loads it when the
request fits. Some requests and the card each one reaches:

| You say | Card |
| :- | :- |
| "I want my agent to understand our domain terms, maybe with an ontology, but I don't know how." | S03 |
| "Claude keeps editing generated files even though CLAUDE.md says not to." | S08 |
| "My skill never triggers, even when I say the exact words." | S09 |
| "Run Claude Code review on every pull request in GitHub Actions." | S14 |
| "Should this be one agent or several?" | S21 |
| "Build a tool so our agent can look up invoices in our billing API." | S22 |
| "My API agent forgets everything between conversations." | S26 |
| "How do I prove the new version of our support agent is better?" | S30 |

A typical answer gives the design for your case, the build steps, the files it wrote and checked,
how to test the result, when you can stop, and the official links.

You can also run the scripts yourself. Run them from your project's root, so generated files land
there, and point `SKILL` at the skill folder:

```bash
SKILL=path/to/plugin/skills/agent-builder-playbook
python "$SKILL/scripts/find_scenario.py" "stop Claude reading .env files" --top 3
python "$SKILL/scripts/cite.py" S13
python "$SKILL/scripts/scaffold.py" --list
python "$SKILL/scripts/scaffold.py" hook-block-paths --out . --set "paths=migrations/**, *.lock"
python "$SKILL/scripts/check.py" CLAUDE.md .claude --strict
```

Exit codes are 0 for success, 1 for findings or no result, 2 for a usage error.

## Scenario catalogue

Each card has the same parts: *You are here when*, *Decide first*, *Recommended design* (with what
was rejected and when not to use it), *Build it*, *Verify*, *Pitfalls*, *From practice*,
*References* and *Further reading*.

<!-- catalogue:start -->
Generated from the cards by `tools/build_index.py`. 40 scenarios.

### Steer Claude Code (20)

- **S01** [Onboard Claude Code to an existing repository](plugin/skills/agent-builder-playbook/scenarios/S01-onboard-existing-repo.md): A short CLAUDE.md that holds only what the repo cannot tell Claude, a committed permissions baseline and the exact build and test commands, so the first real task in an unfamiliar repo starts with the right context.
- **S02** [Make Claude follow team conventions reliably](plugin/skills/agent-builder-playbook/scenarios/S02-follow-team-conventions.md): Each convention placed by what one miss costs: CLAUDE.md or a path-scoped rule for guidance Claude may weigh, a hook, deny rule or CI check for anything that must hold every time.
- **S03** [Give the agent a shared domain vocabulary](plugin/skills/agent-builder-playbook/scenarios/S03-domain-vocabulary.md) *(also for agent builders)*: A human-owned glossary that Claude Code loads through CLAUDE.md and a router skill, or that an API agent reads through a cached prompt and a lookup tool, so every domain term resolves to one governed meaning.
- **S04** [Set up a monorepo or large codebase](plugin/skills/agent-builder-playbook/scenarios/S04-monorepo-large-codebase.md): Root plus per-package CLAUDE.md files, Read deny rules for generated and vendored code, starting Claude in the package and a short codebase map, so Claude loads only the part of a big repo the task touches.
- **S05** [Keep context healthy in long sessions](plugin/skills/agent-builder-playbook/scenarios/S05-long-session-context.md): A per-turn choice between continue, rewind, compact, clear and delegate, plus steered compaction and instructions placed where compaction keeps them, so long sessions stay accurate and affordable.
- **S06** [Plan before code](plugin/skills/agent-builder-playbook/scenarios/S06-plan-before-code.md): An explore, plan, implement, verify sequence where a spec interview and plan mode gate the expensive changes, and the approved plan is a committed file the build and the review both read.
- **S07** [Give Claude a check to run](plugin/skills/agent-builder-playbook/scenarios/S07-verification-loop.md): A pass/fail command Claude runs itself, wired as test-first steps, a verify skill, a goal or a Stop hook by how strict "done" must be, with the check protected from the agent it judges.
- **S08** [Enforce a hard rule with a hook](plugin/skills/agent-builder-playbook/scenarios/S08-hook-hard-rule.md): A deny rule plus a tested PreToolUse or PostToolUse command hook in committed settings that blocks or follows up a tool call every time, exits 2 to block, and fails closed with onFailure set to block.
- **S09** [Package a repeatable workflow as a skill, and test its triggering](plugin/skills/agent-builder-playbook/scenarios/S09-package-workflow-skill.md): A SKILL.md whose third-person description names the task and the words users type, a short body that routes to one-level references and runs bundled scripts, and a with-and-without test of prompts that should and should not trigger it.
- **S10** [Choose the right extension point](plugin/skills/agent-builder-playbook/scenarios/S10-choose-extension-point.md): One decision path that puts each need in the lightest Claude Code feature that does the job, CLAUDE.md or a rule, skill, subagent, hook or permission rule, CLI or MCP server, output style, and a plugin to ship them, with the card that builds each.
- **S11** [Run work in parallel](plugin/skills/agent-builder-playbook/scenarios/S11-parallel-work.md): The parallel mechanism (worktree sessions, subagents, agent teams, dynamic workflows or /batch) chosen by who coordinates, whether workers talk and whether they touch the same files, with isolation set up and the integration step decided before anything spawns.
- **S12** [Connect Claude Code to internal systems with MCP, safely](plugin/skills/agent-builder-playbook/scenarios/S12-mcp-internal-systems.md): The lightest connection that works (a CLI, a remote server, or a local stdio server) at the right scope, with credentials kept out of committed files through ${VAR} expansion, tool search left on, and permission rules that name the tools Claude may call.
- **S13** [Lock down permissions, sandboxing and secrets, and decide when auto mode is enough](plugin/skills/agent-builder-playbook/scenarios/S13-permissions-sandbox-secrets.md): Permission rules written so they actually match, the Bash sandbox and a credential deny list for what rules cannot hold, and a clear line between Manual, auto and bypassPermissions modes.
- **S14** [Run Claude Code in CI/CD and automate code review](plugin/skills/agent-builder-playbook/scenarios/S14-ci-cd-automation.md): A non-interactive Claude Code run with an explicit tool allowlist, turn and budget caps, schema-checked JSON output and a CI-owned credential, started by the GitHub Action, a GitLab job, a pipeline step or a cloud scheduled task.
- **S15** [Share one Claude Code setup across a team](plugin/skills/agent-builder-playbook/scenarios/S15-team-shared-setup.md): Committed project files for one repo, a SHA-pinned plugin marketplace for what many repos share, and a short managed policy for the rules that must bind everyone, with one named owner who prunes what stops earning its place.
- **S16** [Debug configuration that does not take effect](plugin/skills/agent-builder-playbook/scenarios/S16-debug-configuration.md): A layered check (loaded, overridden, written clearly, enforced) that uses /context, /status, the per-feature commands, safe mode and the debug log to find what actually loaded and from where, before anything is reworded.
- **S17** [Control cost and choose models and effort in Claude Code](plugin/skills/agent-builder-playbook/scenarios/S17-claude-code-cost-models.md): Read what sessions really spend with /usage, keep the prompt cache warm, fix model and effort at session start and raise effort before changing model, push noisy work into cheaper subagents, and give the team caps and per-user reporting.
- **S18** [Run a large migration or legacy modernisation with agents](plugin/skills/agent-builder-playbook/scenarios/S18-large-migration.md): A migration loop where a validated judge decides, a rulebook drives translation, failures form the queue, rule fixes propagate by regeneration, and no batch starts until the previous one passes a scripted gate.
- **S19** [Review AI-written code and set quality gates](plugin/skills/agent-builder-playbook/scenarios/S19-review-quality-gates.md): Independent review in a fresh context at each stage (security-guidance plugin in session, /code-review before push, managed Code Review on the PR), tuned with CLAUDE.md and REVIEW.md, with depth set by risk and merge authority kept with a person or a named gate.
- **S20** [Give Claude memory across sessions](plugin/skills/agent-builder-playbook/scenarios/S20-memory-across-sessions.md): The right store for each kind of knowledge: CLAUDE.md for rules you write, auto memory for what Claude learns, a progress file plus git for work in flight, and session resume when you need the same conversation back.

### Build your own agent (Claude API and Agent SDK) (20)

- **S21** [Decide workflow versus agent and pick a pattern](plugin/skills/agent-builder-playbook/scenarios/S21-workflow-or-agent.md): Every part of the system placed, step by step, on the ladder (code, one model call, a workflow pattern, one bounded agent loop, several agents) and recorded in a design doc with the rejected alternative and a measured baseline.
- **S22** [Design tools an agent can use well](plugin/skills/agent-builder-playbook/scenarios/S22-tool-design.md): A small set of intent-shaped tools whose descriptions say when to use each and when not, strict schemas where inputs cause side effects, short high-signal responses, instructive errors, and tool search or programmatic calling only where tool count or result size demands it.
- **S23** [Build an MCP server for your data](plugin/skills/agent-builder-playbook/scenarios/S23-mcp-server.md): An MCP server with a small intent-shaped tool surface, the transport its consumers can reach, the metadata Claude Code reads (size limits, approval, retry safety, tool search), and one path each for Claude Code, the Messages API connector and the Agent SDK.
- **S24** [Build a harness for a long-running agent](plugin/skills/agent-builder-playbook/scenarios/S24-long-running-harness.md): A harness that keeps state in a feature list, a progress log and git, bounds every run in code, verifies one feature at a time, and resumes cleanly in a fresh session or after a crash.
- **S25** [Build an orchestrator-worker or research system](plugin/skills/agent-builder-playbook/scenarios/S25-orchestrator-workers.md): A lead agent that splits work by context boundary, briefs each worker with objective, output format, tools and effort, runs independent pieces in parallel under hard caps, and verifies findings before it synthesises.
- **S26** [Engineer context and memory for an API agent](plugin/skills/agent-builder-playbook/scenarios/S26-agent-context.md): A context plan for an API agent that keeps the always-loaded part small, pulls detail in through tools, and picks compaction, context editing or the memory tool by where the tokens actually go.
- **S27** [Ground an agent in a knowledge base](plugin/skills/agent-builder-playbook/scenarios/S27-knowledge-grounding.md): A retrieval design sized to the corpus (whole corpus in a cached prompt, agentic search, or contextual retrieval with hybrid search and reranking), served to Claude as citable search results, with retrieval and answers scored separately.
- **S28** [Get reliable structured output](plugin/skills/agent-builder-playbook/scenarios/S28-structured-output.md): Schema-valid JSON from `output_config.format` or `strict: true` tools instead of prefill or forced tools, a schema kept inside the supported subset, code checks for what the schema cannot express, and explicit handling of the refusal, truncation and casing cases the guarantee does not cover.
- **S29** [Escalate to humans and add approvals](plugin/skills/agent-builder-playbook/scenarios/S29-human-escalation.md): Approval gates on irreversible tool calls and explicit escalation triggers, wired through the Agent SDK permission flow and canUseTool, Managed Agents permission policies or a dedicated tool, with every request carrying what a reviewer needs to decide.
- **S30** [Evaluate an agent](plugin/skills/agent-builder-playbook/scenarios/S30-evaluate-agent.md): Success criteria written first, 20-50 tasks drawn from real failures with reference solutions, graders on the final state in the order code then model then human, several isolated trials per task scored as pass@k or pass^k against a baseline, transcripts read before any score is trusted, and a CI gate.
- **S31** [Defend an agent against prompt injection and add guardrails](plugin/skills/agent-builder-playbook/scenarios/S31-prompt-injection-guardrails.md): Untrusted text delivered only as labelled tool results, reading kept apart from acting, credentials injected outside the sandbox, egress limited to named hosts, irreversible actions behind a typed tool and an approval, and screens that fail closed.
- **S32** [Cut cost and latency](plugin/skills/agent-builder-playbook/scenarios/S32-cost-latency.md): Prompt caching on a stable prefix with the right duration, batches for work nobody waits on, shorter outputs and fewer turns, all judged as cost and time per completed task.
- **S33** [Build a custom agent on the Claude Agent SDK](plugin/skills/agent-builder-playbook/scenarios/S33-agent-sdk.md): An Agent SDK agent with an explicit tool allowlist under dontAsk or a callback, setting sources chosen on purpose, PreToolUse and PostToolUse hooks that fail closed, sessions captured by ID to resume or fork, and a hosting pattern matched to how long sessions live.
- **S34** [Give an API agent skills](plugin/skills/agent-builder-playbook/scenarios/S34-api-skills.md): Anthropic's document skills or your own uploaded skills attached to a Messages API, Agent SDK or Managed Agents agent, with code execution, pinned versions and one workspace per tenant.
- **S35** [Observe and debug an agent in production](plugin/skills/agent-builder-playbook/scenarios/S35-observe-production.md): OpenTelemetry traces, metrics and events from every run, tagged with version, end user and tenant, content kept out unless approved, cost estimated per run and reconciled against the org usage API, alerts on result subtypes, stop reasons and spend, and a debugging habit that reads the transcript and suspects your own last change first.
- **S36** [Propagate errors across agents without losing work](plugin/skills/agent-builder-playbook/scenarios/S36-error-propagation.md): Failures that travel as data, from instructive is_error tool results to a worker report with an explicit status, so transient faults are retried with a cap, permanent ones reach the orchestrator with partial work intact, and a crashed run resumes instead of restarting.
- **S37** [Preserve provenance and cite sources](plugin/skills/agent-builder-playbook/scenarios/S37-provenance-citations.md): Every claim tied to a source span through the Citations API or search_result blocks, conflicts and gaps reported instead of averaged away, and claims without a source dropped.
- **S38** [Choose a model and effort level for each step](plugin/skills/agent-builder-playbook/scenarios/S38-model-and-effort.md): A starting model chosen capability-first or efficiency-first, an effort sweep on your own eval before any model change, full model IDs pinned in config, a breaking-change check before every swap, and a second model only when it beats the single model's cost curve.
- **S39** [Write the tool-use loop on the Messages API](plugin/skills/agent-builder-playbook/scenarios/S39-messages-api-tool-loop.md): A client-side agent loop that resends the full, append-only message list, answers every `tool_use` with a matching `tool_result` in one message, branches on every `stop_reason`, streams large outputs, and uses the SDK tool runner unless you need approvals, custom logging or conditional execution.
- **S40** [Write the system prompt and instructions for an agent](plugin/skills/agent-builder-playbook/scenarios/S40-agent-system-prompt.md): A short system prompt that gives the agent its role, the context and criteria it cannot infer and the reason behind each constraint, with examples only where a format is easier shown, measured against a test set and re-audited whenever the model changes.
<!-- catalogue:end -->

## Where the content comes from

Official Anthropic material is the authority. Every card's design rests on at least one official
page: the Claude Code and Claude API docs, Anthropic engineering posts, blog articles and courses.
All 184 cited sources are listed in
[`references/sources.json`](plugin/skills/agent-builder-playbook/references/sources.json) with the date
each link was last checked.

Practitioner books add experience, and only under *From practice*. When a book disagrees with the
current docs, the card follows the docs. Each practice line ends with a tag such as `(B16 ch.2)`,
meaning book B16, chapter 2; [`references/books.md`](plugin/skills/agent-builder-playbook/references/books.md)
lists the books. They are: *The Claude Certified Architect Study Guide* and *Codex CLI:
Agentic Engineering from First Principles* (Daniel Vaughan), *Harness Engineering* (Ian Johnson),
*Agentic Coding: Building Reliable Software with AI Agents* (Kaven Ward), *Advanced Claude Code –
Professional Edition* (Javier Rayón), *Evals for AI Engineers* (Shreya Shankar and Hamel Husain),
*101 Claude Code Tips* (Zenva Academy), *Build the Dreaming Loop* (J Cook), *The Claude Code
Operating Model* (Jia Huang), *Agentic AI + Zero Trust* (Josh Woodruff), *Agentic DevOps with
Claude Code* (Michael Forrester), *Agentic Coding with Claude Code* (Eden Marco), *Building Claude
Skills* (Pietro Montaldo) and *Practical Claude for Business* (Anton Voroniuk).

The cards are written in their own words. An automated check fails any card that shares a run of
10 or more words with a book, blog post or docs page in the source corpus. Each card records the
date it was last verified, and
[`references/recent-changes.md`](plugin/skills/agent-builder-playbook/references/recent-changes.md)
lists recent product changes that commonly trip people up.

## How it is tested

- Unit tests cover every script and maintainer tool: `python -m unittest discover -s tests`.
- `python tools/gates.py all --corpus <sources> [--online]` checks card structure and citations,
  coverage of the planned topics, the generated index and this README's catalogue, originality
  against the source corpus and, online, that every cited link resolves.
- A reviewer that did not write the cards checked all 40 of them claim by claim against their
  sources and ran every command they contain.
- The behaviour evals in [`plugin/evals/`](plugin/evals) run with `claude plugin eval`, each case three times
  with the skill and three times without it. In the full run for 1.0.1, 9 of the 10 cases passed,
  with an average score of 0.98 with the skill and 0.65 without. The skill loaded in all 24 runs
  of the eight cases that need it and in none of the 6 runs of the two unrelated requests, and
  each of its answers in those eight cases linked at least two official Anthropic pages. The
  tenth case asks Claude to save a GitHub Actions workflow file, and a run removes `Write` and
  `Edit` unless the command line grants them, so it could not pass that run. With those tools
  granted and a small git project as its starting folder, it passed all three runs. Run results
  are not in the repository. Reproduce them with
  `claude plugin eval plugin --runs 3 --no-publish --scaffold --allow-tools Write Edit`.
  `--scaffold` runs that case's `fixture.sh` as you, so read it first. Add `--keep-temp` and
  `tools/eval_links.py` checks that every link in the answers is in the catalog.

## Repository layout

```text
.claude-plugin/          marketplace manifest
plugin/                  the plugin; only this folder is installed
  .claude-plugin/        plugin manifest and icon
  skills/agent-builder-playbook/
    SKILL.md             how Claude uses the playbook
    scenarios/           40 scenario cards and INDEX.md
    references/          sources.json (catalog), books.md (book key), recent-changes.md
    scripts/             find_scenario, cite, scaffold, check (stdlib only)
    assets/templates/    starter-file templates for scaffold.py
  evals/                 behaviour eval cases for claude plugin eval
docs/                    the how-it-works diagram and its source
tests/                   unit tests
tools/                   maintainer tools: gates, catalog, index, eval link check
```

## Contributing

Corrections are welcome, especially where a product change has made a card out of date. Cite the
official page that shows the change, and run the tests and gates before you open a pull request.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
