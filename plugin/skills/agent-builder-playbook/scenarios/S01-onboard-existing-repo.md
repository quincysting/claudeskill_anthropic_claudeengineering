---
id: S01
title: Onboard Claude Code to an existing repository
audience: claude-code
tags: [context, team, permissions, commands]
triggers: [set up Claude Code in our repo, /init, write a CLAUDE.md, what goes in CLAUDE.md, Claude doesn't know how to build or test, onboard Claude like a new developer, starter config for Claude Code, our CLAUDE.md is too long, we already have AGENTS.md, CLAUDE.local.md]
summary: A short CLAUDE.md that holds only what the repo cannot tell Claude, a committed permissions baseline and the exact build and test commands, so the first real task in an unfamiliar repo starts with the right context.
official_refs: [cc:best-practices, cc:memory, cc:settings, cc:permissions, cc:claude-directory, blog:using-claude-md-files, cc:debug-your-config]
further_reading: [B11 ch.8, B01 ch.2, B13 ch.7, B19 ch.9]
verified_on: 2026-12-06
---
# Onboard Claude Code to an existing repository

## You are here when

- "Set up Claude Code in our repo. Should I just run /init?"
- Claude works out how to run the tests again in every session, or runs the whole suite when one file would do.
- The generated CLAUDE.md lists every folder and dependency and runs to hundreds of lines.
- The repo already has an AGENTS.md, Cursor rules or Copilot instructions for other tools.
- Every teammate's Claude asks permission for the same test command.

## Decide first

1. **Does another tool's instruction file exist (AGENTS.md, `.cursorrules`, Copilot rules)?** Default: keep one canonical file. Claude Code reads a lone AGENTS.md directly; once a CLAUDE.md exists, put `@AGENTS.md` at its top and Claude-only lines below.
2. **What are the exact build, test, lint and single-test commands?** Default: write them verbatim, quiet flags included. Leave out anything package files already show.
3. **Shared or personal?** Default: CLAUDE.md and `.claude/settings.json` committed; your sandbox URLs and habits in a gitignored `CLAUDE.local.md` and `.claude/settings.local.json`.
4. **Are there files Claude must never read or edit?** Default: deny reads of secret files now. A path that must never be edited gets a hook (S08).

## Recommended design

Current models read a repo's layout, test framework and conventions well, so CLAUDE.md is worth its tokens only for what reading would not reveal, or for what Claude would otherwise rediscover each session [cc:best-practices]. Test each candidate line with two questions: could Claude find this in the code, and would it actually go and look? If both answers are yes, delete the line [cc:best-practices].

- **What goes in.** The exact commands Claude uses to check its own work, down to running one test file; spots where the code gives a wrong impression, such as a live legacy directory whose pattern new code must not copy; decisions made outside the repo; anything you have corrected twice [cc:best-practices]. Phrase each line so it can be checked ("Run `npm test` before committing", not "test your changes") [cc:memory].
- **What stays out.** Architecture overviews and file layouts, which the docs class as advice current models no longer need [cc:best-practices]. Multi-step procedures go in a skill (S09); rules for one part of the tree go in a path-scoped rule (S02, S04).
- **Draft with /init, then mostly delete.** `/init` writes a starting file from the codebase, or suggests improvements when a CLAUDE.md already exists. With `CLAUDE_CODE_NEW_INIT=1` it runs an interactive flow that can also propose skills and hooks, and shows a proposal before writing [cc:memory]. Treat the output as a draft: check it, add the workflow facts it could not infer, cut generic advice, commit it [blog:using-claude-md-files]. Stay under 200 lines; longer files cost context and lower adherence [cc:memory].
- **One instruction file for every tool.** By default Claude reads AGENTS.md only when no CLAUDE.md or CLAUDE.local.md sits in the working directory or above it [cc:memory]. An `@AGENTS.md` import inside CLAUDE.md keeps a single source for every tool; on clones used from Windows prefer the import to a symlink, which Git may check out as a one-line text file [cc:memory].
- **A permissions baseline in committed settings.** `.claude/settings.json` holds team permissions and hooks; `.claude/settings.local.json` holds personal overrides [cc:settings] [cc:claude-directory]. Committed deny rules apply at once; committed allow rules wait until each person accepts the folder's trust dialog [cc:best-practices]. A Bash rule without `*` matches only that exact command [cc:permissions].
- **Personal stays personal.** `CLAUDE.local.md` loads after CLAUDE.md at the same level, but a gitignored copy lives in one worktree only; for notes you want in every worktree, import a file kept in your home directory [cc:memory].

Rejected: a long "complete" CLAUDE.md, or the `/init` output committed unreviewed. Both repeat what Claude reads anyway and bury the lines that matter [cc:best-practices] [cc:memory].

**When not to use this.** In a small repo where a fresh session already builds and tests correctly, skip the file until Claude makes the same mistake twice [cc:memory]. CLAUDE.md is guidance; for anything that must always hold, see S02 and S08. A monorepo starts at S04; a domain glossary is S03.

## Build it

### In Claude Code

1. Draft. At the repo root run `claude`, then `/init`, and read the result. Without `/init`: `python scripts/scaffold.py claude-md --out . --set "project=Billing service" --set "build_command=pnpm build" --set "test_command=pnpm test -- src/utils/date.test.ts"`.
2. Cut. Apply the two questions to every line; delete layout, dependency lists and generic advice. Keep the commands block first. Keep a short reason beside a rule when it changes how Claude applies it; put maintainer-only notes (history, owner) in block HTML comments, which are stripped before injection, so Claude pays nothing for them [cc:memory]. Then run `/doctor`, which proposes trims of content Claude can derive, and `/doctor prompt-audit` (v2.1.283+), which flags stale, dead or contradicting instructions [cc:memory].
3. Bridge other tools. If AGENTS.md exists, make CLAUDE.md:
   ```markdown
   @AGENTS.md

   ## Claude Code
   - Single test file: pnpm test -- src/utils/date.test.ts
   ```
   `/init` also folds in `.cursor/rules/`, `.cursorrules` and `.github/copilot-instructions.md` [cc:memory].
4. Permissions. `python scripts/scaffold.py permissions --out . --set "test_command=pnpm test *"`, then merge `.claude/settings.permissions.snippet.json` into `.claude/settings.json` and add a `Read` deny rule for every other secret location. Deny rules stop Claude's file tools and recognised commands such as `cat .env`, not a script that opens the file; for secrets also turn on the sandbox (S13) [cc:best-practices].
5. Personal file. Create `CLAUDE.local.md` for your own notes and add it to `.gitignore` [cc:memory].
6. Commit CLAUDE.md and `.claude/settings.json`, and review later edits to them in pull requests like code.

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude` (warns past 200 lines or on an `@import` that does not resolve; errors on a malformed permission rule).
- Test: in a fresh session run `/context all` and confirm CLAUDE.md, or AGENTS.md, is listed under Memory files [cc:memory] [cc:debug-your-config]. Ask "Run only the tests for src/utils/date.ts." Pass if Claude uses the single-file command from CLAUDE.md without searching for it and without a permission prompt. Then ask it to open `.env` with the Read tool; Claude Code must block the call [cc:best-practices].
- Eval: keep five first tasks a new developer would get. Before and after each CLAUDE.md change, run each with `claude -p "<task>" --output-format json` and compare the result and cost. Do not add `--bare`: it skips CLAUDE.md [cc:best-practices].

## Pitfalls

- **Unreviewed /init output**: a 250-line file and rules that get missed → generated content kept as written → cut to non-derivable lines, then `/doctor` [cc:memory] [cc:best-practices].
- **Old template habits**: CLAUDE.md opens with a directory tree and a dependency list → copied from older guides → delete; Claude reads the repo itself [cc:best-practices].
- **AGENTS.md went silent**: Claude stops knowing what AGENTS.md says → someone added a CLAUDE.md or CLAUDE.local.md on the path → import `@AGENTS.md`, or set **Project instructions** to `claude-md-and-agents-md` in `/config` [cc:memory].
- **"Read AGENTS.md" in prose**: the content is followed only sometimes → Claude sees the file only if it decides to open it → replace the sentence with an `@AGENTS.md` import [cc:memory].
- **Allow rule that never fires**: teammates are still prompted for the test command → the committed allow rule waits for their trust dialog, or the rule has no `*` and the command has arguments → accept trust; widen the rule with `*` [cc:best-practices] [cc:permissions].
- **Emphasis instead of enforcement**: "NEVER edit generated/" in capitals is still missed now and then → CLAUDE.md is advice Claude may judge inapplicable → a hook or deny rule (S02, S08) [cc:best-practices].

## From practice

- Admit a line only if it passes four tests: it answers a failure you have seen, the code does not reveal it, it matters for most tasks in that directory, and it would change what Claude does on a concrete task (B11 ch.8).
- Prune in one sitting: delete structure, generic advice, framework conventions the model knows and anything duplicated in the README; move subdirectory-only lines down and one-workflow lines into a skill (B11 ch.8).
- To test a doubtful line, remove it for a while and rerun a few representative tasks; if nothing changes, it was dead weight (B11 ch.8).
- Add a short environment table (OS, shell, runtime versions, tools that are not installed) so Claude stops probing for what is absent (B01 ch.2).
- Add a line on the second occurrence of a mistake, not the first; ask Claude to draft it at the end of the correction and edit the wording before saving (B01 ch.2).
- Check each prescriptive line against the code by finding one file that demonstrates it. A line with no example is aspirational, and Claude will follow the code instead (B13 ch.7).
- Before committing the `/init` draft, have Claude run every build, test and lint command it lists and fix the ones that fail. Then add what the draft cannot see in package files: Docker services, external services and required environment variables (B19 ch.9).

## References

- cc:best-practices: the two-question test, what belongs in CLAUDE.md, layouts as outdated advice, deny and allow behaviour with trust, `--bare` skipping CLAUDE.md, the `.env` check.
- cc:memory: scopes, `/init` and `CLAUDE_CODE_NEW_INIT`, 200-line target, specific wording, HTML comments stripped, `/doctor` and prompt audit, AGENTS.md rules and import, CLAUDE.local.md and worktrees, `/context all`.
- cc:settings: user, shared project, project-local and managed settings files.
- cc:permissions: exact versus `*` matching in Bash rules.
- cc:claude-directory: which file holds which kind of change.
- blog:using-claude-md-files: `/init` output as a starting point to review, extend and commit.
- cc:debug-your-config: `/context` as the first check of what loaded.

Links: run python scripts/cite.py S01

## Further reading

- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.8 (instruction files: inclusion tests and pruning).
- 101 Claude Code Tips: A Battle-Tested Field Guide for Agentic Coding, Zenva Academy, ch.2 (CLAUDE.md and the memory hierarchy).
- Harness Engineering, Ian Johnson, ch.7 (the repository as the signal the agent imitates).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.9 (checking /init output in an existing repository).
