---
type: llm
weight: 3
---

PASS if it recommends saving chosen facts outside the context window and loading them back when a new session starts (for example the memory tool, which the application implements against storage it controls, or the application's own store fed into the prompt), says what to save (decisions, open issues, preferences) rather than whole transcripts, and keeps each customer's memory separate.
FAIL if it says the API remembers past conversations by itself, or if its solution is to resend every past transcript in full.
