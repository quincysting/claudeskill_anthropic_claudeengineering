# Changelog

## 1.0.1 (2026-12-06)

- The plugin now lives in `plugin/`, so an install copies only the skill, its evals and the
  manifest, not the tests, maintainer tools or docs.
- Adds a 1024 px icon for the plugin directory listing, at `plugin/.claude-plugin/icon.png`.
- `check.py` walks each folder once, even when a junction or link points back up the tree, and
  prunes `node_modules` and the other skipped folders instead of reading them first. It no
  longer crashes on very deeply nested JSON, reports a hook whose `command` is `null`, finds
  banned glossary words inside camelCase and snake_case names, and exits 2 when the `--code`
  folder does not exist.
- `find_scenario.py` exits 2 for a missing `--dir` or a `--top` below 1. `cite.py` exits 2 for
  an unknown tag, as it already did for an unknown card.
- `scaffold.py` refuses `@` in a CLAUDE.md project name or glossary domain, because CLAUDE.md
  reads `@` as an import. A subagent tool list must now name at least one tool and contain only
  tool names: `*` or `- Read` wrote invalid YAML, and an empty list gave the subagent every tool.

## 1.0.0 (2026-12-06)

First public release.

- 40 scenario cards: 20 for steering Claude Code, 20 for building agents on the Claude API and
  Agent SDK, each verified against official Anthropic sources on or after 2026-12-05.
- Bundled scripts (Python 3.9+ standard library): `find_scenario.py`, `cite.py`, `scaffold.py`
  with 10 starter templates, and `check.py`.
- A catalog of 184 official sources, and `references/recent-changes.md`.
- Maintainer tools: content gates, the generated index and README catalogue, and an eval link check.
- 10 behaviour eval cases for `claude plugin eval`.
