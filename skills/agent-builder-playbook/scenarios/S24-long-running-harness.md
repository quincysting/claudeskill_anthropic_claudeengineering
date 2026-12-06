---
id: S24
title: Build a harness for a long-running agent
audience: agent-builder
tags: [harness, context, api, cost]
triggers: [long-running agent, agent loses track after hours, agent declares victory too early, resume after a crash, progress file, checkpointing an agent, overnight run, runaway agent burns money, context resets between sessions, initializer agent, max_turns, feature list]
summary: A harness that keeps state in a feature list, a progress log and git, bounds every run in code, verifies one feature at a time, and resumes cleanly in a fresh session or after a crash.
official_refs: [eng:effective-harnesses-for-long-running-agents, eng:harness-design-long-running-apps, blog:harnessing-claudes-intelligence, eng:building-c-compiler, api:agents-and-tools/tool-use/memory-tool, cc:agent-sdk/agent-loop, cc:agent-sdk/sessions, cc:agent-sdk/hosting, cc:how-claude-code-works, cc:cli-reference, cc:headless, cc:goal, api:agents-and-tools/tool-use/tool-runner, api:build-with-claude/compaction, api:managed-agents/budgets, api:managed-agents/define-outcomes, cc:plugin-evals]
further_reading: [B13 ch.33, B13 ch.35, B04 ch.13, B03 ch.10]
verified_on: 2026-12-06
---
# Build a harness for a long-running agent

## You are here when

- "My agent loses track after a few hours" and each new session starts half-blind.
- The agent reports the project finished while half the features do not work.
- A crash or context reset leaves half-written, undocumented code for the next session to untangle.
- An overnight run burned money retrying the same failing step.
- You need to resume a run after a restart or on another machine.

## Decide first

1. **Would a stock agent with a good brief do?** Default: run Claude Code or the Agent SDK with a clear task and a test command first; build a harness only when that falls short across sessions (S21).
2. **What bounds the run?** Default: a turn cap, a dollar cap and a wall clock, all enforced in code, plus a stop after two rounds with no progress. The model saying "done" never ends the run.
3. **Where does state live?** Default: a JSON feature list, a progress log and git commits in the workspace. Compaction handles growth inside one run, not handoff between runs.
4. **A separate evaluator?** Default: no. Add one only where the task sits beyond what the model does reliably alone, and have it test the running app.
5. **Where does it run?** Default: a container with no production credentials and a spend ceiling set before the first run.

## Recommended design

Work longer than one context window fails in two ways: the agent tries to build everything at once and runs out of room mid-feature, and a later session sees progress and declares the job done [eng:effective-harnesses-for-long-running-agents]. Compaction alone fixed neither, because its summary does not always hand the next session clear instructions [eng:effective-harnesses-for-long-running-agents]. Treat every session as a new shift with no memory: whatever it needs must be on disk.

- **One initializer run, then working runs.** The first run gets a different opening prompt: expand the request into a feature list with every entry failing, write an `init.sh` that starts the app, start a progress log, make the first commit. Later runs share the same system prompt, tools and harness [eng:effective-harnesses-for-long-running-agents]. The memory tool docs give the same pattern for API agents [api:agents-and-tools/tool-use/memory-tool].
- **Feature list in JSON, status-only edits.** Each entry has a description, test steps and `"passes": false`. Working runs may flip `passes` and nothing else; Anthropic chose JSON because the model rewrote it less often than Markdown [eng:effective-harnesses-for-long-running-agents].
- **A fixed opening and closing.** Open: confirm the directory, read the progress log, recent git log and feature list, run `init.sh` and a basic end-to-end check, and repair a broken state before new work. Take one failing feature. Close: commit with a descriptive message and update the log, leaving code fit to merge [eng:effective-harnesses-for-long-running-agents]. A feature counts as done only after end-to-end verification, not when its code is written [api:agents-and-tools/tool-use/memory-tool].
- **Bounds in code.** In the SDK, `max_turns` and `max_budget_usd` end the loop with `error_max_turns` or `error_max_budget_usd`; the budget includes subagent spend, and actual spend can exceed it by one response plus whatever running subagents spend before they stop, so leave headroom [cc:agent-sdk/agent-loop]. A session has no timeout of its own, so the wall clock is yours [cc:agent-sdk/hosting]. A Managed Agents `budget` pauses the session at the cap with `stop_reason` `budget_reached`, keeping history and sandbox [api:managed-agents/budgets].
- **Tests written for the agent.** An imperfect verifier leads the agent to solve the wrong problem. Have tests print a few lines and log detail to a file, with `ERROR` and the reason on one line; offer a fast deterministic sample because the agent cannot sense elapsed time, and add CI so a new commit cannot break old features [eng:building-c-compiler].
- **Judge apart from the builder when the task is hard.** Agents grade their own output too kindly; a separate evaluator tuned to be skeptical, clicking through the live app with a hard threshold per criterion, is easier to get right [eng:harness-design-long-running-apps]. It earns its cost only where the task exceeds the model's solo reliability [eng:harness-design-long-running-apps]. Managed Agents outcomes provide one: a grader in its own context window scores the work against your rubric [api:managed-agents/define-outcomes].
- **Resume, don't restart.** Save the `session_id`; after a limit stop, resume with a higher limit [cc:agent-sdk/sessions]. Across hosts, feeding captured results into a fresh session is often sturdier than moving transcripts [cc:agent-sdk/sessions]; the progress log is that captured result.
- **Compaction inside a run, files across runs.** The SDK compacts automatically; rules that must persist belong in CLAUDE.md, which is sent with every request, while early prompt text can be summarized away [cc:agent-sdk/agent-loop]. On the Messages API use on-demand compaction where available [api:build-with-claude/compaction]; S26 covers the context levers.
- **Remove scaffolding as models improve.** Each harness part stands for a guess about a model weakness. When a model ships, take parts out one at a time and keep only those that still move results [eng:harness-design-long-running-apps]; context resets one model needed became dead weight on the next [blog:harnessing-claudes-intelligence].

Rejected: one long session that relies on compaction; it tries to build everything in one pass, runs out of room mid-feature and leaves undocumented half-work [eng:effective-harnesses-for-long-running-agents].

**When not to use this.** A task that fits in one window needs only a turn and budget cap (S33, S39). Stop at feature list plus progress log until a run actually fails across sessions. Fan-out to many workers is S25, retries and error routing S36, approval gates S29.

## Build it

### In Claude Code

1. Initializer, once: ask Claude to read the spec, write `feature_list.json` (every entry `"passes": false`), `init.sh` and `claude-progress.txt`, commit, and implement nothing.
2. Put the working routine in CLAUDE.md (`python scripts/scaffold.py claude-md --out .` if there is none). A "Compact Instructions" section there tells compaction what to keep [cc:how-claude-code-works]:
   ```markdown
   ## Every session
   1. Read claude-progress.txt, feature_list.json and `git log --oneline -20`.
   2. Run ./init.sh and the smoke test. Fix anything broken before new work.
   3. Take the highest-priority entry with "passes": false. Only that one.
   4. Set "passes": true only after testing it end to end as a user would. Never edit or delete entries.
   5. Before you stop: commit, then append what you did and what is next to claude-progress.txt.
   ## Compact Instructions
   When compacting, keep the current feature, files touched and the last test output.
   ```
3. Run unattended with a ceiling, a turn clause and a clean stop. `/goal` keeps working until a separate model judges the condition met; it reads only the conversation, so name evidence Claude prints, and it does not change the permission mode, so allow the test and git commands first or run in auto mode [cc:goal]. `--max-budget-usd` works in print mode only [cc:cli-reference]. Stop with SIGINT: SIGTERM leaves the turn unfinished with no result [cc:headless].
   ```bash
   timeout --signal=INT --kill-after=2m 4h claude -p --max-budget-usd 25 \
     "/goal ./smoke.sh prints ALL PASS and feature_list.json has no false entries, or stop after 40 turns"
   ```
4. Run it in a container with the repository mounted, not on your own machine [eng:building-c-compiler], and keep production credentials out of it; S13 covers Claude Code's own sandbox.

### With the API or Agent SDK

- **Agent SDK:** set `max_turns` and `max_budget_usd`, load CLAUDE.md through `setting_sources=["project"]`, and branch on `ResultMessage.subtype`; only `success` carries `result`, and every subtype carries `session_id` and `total_cost_usd` [cc:agent-sdk/agent-loop]. On `error_max_turns` or `error_max_budget_usd`, catch the error a single-shot `query()` raises, then pass `resume=session_id` with a higher limit [cc:agent-sdk/sessions]. Enforce the wall clock with your own timer and the SDK's `interrupt()` so the turn closes cleanly [cc:headless].
- **Messages API, your own loop (S39):** bound it with the tool runner's `max_iterations` or your own counter [api:agents-and-tools/tool-use/tool-runner]. Keep the feature list and log in the workspace or in memory-tool files [api:agents-and-tools/tool-use/memory-tool].
- **Managed Agents:** set the budget at session creation; a session created without one cannot get one later. `"budget": {"type": "limit", "max_list_cost": {"amount": "3000", "currency": "USD"}}` caps list cost at $30 (amount in cents, as a string); raising or removing it resumes a paused session [api:managed-agents/budgets]. For a built-in evaluator, send `user.define_outcome` with a rubric; `max_iterations` defaults to 3, at most 20 [api:managed-agents/define-outcomes].
- Record the design: `python scripts/scaffold.py design-doc --out . --set "title=Long-running harness for the billing rebuild"`, with the bounds, state files and evaluator decision in the Decisions table.

## Verify

- Lint: `python scripts/check.py CLAUDE.md`.
- Test, kill and resume: start a run, send SIGINT mid-feature, then start a fresh session with the same prompt. Pass if its first actions read the log, feature list and git log and run `init.sh`, it finishes or reverts the half-done feature before taking another, and no entry flips to passing without an end-to-end check. Then give an SDK run `max_turns=3` on a large task: pass if it ends with `error_max_turns` and your code saves the `session_id` and resumes with a higher limit.
- Eval: on a frozen task set, track features passing per dollar and the false-pass rate (entries marked passing that your end-to-end script fails); compare against a solo run, and re-run after each model release with one component removed [eng:harness-design-long-running-apps]. If the routine ships as a plugin skill (S09), keep the drill as a case: `python scripts/scaffold.py eval-case --out . --set name=resume-mid-feature --set skill=build-routine --set "prompt=Continue the build from where the last session stopped."` (use your skill's name), seed the half-built repo through `context.scaffold_script` in a `case.yaml`, which runs only when you pass `--scaffold`, and write PASS conditions in `graders/criteria.md` [cc:plugin-evals].

## Pitfalls

- **Early victory**: a later session declares the project complete → no on-disk definition of done → feature list in JSON, every entry failing at the start, status-only edits [eng:effective-harnesses-for-long-running-agents].
- **Broken handoff**: each session spends its first hour repairing → the last one ran out mid-feature with no commit or log → one feature per session, commit and log before stopping, smoke test first [eng:effective-harnesses-for-long-running-agents].
- **Cap with no answer**: the run ends `error_max_turns` with no `result` → the cap counts every tool turn plus the final text turn → size it with headroom and resume with a higher limit [cc:agent-sdk/agent-loop] [cc:agent-sdk/sessions].
- **Budget overshoot**: spend lands past the cap → the check runs after each response, and subagents still running keep spending until they stop → leave headroom; Managed Agents can also pause slightly past the cap [cc:agent-sdk/agent-loop] [api:managed-agents/budgets].
- **Self-approved work**: QA passes, the app is broken → the evaluator found bugs and argued itself out of them → tune its prompt on the logs where its verdict differs from yours [eng:harness-design-long-running-apps].
- **Lost final turn**: a supervisor kill leaves no result to resume from → SIGTERM abandons the turn → SIGINT or `interrupt()` first, then stop the process [cc:headless].

## From practice

- Use three independent bounds (iteration cap, a budget checked before each iteration that throws when crossed, wall clock), and add a progress check that stops a loop oscillating between states (B13 ch.35).
- Give each item its own attempt cap and a dead-letter path so one item no edit can fix cannot consume the run, then hand it on as S36 describes; one unbounded loop ran the same dozen files four hundred times over a single flaky test (B13 ch.35).
- Stop on stagnation, not only on count: halt when two consecutive rounds repeat one failure signature or add nothing new, and log hypothesis, diff and result for every round (B04 ch.13).
- Restate the exit condition and locked rules verbatim every iteration; a compacted summary can drop them (B13 ch.35).
- Route the loop on a typed outcome from a ground-truth gate, never on a "done" flag the model wrote (B13 ch.35).
- Build a harness only for background execution, deterministic routing across models or tools, or a run that must replay identically or survive a crash; otherwise invest in the stock agent's instructions (B13 ch.33).
- Design the kill switch as a graded degrade (advisory mode, human approval for every decision, scope cut to critical operations) rather than one off switch, and rehearse it in drills (B03 ch.10).

## References

- eng:effective-harnesses-for-long-running-agents: the two failure modes, initializer and working runs, JSON feature list, session opening and closing routine, git and progress log as memory.
- eng:harness-design-long-running-apps: separate skeptical evaluator driving the live app, when it pays, removing components one at a time.
- blog:harnessing-claudes-intelligence: harness parts as assumptions that go stale; context resets as dead weight.
- eng:building-c-compiler: tests written for the agent, short output with greppable errors, fast sampled runs, CI, run in a container.
- api:agents-and-tools/tool-use/memory-tool: the multisession pattern; done only after end-to-end verification.
- cc:agent-sdk/agent-loop: `max_turns`, `max_budget_usd`, result subtypes, budget headroom, compaction and CLAUDE.md.
- cc:agent-sdk/sessions: resume by ID after a limit stop; resuming across hosts.
- cc:agent-sdk/hosting: no top-level session timeout.
- cc:how-claude-code-works: a Compact Instructions section in CLAUDE.md steers what compaction keeps.
- cc:cli-reference: `--max-budget-usd` works in print mode only.
- cc:headless: SIGTERM leaves the turn unfinished; SIGINT or `interrupt()`.
- cc:goal: `/goal` evaluator, turn clause, use with `-p`.
- api:agents-and-tools/tool-use/tool-runner: `max_iterations`.
- api:build-with-claude/compaction: on-demand compaction preferred where available.
- api:managed-agents/budgets: `budget` at creation, `budget_reached`, resuming by changing the cap.
- api:managed-agents/define-outcomes: `user.define_outcome`, separate-context grader, `max_iterations`.
- cc:plugin-evals: eval cases and `context.scaffold_script`.

Links: run python scripts/cite.py S24

## Further reading

- Harness Engineering, Ian Johnson, ch.33 (when to build a harness) and ch.35 (bounds, queues and dead-letter paths for loops).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.13 (bounding fix loops; stagnation).
- Agentic AI + Zero Trust: A Guide for Business Leaders, Josh Woodruff, ch.10 (kill switch as a graded degrade).
