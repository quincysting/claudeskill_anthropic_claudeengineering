---
id: S02
title: Give the agent a shared domain vocabulary
audience: both
tags: [context, skills, architecture]
triggers: [ontology, glossary, domain model, terminology, business terms]
summary: Author one meaning per term and load it where the agent reads.
official_refs: [cc:hooks-guide]
further_reading: [B13 ch.15]
verified_on: 2026-12-05
---
# Give the agent a shared domain vocabulary

## You are here when
The agent uses a business term with the wrong meaning.

## Decide first
Is there a formal ontology already running? Default: no.

## Recommended design
A glossary file the memory file points to.

## Build it
Scaffold the glossary.

## Verify
Check the glossary for duplicate terms.

## Pitfalls
Code names disagree with the glossary.

## References
Printed by cite.py.

## Further reading
B13 ch.15
