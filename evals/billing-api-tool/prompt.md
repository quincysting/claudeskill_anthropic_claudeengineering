---
description: Scenario prompt; the playbook should route to S22.
expected_outcome: The S22 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

I want our agent to look up invoices in our billing API. The endpoint is GET /v2/invoices?customer_id=...&status=... and it returns big JSON objects with about 60 fields each. Help me build the tool for it.
