---
description: Scenario prompt; the playbook should route to S26.
expected_outcome: The S26 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

We built a customer support agent on the Claude API. Each conversation starts from zero, so it forgets what it did with a customer yesterday. How should we give it memory across sessions?
