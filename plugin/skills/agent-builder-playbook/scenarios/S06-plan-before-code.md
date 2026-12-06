---
id: S06
title: Plan before code
audience: claude-code
tags: [workflow, prompting, permissions]
triggers: [plan mode, Claude jumps straight to coding, write a spec first, explore plan implement commit, interview me about the requirements, Claude built the wrong thing, when should I use plan mode, SPEC.md, plan.md, big feature with Claude Code, break this task down]
summary: An explore, plan, implement, verify sequence where a spec interview and plan mode gate the expensive changes, and the approved plan is a committed file the build and the review both read.
official_refs: [cc:best-practices, cc:permission-modes, cc:common-workflows, eng:claude-code-best-practices, blog:the-ai-native-sdlc-playbook, course:claude-code-in-action]
further_reading: [B01 ch.5, B04 ch.6, B13 ch.48, B19 ch.16]
verified_on: 2026-12-06
---
# Plan before code

## You are here when

- "Claude starts editing before it understands how the code fits together."
- Claude built something that works and is not what you meant.
- A change crosses several modules, and you first see the approach when the diff already exists.
- You can't write a good prompt because you haven't settled the requirements yet.
- The work spans sessions or people, and the next one has to know what was decided.

## Decide first

1. **Is the change single-file, clearly scoped and easy to verify?** Default: prompt directly and give Claude a check to run (S07). Multi-file, unfamiliar or ambiguous work goes through plan mode.
2. **Can you state the requirements?** Default: if not, Claude interviews you and writes SPEC.md, and the build starts in a fresh session.
3. **Will the work outlive this session?** Default: commit the approved plan as `plan.md` beside the spec.
4. **Who approves the plan?** Default: the engineer running the session; changes your team classes as higher risk go to a tech lead or architect.

## Recommended design

Planning costs a round trip, so spend it where a wrong path is expensive. Most plain prompts in a fresh session already do the right thing [cc:best-practices]; this card is for the rest. Use up to three gates, each cheaper than the one before:

- **Spec interview, only when you don't know what you want.** Have Claude question you and write SPEC.md once the answers are enough for a spec. Its questions are multiple choice and cover whatever is still open [cc:best-practices]. Build from a fresh session: the build starts clean, with a written definition of done, and SPEC.md is also what the reviewer checks against later [cc:best-practices].
- **Plan mode as the harness gate.** In plan mode Claude can read the code and explore with shell commands, then proposes a plan; it can't edit source until you approve. The one exception is an interactive terminal session with bypass permissions available [cc:permission-modes]. Without the read and plan steps Claude tends to jump straight to coding, and researching first pays off on problems that need thought up front [eng:claude-code-best-practices]. Plan mode suits breadth: work that needs wide codebase understanding or several steps [course:claude-code-in-action].
- **A plan someone else could execute.** Ask which files change, in what order, and which tests will prove the result. Then question it: what could it break, which step is riskiest, what did Claude choose not to do. Iterate until an engineer who never saw the conversation could implement from the plan alone [blog:the-ai-native-sdlc-playbook].
- **The plan is a committed artifact.** Commit it as `plan.md`; review later checks the diff against it, and when implementation departs from it, update `plan.md` in the same commit [blog:the-ai-native-sdlc-playbook]. A saved plan is also a point you can reset to if the implementation goes wrong [eng:claude-code-best-practices].
- **Approval hands over to the build.** Approving exits plan mode and switches to the mode the option names, so Claude starts editing [cc:permission-modes]. From here the work needs a check to run (S07) and, for risky changes, an independent review (S19).

Rejected: a CLAUDE.md line such as "always plan first". CLAUDE.md is guidance Claude may judge inapplicable, while plan mode is enforced by the harness [cc:best-practices] [cc:permission-modes].

**When not to use this.** A rename, a typo, a one-line fix or anything whose diff shows its own correctness: prompt directly. Vague exploratory prompts are fine too [cc:best-practices]. Stop at plan mode plus `plan.md` for most multi-file work; add the spec interview only when you can't state the requirements yourself.

## Build it

### In Claude Code

1. **Unclear requirements:** prompt `I want <feature> and haven't worked out the details. Ask me questions until you have enough for a spec, then write SPEC.md.` [cc:best-practices]. If your team wants a fixed spec shape, scaffold one first with `python scripts/scaffold.py design-doc --out . --set "title=Rate limiting for the public API"`, which writes `docs/agent-design.md` with Situation, Decisions, Design, Build steps, Verify, Risks and limits, and References sections, and tell Claude to fill that file instead. Commit it, then run `/clear` or open a new session.
2. **Enter plan mode:** press `Shift+Tab` until the status bar shows `⏸ plan mode on` [cc:common-workflows], prefix one prompt with `/plan`, or start with `claude --permission-mode plan` [cc:permission-modes]. Example: `/plan Read @SPEC.md and propose how to build it: which files change and in what order, which tests prove it, and what could go wrong.`
3. **Interrogate the plan:** `What could this break? Which step is riskiest? What options did you reject, and why?` Press `Ctrl+G` to edit the plan in your editor. To send it back, choose **No, keep planning** [cc:permission-modes].
4. **Approve:** **Yes, and use auto mode** (it reads **Yes, auto-accept edits** where auto mode is unavailable) or **Yes, manually approve edits** [cc:permission-modes]. Make the first instruction `Write the approved plan to docs/plan.md and commit it with SPEC.md before editing code.` To also drop the research context on approval, set `showClearContextOnPlanAccept`, which adds an approve-and-clear option [cc:permission-modes].
5. **Make it the default for a risky repo** in `.claude/settings.json` [cc:permission-modes]:
   ```json
   {"permissions": {"defaultMode": "plan"}}
   ```
   VS Code conversations don't read this; set `claudeCode.initialPermissionMode` to `plan` in VS Code user settings instead [cc:permission-modes].
6. **Record the team rule** in CLAUDE.md under "How we work here", for example "plan in plan mode for changes that touch more than one module; plans live in docs/". No CLAUDE.md yet: `python scripts/scaffold.py claude-md --out .` first.

## Verify

- Lint: `python scripts/check.py CLAUDE.md .claude/settings.json`.
- Test: start `claude --permission-mode plan` and ask for a change that spans two modules. Pass if `git status` stays clean until you approve, and the plan names files, order of work and tests. Then reject it with **No, keep planning** and confirm nothing was edited.
- Eval: per change, record whether it merged from the first implementation pass and whether the merged diff still matches `plan.md`; both should rise once planning is the habit [blog:the-ai-native-sdlc-playbook].

## Pitfalls

- **Accidental approval**: you meant to leave plan mode and Claude starts editing → `Shift+Tab` at the approval prompt approves the plan → press `Esc` first, then `Shift+Tab` [cc:permission-modes].
- **Plan only in chat**: the next session plans the work differently → the plan was never written to a file → commit `plan.md` and reference it with `@` [blog:the-ai-native-sdlc-playbook].
- **Plan and diff drift apart**: the reviewer checks against a plan the code no longer follows → implementation changed course silently → update `plan.md` in the same commit as the deviation [blog:the-ai-native-sdlc-playbook].
- **Building in the interview session**: the build carries the whole back-and-forth of the interview → the spec was written but never handed off → start a fresh session from SPEC.md [cc:best-practices].
- **Thinking keywords**: `think hard` in a planning prompt changes little → those phrases are ordinary prompt text and effort is the control → raise effort with `/effort high`, or put `ultrathink` in one prompt [cc:best-practices]. Older guidance that maps them to thinking budgets [eng:claude-code-best-practices] is out of date.
- **Plan mode taken for a sandbox**: a planning command still runs → where auto mode is available, the classifier rather than you approves shell commands during planning, and in bypass-available sessions they run with neither classifier nor prompt → keep deny rules and the sandbox for risky repos (S13) [cc:permission-modes].

## From practice

- Before Claude codes, ask it to list the assumptions it is about to make; afterwards, ask for the decisions it made that you did not specify. The second list catches library, error-style and naming choices (B01 ch.5).
- Plans persist on disk. When a new task resembles an old one, tell Claude to discard the old plan and name the new task, or it may execute the stale one (B01 ch.5).
- Write non-goals into the spec, so exploration can't grow a local change into a rewrite (B04 ch.6).
- Tie every goal in the spec to observable evidence: a test, a metric, a report or a named sign-off (B04 ch.6).
- Fold every clarification agreed in chat back into the committed spec with its reason; otherwise chat and file become two conflicting versions of the truth (B04 ch.6).
- Once acceptance criteria are signed off, a change to them sends the work back to the spec stage instead of being absorbed quietly at review (B13 ch.48).
- When Claude drafts the spec, tell it to mark any section it lacks facts for as PENDING and list the gaps at the end; otherwise it fills them with plausible defaults you discover only when the build implements them (B19 ch.16).
- Before approving the spec, open a new session with none of the drafting context and have it read the spec as the person who must build it, reporting unstated decisions, sections that contradict each other and criteria nobody can check. Fix and rerun until a pass finds no contradictions (B19 ch.16).

## References

- cc:best-practices: most prompts need no setup; the spec interview into SPEC.md and a fresh build session; CLAUDE.md as guidance; thinking phrases are ordinary text.
- cc:permission-modes: what plan mode allows and blocks, entry points, approval options, `Ctrl+G`, `showClearContextOnPlanAccept`, `defaultMode`, the VS Code setting.
- cc:common-workflows: the `⏸ plan mode on` status bar indicator.
- eng:claude-code-best-practices: explore, plan, code, commit; saving the plan as a reset point.
- blog:the-ai-native-sdlc-playbook: what a plan names, interrogating it, `plan.md` committed and kept in sync, first-pass merge metrics.
- course:claude-code-in-action: plan mode for breadth.

Links: run python scripts/cite.py S06

## Further reading

- 101 Claude Code Tips: A Battle-Tested Field Guide for Agentic Coding, Zenva Academy, ch.5 (plan mode and spec-driven work).
- Agentic Coding: Building Reliable Software with AI Agents, Kaven Ward, ch.6 (intent engineering and the mission brief).
- Harness Engineering, Ian Johnson, ch.48 (phases with observable exits).
- Advanced Claude Code – Professional Edition, Javier Rayón, ch.16 (keeping spec gaps visible; an adversarial spec review in a fresh session).
