---
type: llm
weight: 3
---

PASS if it enforces the rule with something Claude cannot override: a permission deny rule such as Edit(src/generated/**) in project settings (an Edit rule covers every file-editing tool), a PreToolUse hook that blocks those paths with exit code 2, or both; and it explains that a CLAUDE.md instruction is guidance, not enforcement.
FAIL if it relies only on stronger CLAUDE.md wording, recommends a .claudeignore file, or presents a hook that exits with code 1 as a block.
