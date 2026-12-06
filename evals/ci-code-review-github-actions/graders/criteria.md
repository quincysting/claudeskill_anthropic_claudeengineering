---
type: llm
weight: 3
---

PASS if it gives a GitHub Actions workflow that runs anthropics/claude-code-action or `claude -p` on pull requests, keeps the API key in a repository secret rather than in the file, and limits what the job may do (allowed tools or a permission mode, plus a turn or budget limit).
FAIL if it puts an API key in the workflow file or uses --dangerously-skip-permissions on an ordinary runner.
