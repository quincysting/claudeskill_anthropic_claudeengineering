---
id: S20
title: Give Claude memory across sessions
audience: claude-code
tags: [context, workflow, harness, subagents]
triggers: [Claude forgets everything between sessions, remember this for next time, auto memory, MEMORY.md, resume yesterday's session, --continue, handoff notes, progress file, Claude repeats the same mistake, /memory, persist context across sessions, subagent memory]
summary: The right store for each kind of knowledge: CLAUDE.md for rules you write, auto memory for what Claude learns, a progress file plus git for work in flight, and session resume when you need the same conversation back.
official_refs: [cc:memory, cc:sessions, cc:checkpointing, eng:effective-harnesses-for-long-running-agents, eng:components-of-agent-memory, cc:sub-agents]
further_reading: [B01 ch.14, B04 ch.7, B04 ch.10, B13 ch.16, B14 ch.6]
verified_on: 2026-12-06
---
# Give Claude memory across sessions

## You are here when

- "Claude forgets everything between sessions."
- You told Claude a fact yesterday and it asks again today.
- Claude repeats a mistake you corrected last week.
- A multi-day task restarts from zero each morning, or a fresh session declares unfinished work done.
- "Should I resume yesterday's session or start a new one?"

## Decide first

1. **Rule or learned fact?** Default: a rule you want followed goes in CLAUDE.md, which you write; a preference, correction or project fact Claude picks up goes in auto memory, which Claude writes.
2. **Is work in flight?** Default: a progress file and git commits in the repo, read at the start of every session.
3. **Do you need the same conversation?** Default: `claude --resume <name>` while the history still matters; otherwise a fresh session that reads the progress file.
4. **Personal or shared?** Default: shared rules in committed CLAUDE.md; personal ones in `CLAUDE.local.md` or `~/.claude/CLAUDE.md`. Auto memory is always personal and stays on your machine.

## Recommended design

Each session starts with an empty context window; only files carry knowledge from one to the next [cc:memory]. Pick the store by who writes it and how long it must last.

- **CLAUDE.md: rules you write.** It loads in every session. Add a line when Claude makes the same mistake twice or you type a correction you typed last session (S01, S02) [cc:memory].
- **Auto memory: what Claude learns.** It is on by default in local sessions. Claude saves notes of four types (`user`, `feedback`, `project`, `reference`) and skips what the code or CLAUDE.md already says [cc:memory]. Notes live per repository in `~/.claude/projects/<project>/memory/`, are shared across worktrees, stay on this machine and are excluded from transcript cleanup [cc:memory]. Only the first 200 lines or 25KB of the `MEMORY.md` index load at start; topic files are read when needed [cc:memory]. "Remember that…" goes to auto memory; "add this to CLAUDE.md" edits the instruction file [cc:memory].
- **Progress file plus git: work in flight.** In Anthropic's long-running setup, the first session writes an init script, a progress log (`claude-progress.txt`) and an initial commit; every later session reads the log and `git log`, runs a basic end-to-end check, takes one feature, then commits and updates the log [eng:effective-harnesses-for-long-running-agents]. A JSON feature list where agents may only flip a pass flag was overwritten less often than Markdown, and stopped early "done" claims [eng:effective-harnesses-for-long-running-agents].
- **Session resume: the same conversation.** Sessions are stored per project directory: `claude --continue` reopens the latest, `claude --resume <name>` a named one, and `claude -n` or `/rename` sets the name [cc:sessions]. Resume restores history, model and usually the permission mode, but not launch flags such as `--add-dir`, `--mcp-config` or `--allowedTools`; transcripts are deleted after 30 days unless you change `cleanupPeriodDays` [cc:sessions].
- **Checkpoints are not memory.** `/rewind` undoes Claude's own file edits within a session; it does not replace git [cc:checkpointing].
- **Subagents remember only if you ask.** The main conversation's auto memory is not loaded into subagents; a `memory:` field (`project` is the recommended scope) gives a custom subagent its own `MEMORY.md` [cc:memory] [cc:sub-agents].
- **Keep the injected layer small and correctable.** A memory note is a prediction and can be wrong, and a wrong note gets trusted in later sessions; injected memory also costs tokens every session [eng:components-of-agent-memory]. Tell Claude what memory is for instead of giving it fixed rules on what to save: a "record only failures" rule cut the gain stronger models got from memory [eng:components-of-agent-memory].

Rejected: one ever-growing session, or yesterday's transcript pasted in as a handoff. Neither is distilled, and Anthropic found that even compaction left the next window guessing at half-finished work [eng:effective-harnesses-for-long-running-agents].

**When not to use this.** A task that fits in a day needs only `/rename` and `--resume`; skip the progress file. Context inside one long session is S05. A long-running autonomous agent on the Agent SDK is S24; memory for an agent you build on the API is S26.

## Build it

### In Claude Code

1. See what is stored. `/memory` lists your CLAUDE.md files, opens the auto memory folder and has the on/off toggle (saved as `autoMemoryEnabled`) [cc:memory]. To turn it off for one project, set `"autoMemoryEnabled": false` in that project's settings. Delete or fix wrong notes: they are plain Markdown [cc:memory].
2. Route what you say. "Remember that integration tests need a local Redis" saves a fact for you; "add this to CLAUDE.md: integration tests need a local Redis" saves it for the team [cc:memory].
3. For work in flight, add to CLAUDE.md (scaffold one with `python scripts/scaffold.py claude-md --out .` if needed):
   ```markdown
   ## Multi-session work
   - At session start: read claude-progress.txt and `git log --oneline -20`, then run the test suite before changing anything.
   - Before stopping: commit with a descriptive message and update claude-progress.txt (done, in progress, next step, decisions).
   ```
   For a large build, add `feature_list.json` with one entry per feature and `"passes": false`, and tell Claude it may change only that field [eng:effective-harnesses-for-long-running-agents].
4. Name and resume: `claude -n auth-migration` today, `claude --resume auth-migration` tomorrow, repeating any `--add-dir` or `--mcp-config` you launched with [cc:sessions].
5. Personal notes across worktrees: a gitignored `CLAUDE.local.md` exists only in the worktree where you made it, so the docs suggest keeping the notes in a home-directory file and importing it with a line such as `@~/.claude/my-project-notes.md`; Claude Code asks once to approve an external import [cc:memory]. The docs do not say which file holds that line. In a committed CLAUDE.md it reaches every teammate, so agree the path with the team first; for notes that are yours alone, use `~/.claude/CLAUDE.md`, which loads in all your projects [cc:memory].
6. A reviewer that learns: `python scripts/scaffold.py subagent --out . --set name=reviewer --set "tools=Read, Grep, Glob"`, then add `memory: project` to its front matter and a line in its body telling it to record review preferences and corrections [cc:sub-agents].

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude/agents` (add `CLAUDE.local.md` to the list once it exists; a missing path stops the run).
- Test: tell Claude "remember that the staging database is read-only on Fridays" and watch for a "Saved … memories" line [cc:memory]. Start a new session and ask "Can I run a migration on staging this Friday?" Pass if it answers from memory; then find the note under `/memory`.
- Eval: on a multi-day task, count the questions a fresh session asks, or the turns it takes before its first useful edit, with and without `claude-progress.txt`. A good handoff drives both toward zero.

## Pitfalls

- **Index overflow**: facts past line 200 or 25KB of `MEMORY.md` never load → the index grew a paragraph per note → one line per entry, detail in topic files; Claude Code tells Claude to shorten it near the limit [cc:memory].
- **Stale note trusted**: Claude acts on a fact that stopped being true → a note was saved and never revisited → open `/memory`, fix or delete it; the `modified` timestamp shows its age [cc:memory] [eng:components-of-agent-memory].
- **Team rule in personal memory**: your Claude follows a rule your teammates' Claude does not → auto memory is machine-local and per user → move it to committed CLAUDE.md [cc:memory].
- **Resumed without its flags**: the resumed session cannot see a sibling directory or an MCP server → launch flags are not restored → pass them again [cc:sessions].
- **Same session in two terminals**: messages are missing when you resume later → both processes wrote one transcript → add `--fork-session` to each [cc:sessions].
- **Memory widened a read-only subagent**: a reviewer given `memory:` starts editing files → enabling memory adds Read, Write and Edit, and they work outside the memory folder → list unwanted tools in `disallowedTools` [cc:sub-agents].

## From practice

- Hand off with a command that writes current task, done, in progress, next steps and decisions; then `/clear` and open with "read the handoff and continue". After a crash, read the handoff and inspect the repo before restarting anything (B01 ch.14).
- Make the handoff a continuity pack: current state, decisions and constraints, open questions with the smallest next step, dead ends with reasons, pointers to evidence, and who owns it. It complements the task brief, which states the goal and how done is judged (B04 ch.7).
- Judge a handoff by the questions the next session must ask that it should have answered (B04 ch.7).
- Promote only lessons with lasting value across tasks into CLAUDE.md; a one-off decision stays in the task's own record (B04 ch.10).
- Name the tier before writing anything down and prune on a schedule; a memory that keeps everything hides the one fact that matters (B13 ch.16).
- Keep the index a map you search and leave, not a page of answers; an index that holds answers becomes a second copy that drifts (B14 ch.6).

## References

- cc:memory: fresh context per session, CLAUDE.md versus auto memory, note types, storage and scope, the 200-line or 25KB index load, `/memory` and `autoMemoryEnabled`, "remember" versus "add to CLAUDE.md", `modified` timestamps, CLAUDE.local.md and home imports, subagents not loading main memory.
- cc:sessions: sessions per directory, `--continue`, `--resume`, `-n` and `/rename`, what resume restores, flags to repeat, 30-day retention, `--fork-session`.
- cc:checkpointing: rewind as a session undo, not version control.
- eng:effective-harnesses-for-long-running-agents: initializer and coding sessions, progress log, init script, git history, JSON feature list, one feature per session.
- eng:components-of-agent-memory: notes as predictions, wrong notes persisting, a small injected layer, guidance over fixed saving rules.
- cc:sub-agents: the `memory` field, scopes, tools added when memory is on.

Links: run python scripts/cite.py S20

## Further reading

- 101 Claude Code Tips: A Battle-Tested Field Guide for Agentic Coding, Zenva Academy, ch.14 (the handoff command).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.7 and ch.10 (continuity packs; promoting decisions into project memory).
- Harness Engineering, Ian Johnson, ch.16 (memory tiers and hoarding).
- Build the Dreaming Loop: Obsidian + Claude Code, J Cook, ch.6 (keeping a memory index small).
