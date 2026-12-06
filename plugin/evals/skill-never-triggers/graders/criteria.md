---
type: llm
weight: 3
---

PASS if it names the vague description as the main cause, rewrites the description to say what the skill does and when to use it (including phrases such as "cut a release"), and suggests testing the triggering with realistic prompts in a fresh session.
FAIL if it names something else as the main cause (such as the folder name or a missing setting) or adds frontmatter keys that Claude Code does not document.
