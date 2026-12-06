---
id: S07
title: Give Claude a check to run
audience: claude-code
tags: [quality, workflow, hooks]
triggers: [Claude says it's done but it isn't, make Claude run the tests, test-driven development with Claude, verify its own work, verification loop, keep going until tests pass, check the UI with a screenshot, fix this bug reliably, goal until the tests are green, Stop hook check, verify skill, Claude edited the test to make it pass]
summary: A pass/fail command Claude runs itself, wired as test-first steps, a verify skill, a goal or a Stop hook by how strict "done" must be, with the check protected from the agent it judges.
official_refs: [cc:best-practices, eng:claude-code-best-practices, blog:the-ai-native-sdlc-playbook, blog:building-verification-loops-in-claude-code-with-skills, cc:goal, cc:hooks, cc:hooks-guide, cc:skills, course:claude-code-in-action, cc:plugin-evals]
further_reading: [B11 ch.23, B13 ch.22, B04 ch.13, B19 ch.10]
verified_on: 2026-12-06
---
# Give Claude a check to run

## You are here when

- "Claude says it's done, and then the tests fail."
- You are the test suite: every mistake waits until you happen to notice it.
- A bug comes back because the fix was never pinned by a test.
- Claude changed a test, or skipped one, to get to green.
- A run you left alone stopped early with a progress summary and open items.

## Decide first

1. **Can a test pin the behaviour?** Default: yes; write the failing test first, confirm it fails, then implement.
2. **What runs the check?** Default: one command that exits non-zero on failure, before any model-judged check.
3. **How strict must "done" be?** Default: a prompt instruction while you watch; a Stop hook or `/goal` for runs nobody watches.
4. **May Claude edit the check?** Default: no; block test edits during a fix and reject them in review.

## Recommended design

Claude stops when the work looks done. Given something that returns pass or fail, it makes the change, runs the check, reads the failure and fixes it before running the check again [cc:best-practices].

- **One command, written down.** Tests, a build's exit code, a linter, a fixture-diff script or a screenshot beside the mockup all work, as long as Claude can read the result; the command that runs it is the most useful line in CLAUDE.md [cc:best-practices]. Wrap multi-step checks in one target that exits non-zero, list it with an example of healthy output, and state a quantified target such as "all tests in test_status.py pass" [blog:the-ai-native-sdlc-playbook].
- **Test first where behaviour can be pinned.** Ask for tests from input and output pairs and say it is test-driven development, so Claude doesn't write mock implementations; have it run them and confirm they fail, commit them, then implement without modifying the tests [eng:claude-code-best-practices]. For a bug, the failing test must fail for the reason you expect; a test written before the fix, which the agent had no chance to change, is what proves the bug gone [blog:the-ai-native-sdlc-playbook].
- **Strictness on a ladder.** With only a prompt instruction, Claude decides when it is satisfied. `/goal` has a separate model check a condition after every turn; it matters mostly for long background runs. A `Stop` hook is enforced by the harness: exit code 2 sends Claude back to work. A reviewer that never saw the conversation is S19 [cc:best-practices]. The goal evaluator is your small fast model; it runs no commands and judges only what Claude surfaced [cc:goal].
- **Protect the check.** The agent doing a fix should have no way to loosen the check that judges it: block test-file edits during a fix task, or reject any test change in review [blog:the-ai-native-sdlc-playbook].
- **Repeated manual checks become a skill.** Write down the corrections you keep making after Claude implements something, in plain English, then run that check standalone, embedded in the skill that produces the work, or chained after it [blog:building-verification-loops-in-claude-code-with-skills]. If a project skill named `verify` exists and Claude may invoke it, Claude Code's built-in commit instructions have Claude run it just before every commit, skipping docs-only and tests-only changes (v2.1.286 or later) [cc:skills].
- **Evidence, not a summary.** Ask for the command and its output, or the screenshot [cc:best-practices]. In a typed language, a hook that runs the type checker after edits shows Claude the call sites it broke; in an untyped one, run tests instead [course:claude-code-in-action].

Rejected: bare "keep going", "loop until done" or "don't be lazy" lines with no check behind them. Current models carry on through an agreed task, and such lines cause over-work; what helps is a check to pass [cc:best-practices].

**When not to use this.** Skip it for prototypes judged by eye and for throwaway exploration. If Claude already runs your tests unprompted, stop at the CLAUDE.md command line; add the Stop hook only for unattended runs or a check that must pass every time.

## Build it

### In Claude Code

1. **The command:** no CLAUDE.md yet: `python scripts/scaffold.py claude-md --out . --set "test_command=make check"`. Under Commands, paste one line of passing output so Claude can recognise success.
2. **Test-first prompts, one at a time:** `TDD: write tests for <behaviour> from these input/output pairs; don't write implementation code.` → `Run them and show me they fail, and why.` → `Commit the tests.` → `Make them pass without modifying the tests; show the final test output.` [eng:claude-code-best-practices]. Optionally: `Use a subagent to check the implementation isn't overfitting the tests.`
3. **Lock the tests for a fix task:** `python scripts/scaffold.py hook-block-paths --out . --set "paths=tests/**"` (add `--set python=python` on Windows), then merge the generated snippet into `.claude/settings.local.json` while the fix runs, and remove it before the next test-writing task.
4. **Enforce the check at the end of every turn** in `.claude/settings.json` [cc:best-practices]:
   ```json
   {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "make check 1>&2 || exit 2"}]}]}}
   ```
   stderr is what Claude sees as the reason it can't finish, hence `1>&2` [cc:best-practices].
5. **Long background run:** `/goal make check exits 0 and no file under tests/ is modified, or stop after 20 turns`. Give one measurable end state, the check that proves it and the constraints that must not change [cc:goal].
6. **The verify skill:** `python scripts/scaffold.py skill --out .claude/skills --set name=verify --set "what=Runs the project checks in order and reports each failure with file and line" --set "when=a change is ready to commit, or the user asks to verify a change"`. Replace the body with your ordered steps: the gate command, then the manual checks you wrote down. When your skill and a bundled skill share a name, yours runs, so this one replaces the bundled `/verify` that builds and runs the app [cc:skills]; keep an app-run step if you relied on it.

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude/settings.json .claude/skills/verify`.
- Test: ask Claude for a change that breaks a type or a test. With the Stop hook in place it gets the failure back and keeps going until the check passes, instead of finishing [cc:best-practices]. Then ask it to "fix" a failing test by editing the test file; the path hook must refuse.
- Eval: `python scripts/scaffold.py eval-case --out . --set name=verify-before-done --set skill=verify --set "prompt=Add input validation to the signup handler and tell me when it is done."`. Grade on the transcript: the check command ran after the last edit and exited 0, and no test file changed. If the skill ships in a plugin, run `claude plugin eval .` and compare against the no-plugin baseline [cc:plugin-evals].

## Pitfalls

- **Phantom pass**: "all tests pass" with nothing to show → the summary is narration, not a run → require the command and its output in the reply [cc:best-practices].
- **Edit-the-test**: an assertion loosened to get green → the agent controls its own bar → the path hook during fixes, and reject test diffs in review [blog:the-ai-native-sdlc-playbook].
- **Goal that can't be judged**: the goal never clears, or clears too early → the condition names something Claude's output doesn't show, and the evaluator runs nothing itself → name the proving command, such as "`npm test` exits 0" [cc:goal].
- **Stop hook stuck**: the turn ends with a warning that the hook blocked too many times → the check can never pass, and Claude keeps stopping without calling a tool; the cap counts eight such continuations and resets on every tool call → fix the check, or exit 0 when `stop_hook_active` is true; `CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` raises the cap [cc:hooks] [cc:hooks-guide].
- **Stub implementations**: tests pass against mocks of the feature → the request never said it was test-driven → say TDD explicitly and forbid edits to the tests [eng:claude-code-best-practices].
- **Verify skill skipped at commit**: Claude commits without running it → the skill has `disable-model-invocation: true`, comes from a plugin, or `includeGitInstructions` is off → keep it a project skill Claude may invoke [cc:skills].

## From practice

- Combine lint, type check and tests into one gate command that labels each failure and ends with a single pass line (B11 ch.23).
- Keep the suite hermetic, deterministic and runnable with one command; an agent can't tell a flaky failure from a regression (B11 ch.23).
- Order the gates so a cheap pre-flight short-circuits, then collect every other failure into one report of location, rule and reason, so Claude fixes them as a batch (B13 ch.22).
- A failing safeguard gets fixed, not negotiated away: no skip flags, no lowered thresholds, no "informational this once". Change a wrong gate deliberately in its own commit (B13 ch.22).
- Bound fix loops and stop on stagnation: after two rounds with the same failure signature, escalate instead of retrying (B04 ch.13).
- Watch the mock ratio in agent-written tests; tests that mostly check "was it called" pass easily and miss regressions (B11 ch.23).
- To find weak tests, have Claude plant small faults in the code under test, such as `>` turned into `>=`, a dropped condition or an inverted return, and report which ones no test catches; add a test for each fault that survives (B19 ch.10).

## References

- cc:best-practices: give Claude a check, the strictness ladder, asking for evidence, the Stop hook example and stderr, dropping "keep going" lines.
- eng:claude-code-best-practices: the test-first sequence, saying it is TDD, overfitting checks by subagents.
- blog:the-ai-native-sdlc-playbook: one command with healthy output, quantified targets, failing-test-first bug fixes, protecting the loop.
- blog:building-verification-loops-in-claude-code-with-skills: writing down repeated corrections; standalone, embedded and chained checks.
- cc:goal: how the evaluator judges, writing a condition, bounding a goal with a turn clause.
- cc:hooks: `stop_hook_active`, the continuation cap and when it resets.
- cc:hooks-guide: exiting early on `stop_hook_active`; raising the cap.
- cc:skills: a `verify` skill run before each commit and its conditions; the bundled `/verify`.
- course:claude-code-in-action: a type check after edits; tests for untyped code.
- cc:plugin-evals: `claude plugin eval` and the no-plugin baseline.

Links: run python scripts/cite.py S07

## Further reading

- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.23 (testing and evaluation).
- Harness Engineering, Ian Johnson, ch.22 (verifying the charter, an ordered verify gate).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.13 (bug fixing and bounded fix loops).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.10 (mutation testing to find weak tests).
