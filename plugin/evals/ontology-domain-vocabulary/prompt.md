---
description: Scenario prompt; the playbook should route to S03.
expected_outcome: The S03 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

Our team uses Claude Code on a billing codebase, and it keeps mixing up 'account', 'customer' and 'tenant', which mean different things for us. I'd like to apply an ontology so it uses our domain terms correctly, but I don't know how to go about it. Can you design this for me and tell me what to set up?
