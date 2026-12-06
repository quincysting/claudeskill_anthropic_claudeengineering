---
id: S18
title: Run a large migration or legacy modernisation with agents
audience: claude-code
tags: [workflow, quality, architecture]
triggers: [migrate 500 files, framework upgrade with Claude, legacy modernisation, COBOL migration, codemod with Claude, refactor across the codebase, port to another language, rewrite in Rust, legacy code with no tests, large-scale refactoring, version upgrade across the repo]
summary: A migration loop where a validated judge decides, a rulebook drives translation, failures form the queue, rule fixes propagate by regeneration, and no batch starts until the previous one passes a scripted gate.
official_refs: [blog:ai-code-migration, blog:how-to-prepare-for-ai-driven-code-modernization-projects, eng:migrating-api-to-rust, blog:how-ai-helps-break-cost-barrier-cobol-modernization, cc:workflows, cc:best-practices]
further_reading: [B04 ch.14, B11 ch.28, B13 ch.35, B19 ch.9]
verified_on: 2026-12-06
---
# Run a large migration or legacy modernisation with agents

## You are here when

- "We need to move 500 files to the new framework, and nobody wants to do it by hand."
- A language port or version upgrade has been deferred for years because of cost and risk.
- Legacy code has thin tests, and the people who understood it have left.
- Claude migrated a few files well, then quality drifted across the rest.
- Agents fix the same mistake file by file and it keeps coming back.

## Decide first

1. **Is there a judge that can score old and new code on equal terms?** Default: no migration starts until there is one, and it has been shown to fail on broken code.
2. **Port or redesign?** Default: keep behaviour and structure, so the rulebook can be a set of lookup tables. A redesign needs a written design and a behavioural spec instead.
3. **What is the unit of work?** Default: files or modules ordered from the leaves of the dependency map inward; in-place partitions when the system can't go down.
4. **How much human review per change?** Default: a promotion policy agreed before the run, tiered by blast radius and agent confidence, with full human review on critical paths.
5. **Parallel?** Default: only after the rulebook has survived a stress test, one isolated copy per worker (S11).

## Recommended design

Don't fix the code; fix the loop that produced it [blog:ai-code-migration]. Build the loop in this order.

- **Judge first.** Sort existing tests into those expressible as external calls and those tied to internals, rewrite the portable ones to run against both versions, then confirm the judge passes on the original and fails on deliberately broken code [blog:ai-code-migration]. Ported tests are a weak judge on their own: Anthropic's audit of its own ported tests found more than 100 weakened assertions, so it also used the production system as the oracle, shadowing requests through old and new code [eng:migrating-api-to-rust]. With no suite, have Claude build a parity harness from real scenarios and diff the outputs [blog:ai-code-migration].
- **Target and certificate.** Name the type (uplift, transform or reimagine) and write the certificate: conditions every change must meet, each checkable without a human, agreed with the people who will promote changes [blog:how-to-prepare-for-ai-driven-code-modernization-projects]. For legacy systems, map dependencies and undocumented workflows before changing anything [blog:how-ai-helps-break-cost-barrier-cobol-modernization].
- **Rulebook before gap inventory, plus a dependency map.** The gap inventory is what the rulebook's defaults won't cover; agents write and run a deterministic script that produces the dependency map [blog:ai-code-migration].
- **Stress test, then throw it away.** Have one agent translate three files with the rulebook and another translate them as a senior engineer in the target language would, turn the differences into new rules, and discard the output. For a redesign, attack the design document with adversarial reviewers and run one disposable end-to-end pass instead [blog:ai-code-migration].
- **One loop for everything after: implement, review, fix.** The queue is rebuilt from disk, so the run is resumable; uncertain translations get a `TODO(port)` marker; two adversarial reviewers in separate contexts check each unit and a third agent settles disagreements. A mistake reviewers keep finding becomes one more sentence in the rulebook, followed by regenerating that batch [blog:ai-code-migration]. Compiler errors, smoke-test crashes and failing parity cases then become the queue, and one process owns the expensive rebuild [blog:ai-code-migration].
- **A workflow runs the loop.** A dynamic workflow keeps the loop and intermediate results in a script, fans out dozens to hundreds of agents and resumes in the same session [cc:workflows].
- **Promotion and a pilot.** Prove the whole path on a small partition, including landing changes through the promotion policy, before scaling. For an in-place uplift, partition from the leaves inward, freeze and modernise one partition at a time, and gate CI so new commits can't undo it [blog:how-to-prepare-for-ai-driven-code-modernization-projects].
- **A person at the seam.** A verifier says whether outputs match, not whether a fix is fit to ship; review proposed fixes before they leave the sandbox, and turn each correction into a rule later agents read [eng:migrating-api-to-rust].

Rejected: hand-patching translated files. A fix made outside the rulebook never reaches the files still to come, so reviewers find the same mistake again and again [blog:ai-code-migration].

**When not to use this.** A mechanical change across a few dozen independent files needs no rulebook: use `/batch` or a scripted `claude -p` loop over a file list (S11) [cc:best-practices]. If you can't build a judge, don't start; scope down until you can.

## Build it

### In Claude Code

1. **Plan it with Claude** in plan mode (S06), into a committed design record: `python scripts/scaffold.py design-doc --out . --set "title=Port billing from Python to TypeScript"`. Fill Decisions with the type, unit of work, judge, certificate and promotion policy.
2. **Build and validate the judge.** Prompt: `Classify every test in tests/ as portable (external calls only) or internal. Rewrite the portable ones to run against both implementations. Then show me the suite passing on the original and failing on a copy where you broke one function.` Record the baseline pass list.
3. **Write the rulebook and gap inventory** as `docs/migration/RULEBOOK.md` and `docs/migration/GAPS.md`, and have Claude write the dependency-map script; commit all three.
4. **Reviewer subagent:** `python scripts/scaffold.py subagent --out . --set name=port-reviewer --set "description=Adversarially reviews one translated file against docs/migration/RULEBOOK.md and the original, citing the rule behind every finding. Use after a file is translated." --set "tools=Read, Grep, Glob"`. Claude Code enforces the read-only tool list, so the reviewer can't fix what it judges [cc:best-practices].
5. **Small runs: a scripted loop** with a turn cap and only the tools it needs [cc:best-practices]:
   ```bash
   for f in $(cat batch-01.txt); do
     claude --bare -p "Port $f following docs/migration/RULEBOOK.md, then commit. Answer DONE or FAILED." \
       --max-turns 20 --permission-mode dontAsk \
       --allowedTools "Read,Edit,Bash(git commit *),Bash(git add *)"
   done
   ```
   `--bare` skips your CLAUDE.md, hooks and skills and doesn't use a claude.ai login, so set an API key or cloud credentials [cc:best-practices]. Run the judge after each batch; the next batch starts only on no new failures.
6. **Large runs: a workflow.** `use a workflow to port every file listed in the pending queue per docs/migration/RULEBOOK.md, working on each file in its own isolated copy, with two adversarial review passes per file against the rulebook and a fix round for their findings` [cc:workflows]. Run it on one partition first and record its token use to project the full run [blog:how-to-prepare-for-ai-driven-code-modernization-projects].

## Verify

- Lint: `python scripts/check.py .claude/agents/port-reviewer.md`.
- Test: break one translated function on purpose and run the judge; the pass count must drop. Then plant one rulebook violation and confirm `port-reviewer` reports it with the rule it breaks.
- Eval: per batch, compare the judge's pass list against the baseline (new failures must be zero) and count findings per rule. A rule that keeps producing findings is the next rulebook edit, not a per-file fix.

## Pitfalls

- **Weakened ported tests**: the suite is green and the port is wrong → tests were edited along with the code → have adversarial agents check that rewritten tests don't weaken assertions, and audit them [blog:ai-code-migration] [eng:migrating-api-to-rust].
- **The same bug, again**: a fixed mistake reappears in later files → it was patched per file → amend the rule and regenerate only the files that rule touched [blog:ai-code-migration].
- **Verifier gaming**: outputs match through a throwaway shortcut → the verifier rewards matching, not shipping → human review before a fix leaves the sandbox [eng:migrating-api-to-rust].
- **Timid translators**: each batch does too little → agents are cautious with how much they change → tell them bluntly that the compile step after them will catch their errors [blog:ai-code-migration].
- **Rebuild contention**: agents trigger the slow build over and over → every fixer rebuilds on its own → route rebuilds through one process that batches patches [blog:ai-code-migration].
- **Endless "is it correct?" debates**: reviewers reject changes on different grounds → transform versus reimagine was never settled → decide the type before writing the certificate [blog:how-to-prepare-for-ai-driven-code-modernization-projects].

## From practice

- Require a green baseline before the first batch; record which checks pass and gate each batch on "no new failures". Fix pre-existing failures in separate commits (B11 ch.28; B04 ch.14).
- Pick the unit by coupling: file by file for loose code, module by module for tight groups, strangler routing for a system that can't freeze features (B11 ch.28).
- Decide in the plan whether snapshot tests are behavioural contracts, and never let an agent auto-accept new snapshots to pass a gate (B04 ch.14).
- Add characterization tests for untested critical behaviour before migrating; they record what the system does, not what is right (B04 ch.14).
- Give every item a retry cap and a dead-letter path, so one item that can never pass doesn't consume the run (B13 ch.35).
- Write retirement criteria for any compatibility layer, or old and new paths coexist for good (B04 ch.14).
- Add the target's strict compiler and linter to the loop; happy-path tests miss whole error classes (B11 ch.28).
- Ask for dead code as a list of candidates and let nothing be deleted automatically. Code reached through reflection, dynamic imports, routes kept in JSON, YAML or a database, and CLI entry points looks unused to Claude but is not (B19 ch.9).

## References

- blog:ai-code-migration: fix the loop; building and validating the judge; rulebook, gap inventory, dependency map; stress test; implement-review-fix loop; regenerate on repeated findings; one rebuild process.
- blog:how-to-prepare-for-ai-driven-code-modernization-projects: modernisation types, the certificate, the promotion policy, pilot then scale, leaf-inward partitions, token projection from the pilot.
- eng:migrating-api-to-rust: weakened ported tests, production as oracle, human review at the seam, corrections as rules.
- blog:how-ai-helps-break-cost-barrier-cobol-modernization: dependency and workflow discovery before change.
- cc:workflows: script-held loops, scale, resumability, the migration prompt shape.
- cc:best-practices: the `claude -p` loop with `--bare`, `--allowedTools`, `dontAsk`, `--max-turns`; what bare mode skips; enforced tool lists for reviewers; `/batch`.

Links: run python scripts/cite.py S18

## Further reading

- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.14 (refactoring and migration: baselines, snapshots, compatibility layers).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.28 (codebase migration patterns and batch gates).
- Harness Engineering, Ian Johnson, ch.35 (loop engineering, dead-letter paths).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.9 (dead code detection in a legacy repository and its blind spots).
