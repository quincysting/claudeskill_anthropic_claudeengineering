---
description: Scenario prompt; the playbook should route to S08.
expected_outcome: The S08 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

Claude keeps editing the generated files under src/generated/ even though our CLAUDE.md says not to touch them. Why doesn't the CLAUDE.md rule hold, and what is the reliable way to stop this for good in this repo?
