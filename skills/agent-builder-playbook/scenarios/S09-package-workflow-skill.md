---
id: S09
title: Package a repeatable workflow as a skill, and test its triggering
audience: claude-code
tags: [skills, commands, evals, context]
triggers: [create a skill, turn this into a skill, I keep pasting the same checklist, SKILL.md, my skill never triggers, my skill triggers too often, custom slash command, .claude/commands, test a skill, write a skill description, disable-model-invocation, skill evals]
summary: A SKILL.md whose third-person description names the task and the words users type, a short body that routes to one-level references and runs bundled scripts, and a with-and-without test of prompts that should and should not trigger it.
official_refs: [cc:features-overview, cc:skills, api:agents-and-tools/agent-skills/best-practices, api:agents-and-tools/agent-skills/overview, cc:plugin-evals, cc:debug-your-config]
further_reading: [B08 ch.4, B17 ch.3, B13 ch.20]
verified_on: 2026-12-06
---
# Package a repeatable workflow as a skill, and test its triggering

## You are here when

- "I paste the same review checklist into chat every week."
- A `.claude/commands/` file has grown into a multi-step procedure with reference material.
- The skill shows in `/skills`, yet Claude uses it only when you type its name.
- The skill fires on requests that merely mention its topic.
- A 30-line procedure sits in CLAUDE.md and loads into every session.

## Decide first

1. **Have you done it by hand?** Default: capture a workflow you have run and corrected a few times, not one you expect to need.
2. **Does it have side effects (deploy, send, spend)?** Default: `disable-model-invocation: true`, so it runs only when you type `/name`.
3. **Are some steps deterministic?** Default: a script in the skill folder that Claude runs, not code it rewrites each time.
4. **Who uses it?** Default: commit `.claude/skills/<name>/`; for several repos, ship it in a plugin (S15).
5. **Is it needed on claude.ai or the API too?** Default: keep frontmatter to `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools`.

## Recommended design

CLAUDE.md loads in full every session, while a skill puts only its description in context and loads the body when it is used. A playbook you paste for the third time belongs in a skill [cc:features-overview]. Custom commands are merged into skills: `.claude/commands/x.md` still works, but a skill folder can hold supporting files and wins a name clash [cc:skills].

- **The description is the trigger.** Claude sees names and descriptions on every request and matches the task against them; vague or overlapping descriptions load the wrong skill or none [cc:features-overview]. Write it in third person, say what the skill does and when to use it, and include the terms users actually type [api:agents-and-tools/agent-skills/best-practices]. Trigger phrases in the body do nothing, because the body loads only after the skill is chosen [api:agents-and-tools/agent-skills/overview].
- **Front-load and size it.** `description` plus `when_to_use` is cut at 1,536 characters in the listing, and when the listing passes its budget (1% of the context window) the least-used skills lose their descriptions [cc:skills]. Stay under 1,024 characters so the same file uploads to claude.ai and the Skills API [api:agents-and-tools/agent-skills/overview].
- **A short body that routes.** Keep SKILL.md under 500 lines and state what to do; once loaded it stays in context every turn [cc:skills]. Link each detail file directly from SKILL.md, one level deep [api:agents-and-tools/agent-skills/best-practices]. After compaction only the first 5,000 tokens of an invoked skill come back and the file is not re-read, so put the rules that matter first and word guidance as standing instructions [cc:skills].
- **Scripts for the fixed parts.** A bundled script is more reliable than generated code and costs tokens only for its output; say plainly whether Claude should run it or read it [api:agents-and-tools/agent-skills/best-practices]. `${CLAUDE_SKILL_DIR}` in the body and in an `allowed-tools` Bash rule lets the script run without a prompt [cc:skills].
- **Control who invokes it.** `disable-model-invocation: true` keeps the description out of context and blocks Claude from running it unless your message names `/name`; `user-invocable: false` hides background knowledge from the menu [cc:skills]. `allowed-tools` pre-approves tools; it does not restrict them, `disallowed-tools` does [cc:skills].
- **Evaluate triggering and output separately.** Run realistic prompts in fresh sessions with the skill on and off, because leftover authoring context hides gaps [cc:skills]. Write at least three evaluations [api:agents-and-tools/agent-skills/best-practices]. For a plugin skill, `claude plugin eval` scores each case with and without the plugin; a `tool_used` grader with `min: 0` and `max: 0` asserts the skill did not fire [cc:plugin-evals].

Rejected: a longer CLAUDE.md section. It costs tokens in every session and cannot be invoked by name [cc:features-overview].

**When not to use this.** A rule that must hold every time goes in a hook, because Claude applies a skill with judgment (S08). One fact Claude needs in every session is a CLAUDE.md line (S02). Work that floods the context belongs in a subagent; S10 compares the options.

## Build it

### In Claude Code

1. Scaffold: `python scripts/scaffold.py skill --out .claude/skills --set name=release-notes --set "what=Drafts release notes from pull requests merged since the last tag" --set "when=the user asks for release notes, a changelog entry or what shipped since a version"`. It writes `SKILL.md` and `references/details.md`.
2. Sharpen the description with the boundary that near-misses need:
   ```yaml
   ---
   name: release-notes
   description: Drafts release notes from pull requests merged since the last tag, grouped into features, fixes and breaking changes. Use when the user asks for release notes, a changelog entry or what shipped since a version. Not for summarizing a single pull request.
   allowed-tools: Bash(python "${CLAUDE_SKILL_DIR}/scripts/collect_prs.py" *)
   ---
   ```
3. Add `scripts/collect_prs.py` to the skill folder (the scaffold does not create it), then write the body as numbered steps: run `python "${CLAUDE_SKILL_DIR}/scripts/collect_prs.py" <tag>`, group the output, check every entry links a PR, then the output format with one short example and a Gotchas list. Move rarely needed detail into `references/`.
4. For a skill that deploys, posts or spends, add `disable-model-invocation: true` [cc:skills].
5. Migrating a command: move `.claude/commands/x.md` to `.claude/skills/x/SKILL.md`; `/x` keeps working [cc:skills].
6. Skill edits apply in the running session; if a new skill does not appear, run `/reload-skills`, then check `/skills` [cc:skills].

## Verify

- Lint: `python scripts/check.py .claude/skills/release-notes` (name rules, reserved words, description length and when-clause, person, 500 lines, broken links). `claude plugin validate .claude/skills` reports frontmatter that does not parse (v2.1.233 or later) [cc:skills].
- Test: in a fresh session ask "What shipped since v2.3?"; the transcript must show the skill load. Ask "Summarize PR 412"; it must not. Then set the skill to `"off"` in `skillOverrides`, repeat the first prompt, and compare what the skill added [cc:skills].
- Eval: if the skill ships in a plugin, create a hit case with `python scripts/scaffold.py eval-case --out . --set name=release-notes-hit --set skill=release-notes --set "prompt=What shipped since v2.3? Write it up for the changelog."` and a near-miss case whose `graders/skill-fired.md` adds `min: 0`, `max: 0` and `arm: both`. Run `claude plugin eval .` and read `Δ`; a near-zero `Δ` with the Skill grader failing means the description misses natural phrasing [cc:plugin-evals]. For a project skill, the skill-creator plugin generates should-trigger and should-not-trigger prompts and proposes description edits [cc:skills].

## Pitfalls

- **Trigger text in the body**: the skill never fires on its own → the "when to use" list sits below the frontmatter → move it into `description` or `when_to_use` [cc:features-overview] [api:agents-and-tools/agent-skills/overview].
- **Frontmatter that does not parse**: `/name` works but Claude never picks the skill → bad YAML, or `---` is not the first line, so the skill loads with no fields → `claude --debug` shows the parse error [cc:skills].
- **Bare file**: the skill is missing from `/skills` → saved as `.claude/skills/name.md` → use a folder with `SKILL.md` inside [cc:debug-your-config].
- **Description dropped from the listing**: it triggered with five skills and misses with forty → listing over budget, least-used descriptions removed → front-load the use case, prune with `/skill-doctor`, set low-value skills to `"name-only"` in `skillOverrides` [cc:skills].
- **Skill fades mid-session**: followed in the first reply, ignored later or after compaction → content is not re-read and compaction keeps only its start → word it as standing instructions, put the key rules first, and invoke it again [cc:skills].
- **Upload rejected**: `Unexpected key(s) in SKILL.md frontmatter` on claude.ai or the API → a Claude Code-only field → keep to the six spec fields for portable skills [cc:skills].

## From practice

- Build the trigger test from about ten prompts that should fire and ten that should not. Make the negatives mention the skill's key noun without asking for its task; run each several times and keep a held-out set so the description is not tuned to the same examples (B08 ch.4).
- Aim for at least 90% firing on relevant prompts and under 5% on unrelated ones (B17 ch.3).
- If the work fits in one response with no checkpoint, keep it as a short command-style skill; multi-phase work needs steps that each produce an output the next step checks (B13 ch.20).
- A skill near a thousand lines gets skimmed. Split it or move reference into files it links, and describe code by concept rather than hard-coded paths that move (B13 ch.20).

## References

- cc:features-overview: CLAUDE.md versus skill loading; the third-paste trigger; Claude matches tasks against descriptions.
- cc:skills: commands merged into skills, 1,536-character cap and listing budget, 500 lines, compaction budget, `${CLAUDE_SKILL_DIR}`, invocation fields, `allowed-tools` limits, baseline testing, skill-creator, troubleshooting, reload.
- api:agents-and-tools/agent-skills/best-practices: third-person descriptions with key terms, one-level references, run versus read scripts, three evaluations.
- api:agents-and-tools/agent-skills/overview: body loads only after triggering; 1,024-character description limit on claude.ai and the API.
- cc:plugin-evals: `claude plugin eval`, `WITH`, `W/OUT` and `Δ`, `tool_used` grader with `min: 0`, `max: 0`, `arm: both`.
- cc:debug-your-config: a skill file outside a folder never appears.

Links: run python scripts/cite.py S09

## Further reading

- Building Claude Skills, Pietro Montaldo, ch.4 (trigger testing with positive, negative and held-out prompts).
- The Claude Code Operating Model, Jia Huang, ch.3 (trigger-rate acceptance criteria).
- Harness Engineering, Ian Johnson, ch.20 (skill versus command; checkpointed skills; oversized skills).
