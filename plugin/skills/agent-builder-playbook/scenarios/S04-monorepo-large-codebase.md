---
id: S04
title: Set up a monorepo or large codebase
audience: claude-code
tags: [context, architecture, permissions, team]
triggers: [monorepo, large codebase, Claude reads too many files, nested CLAUDE.md, per-package instructions, claudeMdExcludes, generated code floods the context, vendored code, where should I start Claude, codebase map, millions of lines, other teams' CLAUDE.md]
summary: Root plus per-package CLAUDE.md files, Read deny rules for generated and vendored code, starting Claude in the package and a short codebase map, so Claude loads only the part of a big repo the task touches.
official_refs: [cc:large-codebases, cc:memory, blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start, cc:permissions, cc:best-practices, cc:sub-agents]
further_reading: [B11 ch.8, B13 ch.16, B04 ch.19, B19 ch.9, B19 ch.10]
verified_on: 2026-12-06
---
# Set up a monorepo or large codebase

## You are here when

- "Set up Claude Code for our monorepo", or for a single tree with millions of lines.
- The root CLAUDE.md covers every package and keeps growing, or is too generic to help anyone.
- Claude greps the whole tree, opens generated clients and vendored SDKs, and runs the full suite for a one-service change.
- Other teams' CLAUDE.md files turn up in your sessions.
- Nobody is sure whether to start Claude at the root or in a package.

## Decide first

1. **Where do developers start Claude?** Default: in the package or subsystem directory, so that its CLAUDE.md and those of its ancestors load while sibling packages stay out; at the root only for cross-package work.
2. **Who owns conventions?** Default: the package team, in a per-directory CLAUDE.md versioned with its code; one convention across scattered paths goes in a path-scoped rule at the root (S02).
3. **Is generated or vendored code checked in?** Default: `Read` deny rules in the committed `.claude/settings.json`. Paths in `.gitignore` are already left out of searches.
4. **Do other teams' files load into your sessions?** Default: `claudeMdExcludes` in your own `.claude/settings.local.json`; organisation-wide text in a managed CLAUDE.md, which no one can exclude.

## Recommended design

Claude Code navigates the live tree with search and file reads, without an index, which works when it has enough starting context to know where to look [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start]. Give it that context in layers and remove the noise.

- **Layer instructions by directory.** The root CLAUDE.md holds rules for every package (commit format, run scripts from the package directory); each package or subsystem gets a CLAUDE.md for its own stack, kept by its owner [cc:large-codebases]. Ancestors' files load at launch; a subdirectory's file loads the first time Claude reads or edits a file there [cc:memory]. Keep the root to pointers and critical gotchas [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start].
- **Start where the work is.** The launch directory decides which files Claude may touch, which CLAUDE.md files load at start, and which project settings apply; `.claude/settings.json` is not inherited from parent directories [cc:large-codebases].
- **Test and lint per package.** Each package file names the commands for that package, so a one-service change does not run every suite and fill the context with unrelated output [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start].
- **Block reads of noise.** For committed build output, generated code and vendored dependencies, add `Read` deny rules that end in `/**/*`, which still let Claude list or enter the directory [cc:large-codebases]. They cover the file tools, recognised commands such as `cat`, and best-effort Grep and Glob results; `grep -r` or `find` in Bash still sees the files [cc:large-codebases].
- **Exclude other teams' instructions.** `claudeMdExcludes` takes globs matched against absolute paths (start them with `**/`), merges across scopes, and cannot skip a managed CLAUDE.md. The list is static, so switch focus by starting in another package, not by editing it [cc:large-codebases].
- **Map first, then symbols.** When the directory names do not explain the layout, a short map at the root, one line per top-level folder, gives Claude a table of contents; nested files carry the next level [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start]. This is the one exception to leaving layouts out of CLAUDE.md (S01); skip it where the folder names already say what lives there [cc:best-practices]. A code intelligence plugin lets Claude jump to definitions and references through the language server instead of reading candidate files [cc:large-codebases].
- **Exploration stays out of the main thread.** Send broad searches to the built-in Explore subagent [cc:best-practices]. It skips CLAUDE.md, so state in the request any rule it must respect [cc:sub-agents].
- **When per-directory files drift**, move conventions to on-demand mechanisms: per-package skills, a plugin a platform team owns, or an MCP tool over a code-search index you already run [cc:large-codebases].

Rejected: one large root CLAUDE.md, which every session pays for in every package, and an embedding index of the code, which lags active development and returns renamed or deleted symbols with no warning [cc:large-codebases] [blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start].

**When not to use this.** If a session started at the root already finds the right files, one CLAUDE.md is enough (S01). Distributing the setup to many teams is S15; a change across many packages is S18; parallel sessions and worktrees are S11.

## Build it

### In Claude Code

1. Root file: `python scripts/scaffold.py claude-md --out . --set "project=Acme monorepo"`, then keep only cross-package rules and, if the layout is unclear, a one-line-per-folder map.
2. One file per package: `python scripts/scaffold.py claude-md --out packages/api --set "project=packages/api" --set "build_command=npm run build" --set "test_command=npm test -- src/__tests__/routes/users.test.ts"`. Add the package's gotchas, for example "copy `.env.example` to `.env` before running tests".
3. Deny noisy reads in the committed `.claude/settings.json` at the root, and again in each package's `.claude/settings.json` if people start there:
   ```json
   {"permissions": {"deny": ["Read(./**/dist/**/*)", "Read(./**/vendor/**/*)", "Read(./**/*.generated.*)"]}}
   ```
   Relative patterns anchor at the session's working directory; in a personal file used from several directories, write `//`-absolute paths [cc:large-codebases] [cc:permissions].
4. Skip packages you never touch, in `.claude/settings.local.json` at the root: `{"claudeMdExcludes": ["**/packages/web/**"]}` [cc:large-codebases].
5. Code intelligence: in a session, `/plugin install typescript-lsp@claude-plugins-official` (or your language's plugin); each machine needs the language server binary, and `enabledPlugins` in project settings turns it on for the team, though each person still installs it [cc:large-codebases].
6. Procedures for one package go in `packages/<name>/.claude/skills/` (S09); keep their descriptions short and led by the words a request would contain [cc:large-codebases].

## Verify

- Lint: `python scripts/check.py CLAUDE.md packages .claude` (every CLAUDE.md under `packages/` for length and broken imports, plus settings files).
- Test: `cd packages/api`, start `claude`, run `/context all`. Pass if Memory files shows the root and `packages/api` CLAUDE.md and not `packages/web` [cc:large-codebases]. Ask Claude to open a file under `dist/` with the Read tool; the call must be blocked. Ask it to run the tests for one route file; it should use the package command.
- Eval: pick three typical tasks per package and run each twice, started from the package and from the root. Compare the `/context` total at the end and whether Claude ran the package's own test command; keep the start location that wins as the team habit.

## Pitfalls

- **Settings not inherited**: deny rules committed at the root do nothing when people start in a package → each session reads `.claude/settings.json` from its start directory → copy the rules into each package's settings, and keep a copy at the root for worktree sessions [cc:large-codebases].
- **Deny rule anchored in the wrong place**: `Read(./**/vendor/**/*)` in a personal file misses after starting in a subdirectory → `./` patterns anchor at the working directory → use `//`-absolute paths [cc:large-codebases].
- **Package rules seem missing**: started at the root, Claude ignores the package conventions at first → nested files load on demand → start in the package, or have Claude read a file there first [cc:memory].
- **End of a nested file ignored**: rules late in a long package CLAUDE.md are skipped → on-demand files are cut at 40,000 characters on a 200K window and 150,000 on later 1M models → split it into rule files [cc:memory].
- **Sibling access without its instructions**: Claude edits `packages/shared` but ignores its CLAUDE.md → `additionalDirectories` never loads CLAUDE.md or skills; `--add-dir` loads skills, and CLAUDE.md only with `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1` → pick the mechanism by what must load [cc:large-codebases].
- **Skill list too long**: from the root, skills from every touched package pile up and some lose their descriptions → start in the package; move shared skills to the root or a plugin [cc:large-codebases].

## From practice

- For every line, ask whether it applies to every session, one subsystem or only now and then, and place it at the root, in that subsystem's file, or in an on-demand file accordingly (B11 ch.8).
- A file map that lists directory purposes, generated do-not-edit paths and where tests live lets Claude look things up instead of exploring; the author cites navigation as the largest failure class in a study of agent runs (B11 ch.8).
- Ask for locations first: have Claude search and return paths and line numbers only, then read just the range it needs (B13 ch.16).
- Keep root instructions short and push module rules down, but never switch instruction files off to save tokens; they carry the verify commands and hard constraints (B04 ch.19).
- Before changing a shared package, have Claude list what it exports and which packages import it, then add a rule to that package's CLAUDE.md naming the consumer tests that must still pass after an edit there (B19 ch.9).
- Before a feature that spans modules, send parallel subagents through each top-level source folder to report its exported functions and reusable utilities, so Claude reuses them instead of writing near copies; then do the change one module per session (B19 ch.10).

## References

- cc:large-codebases: start directory, per-directory CLAUDE.md versus path rules, `claudeMdExcludes`, `Read` deny patterns and anchoring, code intelligence, `--add-dir` versus `additionalDirectories`, per-package skills, centralising when layering stops scaling.
- cc:memory: load order of ancestor and subdirectory files, on-demand size limits.
- blog:how-claude-code-works-in-large-codebases-best-practices-and-where-to-start: agentic search versus indexes, lean layered files, per-subdirectory commands, codebase maps.
- cc:permissions: `//`, `~/`, `/` and `./` path anchors in Read rules.
- cc:best-practices: broad searches delegated to the Explore subagent; layouts left out of CLAUDE.md by default.
- cc:sub-agents: Explore skips CLAUDE.md.

Links: run python scripts/cite.py S04

## Further reading

- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.8 (layered instruction files and file maps).
- Harness Engineering, Ian Johnson, ch.16 (memory and the token budget).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.19 (building codebases for agents).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.9 and ch.10 (shared package impact in a monorepo; mapping a large codebase to avoid duplication).
