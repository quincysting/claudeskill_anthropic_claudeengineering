---
id: S11
title: Run work in parallel
audience: claude-code
tags: [workflow, subagents, cost]
triggers: [run several Claude sessions at once, parallel agents, git worktrees with Claude, agent teams, dynamic workflows, ultracode, fan out over many files, subagents in parallel, two Claudes editing the same files, /batch, claude -w, speed this up with more agents]
summary: The parallel mechanism (worktree sessions, subagents, agent teams, dynamic workflows or /batch) chosen by who coordinates, whether workers talk and whether they touch the same files, with isolation set up and the integration step decided before anything spawns.
official_refs: [cc:agents, cc:worktrees, cc:sub-agents, cc:agent-teams, cc:workflows, cc:best-practices, cc:costs, blog:a-harness-for-every-task-dynamic-workflows-in-claude-code, blog:the-ai-native-sdlc-playbook]
further_reading: [B04 ch.16, B04 ch.17, B11 ch.16, B11 ch.18, B13 ch.34, B19 ch.12]
verified_on: 2026-12-06
---
# Run work in parallel

## You are here when

- "Can I have one Claude on the feature and another on the bug at the same time?"
- Two sessions edited the same checkout and overwrote each other.
- A job covers hundreds of files, or every finding needs a second opinion, and one conversation can't hold it.
- Claude in one long session stopped after part of a big review and called it done.
- You added agents and the work got slower or more expensive, not faster.

## Decide first

1. **Are the pieces independent?** Default: if one needs another's result (endpoint before its consumer), run them in sequence in one session.
2. **Do they touch the same files?** Default: one worktree per writer; agent teams get disjoint file sets instead.
3. **Who coordinates, and must workers talk?** Default: you run worktree sessions, or Claude delegates to subagents that report back. Use agent teams only when workers must challenge each other.
4. **How many units?** Default: a handful means subagents or two or three sessions; dozens to hundreds, or findings that must be cross-checked, mean a dynamic workflow; one mechanical change across 5 to 30 units means `/batch`.
5. **How do results come back together?** Default: decide the merge order and the final whole-system check before spawning anything.

## Recommended design

Choose by three questions: who coordinates, whether the workers need to talk, and whether they edit the same files [cc:agents].

| Situation | Mechanism | What to know |
| :- | :- | :- |
| You run a few independent tasks | `claude -w <name>` per task | Own checkout and branch under `.claude/worktrees/` [cc:worktrees]. Start with two or three sessions and add more only while your review keeps up; tasks that share files run in one session, one after another [blog:the-ai-native-sdlc-playbook] |
| Claude delegates side tasks | Subagents | Results return to the caller [cc:agents]; at least 20 can run at once by default [cc:sub-agents]; `isolation: worktree` gives each editing subagent its own checkout [cc:worktrees] |
| Workers must debate | Agent teams | Experimental, off by default; 3-5 teammates with 5-6 tasks each [cc:agent-teams]; teammates are not isolated in worktrees, so partition files [cc:agents]; with teammates in plan mode, expect roughly seven times a normal session's tokens [cc:costs] |
| Too big for one conversation, or results need cross-checking | Dynamic workflow | A script holds the loop, branching and intermediate results; dozens to hundreds of agents; resumable in the same session; agents can adversarially review each other's findings [cc:workflows] |
| One mechanical change across many files | `/batch` | Breaks the change into 5 to 30 units and waits for your approval of that plan; then every unit runs in its own worktree and ends in a PR or a report [cc:best-practices] |

Separate contexts also help for a reason other than speed. In one long context Claude is prone to stop after partial progress, to prefer its own findings when judging them, and to lose constraints across compactions [blog:a-harness-for-every-task-dynamic-workflows-in-claude-code].

Worktree isolation has limits. A worktree is a fresh checkout: gitignored files such as `.env` are absent and dependencies aren't installed [cc:best-practices]. Worktrees share the repository's `.git`, project-scope plugins, and, except on Windows and a few other setups, "don't ask again" approvals, which are saved to the main checkout's `.claude/settings.local.json` [cc:worktrees].

Rejected: delegating to more agents for a better answer. A subagent runs the same model or a smaller one and can be slower, since it first rebuilds context; extra agents give you parallelism or a fresh reviewer and do not make the result smarter [cc:best-practices].

**When not to use this.** Skip parallelism for small tasks, dependent tasks, and exploration whose direction is still unclear. For one side task, stop at one extra `claude -w` session. Agent teams fit research, review and competing-hypothesis debugging; for sequential work or same-file edits, a single session or subagents do better [cc:agent-teams].

## Build it

### In Claude Code

1. **Prepare the repo once:** add `.claude/worktrees/` to `.gitignore` [cc:worktrees]. List small gitignored files every checkout needs in `.worktreeinclude` (`.gitignore` syntax), use `worktree.symlinkDirectories` for large directories, and put the install command in CLAUDE.md [cc:best-practices].
2. **Your own sessions:** `claude -w feature-auth` in one terminal, `claude -w fix-rate-limit` in another [cc:worktrees]. `claude agents` gives one screen for background sessions (research preview) [cc:agents].
3. **Editing subagents:** `python scripts/scaffold.py subagent --out . --set name=refactorer --set "description=Applies one mechanical refactor to the files it is given, runs their tests and reports the result. Use for independent per-module edits." --set "tools=Read, Edit, Grep, Glob, Bash"`, then add `isolation: worktree` to its frontmatter [cc:worktrees]. Subagent worktrees branch from the default branch; set `worktree.baseRef` to `"head"` when they must start from your unpushed work [cc:worktrees].
4. **Agent team:** set `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS` to `1` in settings `env` or your shell, then name the roles and the file set each teammate owns in the prompt. A `TaskCompleted` hook that exits 2 blocks a task from completing until your check passes [cc:agent-teams].
5. **Dynamic workflow:** ask Claude to `use a workflow to <task>`, or include the keyword `ultracode` in the prompt. Try it on one directory first, watch per-agent tokens in `/workflows`, and save a run you will repeat with `s` from that view [cc:workflows].
6. **Integrate:** merge branches in the order you decided, run the full check (S07) on the combined result, then open the PR (S19). Remove `claude -p --worktree` checkouts yourself with `git worktree remove` [cc:best-practices].

## Verify

- Lint: `python scripts/check.py .claude/agents/refactorer.md .claude/settings.json`.
- Test: start two worktree sessions and give both an edit to the same file. Pass if each change lands on its own branch, `git worktree list` shows one branch per worktree, and the main checkout is untouched until you merge.
- Eval: run one real ten-file job serially and with your parallel setup. Compare wall time, tokens per subagent type in `/usage` [cc:best-practices], and the number of fixes needed at integration. Keep the parallel setup only if it wins on time without losing on fixes.

## Pitfalls

- **Two writers, one checkout**: overwritten edits and failures nobody can reproduce → sessions share the working tree → a worktree per writer [cc:worktrees].
- **Teammates overwrite each other**: one teammate's edit vanishes → agent teams don't isolate files → give each teammate a different set of files [cc:agent-teams].
- **Lead does the work itself**: the lead implements tasks instead of waiting for teammates → tell it to wait for its teammates to finish [cc:agent-teams].
- **Hook checks the wrong tree**: a hook that builds paths from the project directory checks the main checkout → `${CLAUDE_PROJECT_DIR}` stays at the project root after Claude enters a worktree → read `cwd` from the hook input [cc:worktrees].
- **Lost local files**: `.env` edits are gone after a worktree exits → gitignored files don't count as work at cleanup → copy them out first [cc:worktrees].
- **Workflow bill**: one run uses far more tokens than expected → a fan-out spawns many agents; the `Large workflow` warning only appears past 25 agents or 1.5 million projected tokens, and never with ultracode on → run a small slice first, or set `workflowSizeGuideline` to `small` [cc:workflows].

## From practice

- Worktrees isolate files, not runtime: give each workspace its own port, database or schema, cache namespace and container names, and confirm a run hit its own instance before you trust its test results (B04 ch.16).
- Agree the shared interface and its tests first, then build the pieces in parallel and merge them often, in small batches (B04 ch.17).
- Start with a few concurrent workers and raise the count; don't parallelise work that is already fast, shares a mutable resource, or exceeds your rate limits (B11 ch.16).
- Have each worker write its own output and let the parent merge; shared counters, lists or files race (B11 ch.18).
- Fan out readers widely, but keep one writer per set of files (B13 ch.34).
- When you ask for a workflow, ask for per-item stages so each item moves on as soon as its own step ends, and keep a wait-for-all step only where every result is needed together, such as a final dedup; a barrier leaves fast agents idle until the slowest one finishes (B19 ch.12).

## References

- cc:agents: the three questions; what each approach is for; agent view; agent teams not isolated in worktrees.
- cc:worktrees: `--worktree`, `.gitignore` entry, `isolation: worktree`, `worktree.baseRef`, shared state, hook paths, cleanup and lost gitignored files.
- cc:sub-agents: the concurrent subagent limit.
- cc:agent-teams: when teams fit, enabling them, team and task size, file partitioning, `TaskCompleted`, a lead that starts coding.
- cc:workflows: who holds the plan, scale, keywords, `/workflows`, saving, cost warning, size guideline.
- cc:best-practices: `.worktreeinclude`, `symlinkDirectories`, `/batch`, subagent costs, cleaning up `-p` worktrees, `/usage`.
- cc:costs: agent team token cost in plan mode.
- blog:a-harness-for-every-task-dynamic-workflows-in-claude-code: the three failure modes of one long context.
- blog:the-ai-native-sdlc-playbook: two or three sessions, add while review keeps up; shared-file tasks in one session.

Links: run python scripts/cite.py S11

## Further reading

- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.16 (runtime isolation for parallel runs) and ch.17 (interfaces before parallel implementation).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.16 (when not to parallelise) and ch.18 (multi-agent orchestration).
- Harness Engineering, Ian Johnson, ch.34 (one writer, many readers).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.12 (pipeline versus barrier in dynamic workflows).
