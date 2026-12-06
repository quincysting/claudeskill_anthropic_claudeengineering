---
type: llm
weight: 3
---

PASS if it defines a tool with a clear name and a description of what it does and when to use it, an input schema for the parameters (an enum for status), returns only the fields the agent needs instead of the raw 60-field objects, and returns failures as a tool result marked as an error with a message saying what to do next.
FAIL if it passes the raw API payload straight through as the tool result, or gives the tool no description.
