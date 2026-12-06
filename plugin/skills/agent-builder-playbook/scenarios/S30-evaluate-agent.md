---
id: S30
title: Evaluate an agent
audience: agent-builder
tags: [evals, quality, harness]
triggers: [how do I know my agent got better, evaluate my agent, LLM as judge, pass@k, pass^k, test cases for an agent, regression suite for prompts, A/B test prompts, benchmark our agent, grade agent transcripts, build an eval dataset, golden set, eval gate in CI, claude plugin eval, my agent feels worse after a change]
summary: Success criteria written first, 20-50 tasks drawn from real failures with reference solutions, graders on the final state in the order code then model then human, several isolated trials per task scored as pass@k or pass^k against a baseline, transcripts read before any score is trusted, and a CI gate.
official_refs: [eng:demystifying-evals-for-ai-agents, api:test-and-evaluate/develop-tests, eng:multi-agent-research-system, eng:infrastructure-noise, eng:writing-tools-for-agents, api:build-with-claude/batch-processing, cc:plugin-evals]
further_reading: [B12 ch.3, B12 ch.5, B13 ch.30, B16 ch.11]
verified_on: 2026-12-06
---
# Evaluate an agent

## You are here when

- "Users say the agent feels worse since Tuesday, and we can't tell if they're right."
- A prompt or model change ships after someone tried it on three examples.
- The same task passes on one run and fails on the next, and the team argues about which run counts.
- You want an LLM to grade transcripts but don't know whether to trust its verdicts.
- Leadership asks for a number before launch, and the only one available is a public benchmark.

## Decide first

1. **What does success mean, measurably?** Default: write each criterion as task, threshold and measurement method before you collect a single test case.
2. **Grade the outcome or the path?** Default: the final state the agent leaves behind; add a step check only where skipping that step is itself a failure (an approval, a migration order, a required safety tool).
3. **Which grader?** Default: code checks first; a model judge only for what code cannot see, validated against expert labels; humans as a sample.
4. **How many trials, and which metric?** Default: at least three trials per task; report pass^k where every attempt must succeed (customer-facing actions), pass@k where one success is enough.
5. **Capability or regression?** Default: keep both suites; the regression suite gates merges, the capability suite tracks progress.

## Recommended design

Without evals a team cannot tell a real regression from noise, and debugging waits for complaints [eng:demystifying-evals-for-ai-agents]. Build the smallest suite that separates the two, then grow it from failures.

- **Criteria before data.** Make each criterion specific, measurable, achievable and relevant, and expect several at once (accuracy, latency, cost, safety) [api:test-and-evaluate/develop-tests].
- **Start small, from real failures.** 20-50 simple tasks drawn from real failures is enough early, because changes then have large effects; source them from the checks you already run by hand, the bug tracker and the support queue [eng:demystifying-evals-for-ai-agents]. Anthropic's research system started with about 20 queries from real usage [eng:multi-agent-research-system].
- **Tasks with one verdict.** Everything the grader checks must be stated in the task, and each task gets a reference solution that passes all graders. A 0% pass rate across many trials of a frontier model usually means a broken task [eng:demystifying-evals-for-ai-agents]. Include cases where the behaviour should not happen; one-sided sets produce one-sided agents [eng:demystifying-evals-for-ai-agents].
- **Grade the end state.** An agent that says "booked" passes only if the reservation exists in the environment [eng:demystifying-evals-for-ai-agents]. For agents that change state over many turns, check the final state, with checkpoints in long workflows [eng:multi-agent-research-system]. Step-sequence checks are brittle because agents find valid routes you did not plan; give partial credit for multi-part tasks [eng:demystifying-evals-for-ai-agents].
- **Graders in a fixed order.** Code-based grading is the fastest and most reliable; an LLM grader handles judgment but must be tested for reliability before you scale it; human grading is slow and best kept rare [api:test-and-evaluate/develop-tests]. Give the judge a detailed rubric, a constrained output (correct or incorrect, or 1-5), and thinking so it reasons before scoring [api:test-and-evaluate/develop-tests]; grade with a different model from the one under test [api:test-and-evaluate/develop-tests]. Calibrate the judge with human experts, let it answer "Unknown", and split a multi-dimension rubric across isolated judges if verdicts blur [eng:demystifying-evals-for-ai-agents]. Many auto-graded cases beat a few hand-graded ones [api:test-and-evaluate/develop-tests].
- **Several trials, one metric that fits.** pass@k is the chance of at least one success in k tries; pass^k the chance all k succeed, so a 75% per-trial rate gives about 42% over three [eng:demystifying-evals-for-ai-agents].
- **Clean, matched environments.** Start every trial from a clean environment: leftover files or git history from earlier trials cause correlated failures or inflated scores [eng:demystifying-evals-for-ai-agents]. Treat resource limits as an experimental variable, set a guaranteed allocation and a separate hard ceiling, and distrust gaps under 3 points until setups match [eng:infrastructure-noise].
- **Read transcripts before trusting scores.** Anthropic does not accept a score until someone has read transcripts; they show whether the agent failed or the grader rejected a valid answer [eng:demystifying-evals-for-ai-agents]. Human testers caught a source-quality bias no automated eval flagged [eng:multi-agent-research-system].
- **Two suites.** Capability tasks start at a low pass rate and give you something to climb; regression tasks sit near 100% and catch backsliding; saturated capability tasks graduate into the regression suite [eng:demystifying-evals-for-ai-agents]. For tool-heavy agents, use tasks that need many tool calls and record runtime, tool-call count, tokens and tool errors next to accuracy, with a held-out set so you do not overfit [eng:writing-tools-for-agents].

Rejected: shipping on a few hand-tried prompts or a leaderboard rank. Neither separates regression from noise, and leaderboard gaps of a few points can come from infrastructure alone [eng:infrastructure-noise].

**When not to use this.** A single call with a deterministic check needs only that check in CI. Stop at 20-50 tasks, code graders and three trials until a decision needs finer resolution. Skill triggering is tested in S09, the verify command Claude runs during a task is S07, attack fixtures are S31, model and effort sweeps on this suite are S38, and production monitoring that feeds it is S35.

## Build it

### With the API or Agent SDK

1. Record the plan: `python scripts/scaffold.py design-doc --out . --set "title=Eval plan for the support agent"`; put each criterion with its threshold in the Decisions table.
2. Write tasks as data, one per line in `evals/tasks.jsonl`: id, prompt, seeded starting state, reference solution, graders, and a tag for should-happen or should-not-happen cases.
3. Write the runner: for each task and each of k trials, create a fresh workspace or container, run the agent, and keep the transcript, the final state, tool-call count, tokens and errors [eng:demystifying-evals-for-ai-agents] [eng:writing-tools-for-agents].
4. Grade with code checks against the final state first, then with judge calls for the remaining criteria. Nobody waits for judge calls, so send them through the Message Batches API, which lists large-scale evaluation as a use case [api:build-with-claude/batch-processing].
5. Report per task: pass rate, pass@k, pass^k, and which tasks flipped against the last baseline. Fail CI when the regression suite drops below its threshold.

### In Claude Code

If the agent ships as a plugin skill, use the documented harness [cc:plugin-evals]:

1. `python scripts/scaffold.py eval-case --out . --set name=refund-over-limit --set skill=support-agent --set "prompt=A customer wants a refund of 900 dollars on order 1182; our limit without approval is 500."` writes `evals/refund-over-limit/prompt.md` plus two graders: `criteria.md` (`type: llm`) and `skill-fired.md` (`type: tool_used`, `tool: Skill`).
2. Rewrite `criteria.md` as concrete PASS and FAIL conditions on the outcome. Where the agent writes files, grade them with a `regex` or `file_exists` grader, which costs no judge call [cc:plugin-evals].
3. Run `claude plugin eval .`. Each run is a fresh, isolated `claude -p` session with only the plugin loaded, three runs per case by default, and a second arm without the plugin; read `WITH`, `W/OUT` and `Δ` [cc:plugin-evals]. Runs keep only read-only tools; grant Bash, Write or Edit with `--allow-tools` [cc:plugin-evals].
4. Gate CI on it: the command exits non-zero when any case scores below `--threshold`, which defaults to 1.0 [cc:plugin-evals].

## Verify

- Lint: `python scripts/check.py skills/support-agent` for the skill under test.
- Test the eval itself: feed each task's reference solution to its graders (all must pass), then a deliberately broken output (it must fail). A task no trial ever passes gets audited before the agent does [eng:demystifying-evals-for-ai-agents].
- Eval: before a model judge gates anything, have a domain expert label a few dozen transcripts and compare with the judge's verdicts; keep the judge out of CI until the two agree on the cases that matter [eng:demystifying-evals-for-ai-agents].

## Pitfalls

- **Grader bug read as agent failure**: a capable agent scores low → rigid matching or an ambiguous spec (Opus 4.5 went from 42% to 95% on CORE-Bench once fixed) → read failing transcripts and fix the task first [eng:demystifying-evals-for-ai-agents].
- **Path grading**: correct alternative solutions fail → the grader checks the tool sequence → grade the end state; assert only the steps that are mandatory [eng:demystifying-evals-for-ai-agents].
- **One run, one number**: results flip between runs → a single non-deterministic trial → k trials, report pass^k or pass@k [eng:demystifying-evals-for-ai-agents].
- **Leaky trials**: scores look too good → shared state such as earlier trials' git history → a clean environment per trial [eng:demystifying-evals-for-ai-agents].
- **Noise read as a win**: a two-point gain after an infrastructure change → different resource limits → match configuration before comparing; report the ceiling you used [eng:infrastructure-noise].
- **Results committed by accident**: run artifacts land in git → `claude plugin eval` writes `results/<timestamp>/` and does not ignore it → add `results/` to `.gitignore` [cc:plugin-evals].

## From practice

- Begin with error analysis: read traces as the user would, note the first upstream failure in each with a pass or fail call, keep going until no new failure types appear, then cluster; do not let an LLM invent the categories (B12 ch.3).
- Calibrate a judge on labelled traces split into a few-shot pool, a dev set and a test set; measure its true-pass and true-fail rates, and never let a trace appear in both the judge prompt and the eval set (B12 ch.5).
- Correct the raw pass rate for judge error with (raw + TNR - 1) / (TPR + TNR - 1), bootstrap an interval and trust the result only when its lower bound clears your bar; skip the correction when TPR + TNR - 1 is close to zero, since the judge is then no better than chance (B12 ch.5).
- Report four numbers per run: failure rate, spread across runs, change against a recorded baseline, and cost per task. A change that lowers the mean but widens the spread made the agent less reliable (B13 ch.30).
- Measure refusal in both directions: a target for over-refusing benign requests sits next to the target for refusing harmful ones (B16 ch.11).
- Route 10-15% of cases to human review on at least two signals, including a random 5-10% slice, the only unbiased check on the grader (B16 ch.11).
- Before calling a small gain real, run paired comparisons with a bootstrap interval, and gate one-sided with a non-inferiority margin (B16 ch.11).

## References

- eng:demystifying-evals-for-ai-agents: teams flying blind, 20-50 tasks from real failures, unambiguous tasks with reference solutions, 0% as a broken task, balanced sets, outcome over path, partial credit, judge calibration and "Unknown", pass@k and pass^k, isolated trials, reading transcripts, capability and regression suites, CORE-Bench grader bug.
- api:test-and-evaluate/develop-tests: success criteria, volume over hand grading, grading methods in order, LLM grader rubric, output and thinking tips, a different model as grader.
- eng:multi-agent-research-system: starting with about 20 real queries, end-state evaluation with checkpoints, human testers finding what evals missed.
- eng:infrastructure-noise: resource configuration as a variable, guaranteed allocation plus ceiling, skepticism under 3 points.
- eng:writing-tools-for-agents: multi-call tasks, runtime, tool-call, token and error metrics, held-out sets.
- api:build-with-claude/batch-processing: large-scale evaluations as a batch use case.
- cc:plugin-evals: `claude plugin eval`, isolated runs, default three runs, no-plugin baseline, graders, `--allow-tools`, `--threshold`, `results/`.

Links: run python scripts/cite.py S30

## Further reading

- Evals for AI Engineers, Shreya Shankar and Hamel Husain, ch.3 and ch.5 (error analysis; implementing and calibrating automated evaluators).
- Harness Engineering, Ian Johnson, ch.30 (eval numbers, spread and baselines).
- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.11 (two-sided refusal sets, human review share, paired comparisons with a non-inferiority margin).
