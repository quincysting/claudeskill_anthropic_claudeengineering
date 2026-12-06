---
description: Scenario prompt; the playbook should route to S21.
expected_outcome: The S21 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

We're building a claims-intake assistant with the Agent SDK. It reads an insurance claim, checks it against the policy, and drafts a reply to the customer. Should this be one agent or several?
