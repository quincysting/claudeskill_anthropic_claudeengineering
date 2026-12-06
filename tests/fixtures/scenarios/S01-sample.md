---
id: S01
title: Enforce a hard rule — with a hook
audience: claude-code
tags: [hooks, permissions]
triggers: [block edits, protect generated files, enforce rule, hook]
summary: Use a pre-tool hook when a rule must hold every time, not most of the time.
official_refs: [cc:hooks-guide, eng:building-effective-agents]
further_reading: [B13 ch.12]
verified_on: 2026-12-05
---
# Enforce a hard rule — with a hook

## You are here when
Claude sometimes edits files it was told not to touch.

## Decide first
Does the rule need judgment? Default: no.

## Recommended design
A pre-tool hook that blocks matching paths.

## Build it
Scaffold the hook.

## Verify
Run the hook with a matching payload.

## Pitfalls
Matcher too broad.

## References
Printed by cite.py.

## Further reading
B13 ch.12
