---
id: S34
title: Give an API agent skills
audience: agent-builder
tags: [skills, api, security, cost]
triggers: [skills in the API, container.skills, upload a custom skill, skills with the Agent SDK, pptx or xlsx skills, pin a skill version, skills for my product's agent, Skills API, progressive disclosure for an API agent, skill_id, Managed Agents skills, skills per tenant]
summary: Anthropic's document skills or your own uploaded skills attached to a Messages API, Agent SDK or Managed Agents agent, with code execution, pinned versions and one workspace per tenant.
official_refs: [api:build-with-claude/skills-guide, api:agents-and-tools/agent-skills/overview, api:agents-and-tools/agent-skills/best-practices, eng:equipping-agents-for-the-real-world-with-agent-skills, blog:building-agents-with-skills-equipping-agents-for-specialized-work, blog:the-anatomy-of-effective-commerce-agents, api:agents-and-tools/tool-use/code-execution-tool, cc:agent-sdk/skills, api:managed-agents/skills, cc:skills, cc:plugin-evals]
further_reading: [B16 ch.16, B11 ch.14]
verified_on: 2026-12-06
---
# Give an API agent skills

## You are here when

- "Our product's agent should hand back real spreadsheets, decks and PDFs."
- A long procedure or brand template sits in every system prompt, though most requests never use it.
- A skill works in Claude Code and you want the same one in an API or Agent SDK agent.
- Several customers each need private skills the others must not see.
- Production behavior changed overnight after a colleague uploaded a skill update.

## Decide first

1. **Which runtime?** Default: the Messages API uses `container.skills` with the code execution tool; the Agent SDK reads skills from `.claude/skills/` on disk; Managed Agents lists them in the agent's `skills` array.
2. **Is a pre-built document skill enough?** Default: try `xlsx`, `pptx`, `docx` or `pdf` first; write a custom skill only for your own templates and procedures.
3. **Skill or system prompt?** Default: instructions relevant to a third or more of your traffic stay in the system prompt; the rest become skills.
4. **Which version?** Default: a pinned version in production, `latest` only while developing.
5. **Several tenants?** Default: one workspace per tenant, with API keys scoped to it.

## Recommended design

A skill is a folder with a `SKILL.md` and optional scripts and reference files. Only its name and description (about 100 tokens) sit in context from the start; the body (under 5k tokens) loads when the skill triggers; bundled files cost nothing until read, and a script contributes only its output [api:agents-and-tools/agent-skills/overview]. Scripts also make steps deterministic and repeatable [eng:equipping-agents-for-the-real-world-with-agent-skills]. Anthropic's skills post splits an agent into four layers: a reasoning loop, an execution runtime, MCP servers for outside connections, and skills for domain procedure [blog:building-agents-with-skills-equipping-agents-for-specialized-work].

- **Messages API: skills run in the code execution container.** Add the code execution tool and list skills in `container.skills`, each with `type` (`anthropic` or `custom`), `skill_id` and optional `version`; at most 20 per request [api:build-with-claude/skills-guide]. The guide's examples use `code_execution_20250825`; the tool page lists the current versions [api:agents-and-tools/tool-use/code-execution-tool]. Files are copied to `/skills/{skill-name}/`, created files come back as `file_id`s for the Files API, input files go in through Files API uploads, `container.id` carries a container across turns, and long operations end turns with `pause_turn` [api:build-with-claude/skills-guide].
- **The container is closed.** It has no network access and allows no package installs at runtime, and each request starts a fresh container unless you pass an existing ID [api:build-with-claude/skills-guide].
- **Custom skills go through the Skills API.** Upload with `POST /v1/skills`, the CLI's `ant apply`, or `files_from_dir` in Python; the upload must total under 30 MB. `name` is at most 64 lowercase letters, digits and hyphens without "anthropic" or "claude"; `description` is at most 1,024 characters with no XML tags [api:build-with-claude/skills-guide]. Outside Claude Code only `name`, `description`, `license`, `compatibility`, `metadata` and `allowed-tools` are accepted in front matter, and `!` context injection does not run [cc:skills]. Each new version is a complete snapshot with the same `name` [api:build-with-claude/skills-guide].
- **Pin versions.** With `version` omitted or `latest`, an upload by anyone in the workspace changes what production runs; pin the version ID and quote it as a string [api:build-with-claude/skills-guide].
- **The workspace is the isolation boundary.** Every custom skill in a workspace is readable, usable and deletable by any key that reaches that workspace, so give each tenant its own workspace (1,000 per organization by default). On Google Cloud (Anthropic managed), IAM spans the project and workspaces do not separate tenants [api:build-with-claude/skills-guide].
- **Keep the list fixed.** Changing the skills list breaks the prompt cache, and unused skills hurt performance [api:build-with-claude/skills-guide].
- **System prompt or skill, by frequency.** Loading a skill costs a model turn. Put anything relevant to a third or more of traffic in the system prompt; when a signal you already have predicts a skill, inject it from the harness before the first call; safety and legal rules always stay in the system prompt [blog:the-anatomy-of-effective-commerce-agents].
- **Agent SDK: files, not registration.** Skills load from the `user` and `project` setting sources; the `skills` option takes `"all"`, a list of names, or `[]`. Unlisted skills cannot be invoked but their files stay readable through Read and Bash [cc:agent-sdk/skills].
- **Managed Agents:** attach skills on the agent, up to 500 per session; `version` defaults to `latest` when omitted [api:managed-agents/skills].
- **Trust.** Use skills you wrote or got from Anthropic; audit anything else, scripts and network instructions included [api:agents-and-tools/agent-skills/overview] [eng:equipping-agents-for-the-real-world-with-agent-skills]. Skills are not covered by zero data retention [api:build-with-claude/skills-guide].

Rejected: pasting every procedure into the system prompt, which makes every request pay for text most requests never use [api:agents-and-tools/agent-skills/overview].

**When not to use this.** One procedure used on most requests belongs in the system prompt (S40). A workload that must stay under zero data retention cannot use skills; put the guidance in the prompt or in tools (S22). Writing and trigger-testing the skill itself is S09; choosing among extension points in Claude Code is S10; a domain glossary as a skill is S03.

## Build it

### With the API or Agent SDK

1. **Author locally:** `python scripts/scaffold.py skill --out skills --set name=quarterly-report --set "what=Builds the quarterly revenue workbook in the company template" --set "when=the user asks for a quarterly report, a revenue workbook or board numbers"`. Keep the body under 500 lines and link reference files one level deep [api:agents-and-tools/agent-skills/best-practices]. Put fixed calculations in a script rather than prose.
2. **Upload** with `ant apply skills/quarterly-report` (commit the `claude-lock.json` it writes so the next apply adds a version) [api:managed-agents/skills], or `client.skills.create(files=files_from_dir("skills/quarterly-report"))` [api:build-with-claude/skills-guide]. Store the skill ID and version ID.
3. **Attach with pinned versions:**
   ```python
   response = client.messages.create(
       model=MODEL, max_tokens=16000, messages=messages,
       container={"skills": [
           {"type": "anthropic", "skill_id": "xlsx", "version": XLSX_VERSION},
           {"type": "custom", "skill_id": REPORT_SKILL_ID, "version": REPORT_VERSION_ID}]},
       tools=[{"type": "code_execution_20250825", "name": "code_execution"}])
   ```
   Pass `container={"id": container_id, "skills": [...]}` on later turns, continue on `pause_turn`, and download each `file_id` through the Files API [api:build-with-claude/skills-guide].
4. **Agent SDK:** copy the folder to `.claude/skills/quarterly-report/` and set `ClaudeAgentOptions(setting_sources=["project"], skills=["quarterly-report"], allowed_tools=["Read", "Bash"])` [cc:agent-sdk/skills].
5. **Managed Agents:** add `{"type": "custom", "skill_id": REPORT_SKILL_ID, "version": REPORT_VERSION_ID}` to the agent's `skills` [api:managed-agents/skills].
6. **Tenants:** create one workspace per tenant, upload that tenant's skills there, and call with a key scoped to it [api:build-with-claude/skills-guide].

## Verify

- Lint: `python scripts/check.py skills/quarterly-report` enforces the portable name and description limits that uploads require.
- Test: send a request that needs the skill and one that does not. Pass if the first returns a `file_id` whose workbook follows your template and the second returns no file. Then upload a new version without changing the pin and repeat; the output must not change.
- Eval: to test triggering before upload, ship the same folder in a Claude Code plugin and start from `python scripts/scaffold.py eval-case --out . --set name=q3-report --set skill=quarterly-report --set "prompt=Build the Q3 revenue workbook from sales.csv"`; run `claude plugin eval .` and judge the gap to the no-plugin baseline [cc:plugin-evals]. Description quality carries over; container behavior must still be tested on the API.

## Pitfalls

- **`latest` drift**: production output changes after a teammate's upload → version omitted or `latest` → pin version IDs [api:build-with-claude/skills-guide].
- **Upload rejected**: "Unexpected key(s) in SKILL.md frontmatter" → Claude Code-only fields such as `paths` or `context` → keep to the portable fields [cc:skills].
- **Script fails in the container**: an import or HTTP call errors → no network and no runtime installs → use pre-installed packages and pass data in through Files API uploads [api:build-with-claude/skills-guide].
- **Cache miss every request**: the skills list varies per request → the list renders into the prompt → one fixed list per agent; use separate agents for different sets [api:build-with-claude/skills-guide].
- **Tenant leak**: one customer's agent runs another's skill → shared workspace → one workspace per tenant [api:build-with-claude/skills-guide].
- **Skills ignored in the SDK**: Claude never invokes the skill → `setting_sources` excludes `user` and `project` → include them [cc:agent-sdk/skills].
- **Files missing after an update**: the new version lacks its scripts → versions are full snapshots → upload the whole folder [api:build-with-claude/skills-guide].

## From practice

- Keep a release register: each bundle's hash, surface, audience, owner and last verified version; version identity differs per surface (repo commit, uploaded artifact, pinned API version) (B16 ch.16).
- Rehearse recovery per surface: withdraw the bad version, restore the accepted artifact, verify the API pin separately, and add the failure as an admission test (B16 ch.16).
- Treat a third-party skill as third-party code: review every file, including the scripts folder and SKILL.md itself, for injected instructions before activating it (B11 ch.14).

## References

- api:build-with-claude/skills-guide: `container.skills`, code execution requirement, limits, `/skills/` paths, file download, container reuse, `pause_turn`, environment limits, upload and versions, pinning, workspace isolation and IAM caveat, cache impact, no ZDR.
- api:agents-and-tools/agent-skills/overview: three loading levels and their cost, trusted sources.
- api:agents-and-tools/agent-skills/best-practices: body under 500 lines, references one level deep.
- eng:equipping-agents-for-the-real-world-with-agent-skills: scripts for deterministic steps, auditing untrusted skills.
- blog:building-agents-with-skills-equipping-agents-for-specialized-work: loop, runtime, MCP and skills as separate layers.
- blog:the-anatomy-of-effective-commerce-agents: system prompt or skill by traffic share, harness injection, critical rules in the prompt.
- api:agents-and-tools/tool-use/code-execution-tool: current code execution tool versions.
- cc:agent-sdk/skills: setting sources, the `skills` option, unlisted files remain readable.
- api:managed-agents/skills: attaching skills, `latest` default, 500 per session, `ant apply` and `claude-lock.json`.
- cc:skills: front matter accepted outside Claude Code, no context injection via the API.
- cc:plugin-evals: `claude plugin eval` and the no-plugin baseline.

Links: run python scripts/cite.py S34

## Further reading

- The Claude Certified Architect Study Guide, Daniel Vaughan, ch.16 (skill release management across surfaces).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.14 (skills and plugins as third-party code).
