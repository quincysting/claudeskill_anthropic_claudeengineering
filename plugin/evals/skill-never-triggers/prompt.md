---
description: Scenario prompt; the playbook should route to S09.
expected_outcome: The S09 design, adapted, with official links.
tags: [positive]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

I wrote a Claude Code skill for our release checklist but Claude never uses it, even when I say "let's cut a release". Here is .claude/skills/release/SKILL.md:

```markdown
---
name: release
description: Release stuff.
---
1. Bump the version in package.json.
2. Update CHANGELOG.md.
3. Tag the commit and push the tag.
```

Why doesn't it trigger, and how do I fix it?
