---
type: llm
weight: 3
---

PASS if it recommends the simplest structure that fits (a fixed workflow, or one agent with tools) over several agents, gives the reason (the steps are known; several agents cost several times the tokens and lose detail at handoffs), and names when splitting would pay off (protecting context, parallel independent work, or specialization).
FAIL if it recommends role-based agents (an intake agent, a policy agent, a writer agent) as the default without weighing cost and handoffs.
