---
id: S19
title: Review AI-written code and set quality gates
audience: claude-code
tags: [quality, security, team]
triggers: [review Claude's code, Code Review on our PRs, REVIEW.md, too many review comments, independent reviewer, security review of AI code, quality gates for agent PRs, second opinion on this diff, multi-pass review, who approves AI-written PRs, /code-review, review bottleneck]
summary: Independent review in a fresh context at each stage (security-guidance plugin in session, /code-review before push, managed Code Review on the PR), tuned with CLAUDE.md and REVIEW.md, with depth set by risk and merge authority kept with a person or a named gate.
official_refs: [cc:code-review, cc:code-review-customize, cc:code-review-local, cc:security-guidance, cc:commands, cc:best-practices, cc:agent-teams, blog:the-ai-native-sdlc-playbook, blog:how-anthropic-secures-its-ai-native-software-development-lifecycle]
further_reading: [B04 ch.12, B04 ch.15, B11 ch.18, B11 ch.24, B19 ch.11, B19 ch.16]
verified_on: 2026-12-06
---
# Review AI-written code and set quality gates

## You are here when

- "Agents open more PRs than we can read, and reviews are turning into a skim."
- The session that wrote the change also "reviewed" it and found nothing.
- Automated review posts a wall of nits, and people stop reading its comments.
- Nobody is sure whether an AI approval is enough to merge.
- Auth, payment or schema changes get the same light review as a copy fix.

## Decide first

1. **How risky is the change?** Default: auth, payments, schema and trust boundaries get independent and adversarial review plus a human; small reversible changes get the automated passes only.
2. **Where does review run?** Default: `/code-review` locally before pushing; managed Code Review on PRs if you are on a Team or Enterprise plan; your own CI or reviewer subagent otherwise.
3. **How do you keep it quiet?** Default: narrow what counts as Important, cap nits, skip generated and CI-enforced paths, and require `file:line` evidence.
4. **Who merges?** Default: a code owner through branch protection; findings inform the decision but do not make it.

## Recommended design

The reviewer must not share the author's context. A fresh reviewer helps because it hasn't seen your reasoning [cc:best-practices]. Layer reviews by stage, cheapest and earliest first:

- **In the session: security-guidance plugin.** A pattern check on each edit, a background security review of each turn's diff, and an agentic review of each commit or push Claude makes; the model reviews run in a fresh context. None of the layers block writes or commits; findings go back to Claude to fix [cc:security-guidance].
- **Before push: `/code-review`.** It runs as a background subagent with its own context, looks for correctness bugs, works on any plan, and follows CLAUDE.md but not REVIEW.md [cc:code-review-local]. `/security-review` adds a security pass over your branch's diff against the default branch [cc:commands]. For a review against your plan, use a read-only subagent and include "skip style" in its brief: a reviewer asked to hunt for problems will always come back with some [cc:best-practices].
- **On the PR: managed Code Review.** Several agents find issues in the diff and surrounding code, a verification step drops false positives, findings are deduplicated and ranked by severity, then posted inline with a summary and a check run named **Claude Code Review**. It reads the repo without building or running it, and Owners set a Quick, Standard or Deep level per repository [cc:code-review].
- **Policy in two files.** CLAUDE.md is read by the service and by `/code-review`; REVIEW.md only by the service, which takes it as committed on the base or default branch, so a PR can't change the rules it is reviewed under. Protect that branch [cc:code-review-customize]. In REVIEW.md, redefine Important, cap nits, list what not to report, add always-check rules, and demand `file:line` evidence for claims that turned out wrong [cc:code-review-customize].
- **Authority stays separate.** A review doesn't approve or block a PR on its own; its result counts toward approvals only under a Claude Approvals policy, and a clean review doesn't mean bug-free or secure [cc:code-review]. Keep branch protection with a code owner; a platform team can gate merges on the severity counts the check run publishes [blog:the-ai-native-sdlc-playbook].
- **Depth by risk, and trust earned.** Tier the codebase by risk and keep human review for regulated or critical code; use several narrowly scoped review agents rather than one broad prompt; run every new AI reviewer in shadow mode, posting for human approval, and red-team it with planted bad changes before trusting it [blog:how-anthropic-secures-its-ai-native-software-development-lifecycle]. Distinct lenses (security, performance, tests) per reviewer stop one issue type from dominating [cc:agent-teams].
- **Close the loop.** When review flags the same mistake a second time, the correction goes into CLAUDE.md, so review catches it from the next PR on; rate findings monthly and retune REVIEW.md [blog:the-ai-native-sdlc-playbook].

Rejected: letting the authoring session review its own diff. It carries the reasoning that produced the code [cc:best-practices], and the agent that wrote a change must have no way to approve it [blog:the-ai-native-sdlc-playbook].

**When not to use this.** A solo prototype or a small reversible change with green CI: `/code-review` at `low` effort, which reports only the findings it is most confident in, is enough [cc:code-review-local]. Add managed review, REVIEW.md tuning and shadow-mode rollout when several people or agents merge into one repo.

## Build it

### In Claude Code

1. **Read-only spec reviewer:** `python scripts/scaffold.py subagent --out . --set name=spec-reviewer --set "description=Checks a finished change against its spec and reports correctness gaps with file and line. Use once a feature is implemented and before the PR is opened." --set "tools=Read, Grep, Glob"`. Its body: confirm every requirement is met and every listed edge case has a test; report correctness gaps only; no style comments. The tool list is enforced by Claude Code [cc:best-practices].
2. **Before pushing:** `/code-review`, or `/code-review high main...my-feature` for a deeper pass on a branch range; add `--fix` to apply findings or `--comment` to post them to the PR [cc:code-review-local].
3. **In-session security:** `/plugin install security-guidance@claude-plugins-official`; describe your threat model in `.claude/claude-security-guidance.md`. The guidance is additive and advisory, so pair it with a blocking hook or CI check for hard rules [cc:security-guidance].
4. **On every PR:** an Owner turns on Code Review and picks levels (Deep for critical repos). Commit `REVIEW.md` at the root and protect the default branch [cc:code-review] [cc:code-review-customize]:
   ```markdown
   # Review instructions
   ## Important means
   Only findings that break behaviour, leak data or block a rollback. Style and naming are Nit.
   ## Nits
   No more than five per review; summarise the rest as a count.
   ## Skip
   - Lint, format and type issues CI already checks; generated code under src/gen/
   ## Always check
   - Queries are scoped to the caller's tenant
   - Claims about behaviour cite file:line rather than reasoning from names
   ```
5. **Merge gate:** branch protection requiring a code-owner approval; start any new automated reviewer in shadow mode [blog:how-anthropic-secures-its-ai-native-software-development-lifecycle].

## Verify

- Lint: `python scripts/check.py .claude/agents/spec-reviewer.md` (add `CLAUDE.md` to the list once the repo has one; a missing path stops the run).
- Test: open a PR that plants an unscoped query, a log line with a user ID, one style nit and an edit under `src/gen/`. Pass if the first two come back as Important with `file:line`, nits stay within the cap, nothing is posted on `src/gen/`, and the PR still can't merge without a code owner.
- Eval: keep a set of past PRs with known bugs; rerun review after every REVIEW.md or CLAUDE.md change and track, per finding category, what was caught and what was wrong.

## Pitfalls

- **Rules only in REVIEW.md**: local `/code-review` ignores them → it reads CLAUDE.md, not REVIEW.md → put rules both tools need in CLAUDE.md [cc:code-review-customize].
- **REVIEW.md change has no effect**: the PR that edits it isn't reviewed by the new rules → REVIEW.md is read from the base or default branch → merge the change first [cc:code-review-customize].
- **Whole REVIEW.md skipped**: the check run says instructions weren't applied → more than 64 Markdown links across REVIEW.md and its includes → cut links [cc:code-review-customize].
- **Subdirectory rules ignored**: checks in `tests/REVIEW.md` or `vendor/REVIEW.md` never fire → those directory names are skipped, and subdirectory files need a protected branch → move the checks to the root file [cc:code-review-customize].
- **Green review merged as proof**: a bug ships after a clean review → a review neither approves nor proves correctness → keep a human approval in branch protection [cc:code-review].
- **`--fix` edits survive `/rewind`**: files stay changed after rewinding → a background review edits outside your checkpoints → revert those files with git [cc:code-review-local].

## From practice

- Keep severity and confidence apart: auto-block only severe, reproducible, low-false-positive findings, and route severe-but-unproven ones to a person with location, trigger and reasoning (B04 ch.15).
- Ask every finding for its location, the rule it breaks, the triggering input, the impact and a way to check it; label unconfirmed concerns as hypotheses (B04 ch.15).
- When the right answer depends on history, convention or commitments not in context, "tests pass" is not acceptance: give examples, lock confirmed rules as tests, and send the rest to an independent reviewer (B04 ch.12).
- For high-risk changes, put a structurally different model in the reviewer seat; disagreement between the two is the signal to look closer (B11 ch.18).
- Never make AI review the only merge gate; use it to sharpen human review rather than replace it (B11 ch.24).
- Scale strictness by project type: blocking findings for a public API, advisory ones for internal tooling (B11 ch.24).
- Track the share of automated review comments that turn out irrelevant; past about 30%, retune the review prompt or REVIEW.md before people learn to skip the comments (B19 ch.11).
- After `/security-review` on a change that adds users or permissions, test access by hand: sign in as one user or team and try to open another's record by changing its ID in the URL. Automated review tends to miss business-logic flaws like this (B19 ch.16).

## References

- cc:code-review: find, verify, rank, post; the check run; review levels; read-only access; no approval on its own; clean is not proof.
- cc:code-review-customize: CLAUDE.md versus REVIEW.md, branch read from, what to write, link and directory limits.
- cc:code-review-local: `/code-review` as a fresh background subagent, targets, `--fix` and `--comment`, effort levels, rewind caveat.
- cc:security-guidance: the plugin's three layers, independence, non-blocking findings, the guidance file.
- cc:commands: `/security-review` over the branch diff.
- cc:best-practices: fresh reviewers, the spec-review prompt and "skip style", tool lists enforced for a read-only reviewer.
- cc:agent-teams: distinct lenses for parallel reviewers.
- blog:the-ai-native-sdlc-playbook: the author can't approve, branch protection, severity counts, findings into CLAUDE.md, monthly tuning.
- blog:how-anthropic-secures-its-ai-native-software-development-lifecycle: risk tiers, narrow review agents, shadow mode and red-teaming new reviewers.

Links: run python scripts/cite.py S19

## Further reading

- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.12 (business-logic territory) and ch.15 (code review: severity, confidence, evidence).
- Codex CLI: Agentic Engineering from First Principles, Daniel Vaughan, ch.18 (a different model as reviewer) and ch.24 (AI code review as a filter, strictness by project type).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.11 and ch.16 (calibrating review false positives; a manual access test after a security review).
