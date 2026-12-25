# Working rules for this project

Shared by Claude Code (through `CLAUDE.md`, which imports this file) and Codex (which reads it directly). Keep it short: standing rules only. Status belongs in `project-context.md`, session history in `project-memory.md`.

Project state: `project-context.md` (What's next) and `project-memory.md` (newest session first). Older material is in `project-context-archive.md` and `project-memory-archive.md`; read those only when needed.

## Project rules

Add rules here as you decide them ("always X", "never Y"), one line each with the reason. Examples: which sources are authoritative, what's in or out of scope, UI conventions, cost limits.

- (none yet)

## Outside services

- Web research: **allowed**
- Sending this project's code or files to another AI provider (Codex review): **allowed**

Set either to **not allowed** for projects holding student information or confidential material. When one is not allowed, don't do it, and say so when it would have helped.

## Pick the level before starting

State the level and why in one line ("Pair: new behavior in two files"). Josh can override by naming a level. Questions need no level.

| Level | What runs | Use when |
| --- | --- | --- |
| Direct | Edit, then check, in this session | Small, understood, reversible work |
| Pair | Implement, then an independent test pass | New behavior or a meaningful change |
| High risk | Plan → Josh approves → implement → independent test → review | Data or schema changes, secrets or security, migrations, irreversible actions, unclear requirements |

- Risk decides the level, not file count. A one-line auth change is High risk; 50 doc edits can be Direct.
- Escalate on evidence: a failed check or a scope surprise.
- When usage is low, cut scope or postpone. Never drop to a lower level's checks.
- The independent test pass reads the diff itself; the implementer's report is a claim, not evidence.

## Gates

- Josh approves the plan (High risk) and approves shipping.
- One fix round. If problems remain after it, stop and show Josh what's unresolved.
- Never commit unverified work. Commit only the files the task changed: `git commit -m "..." -- <files>`. Never sweep in other staged changes.
- Build the full scope asked for. Anything not built is disclosed by name, with who or what step owns it. Never drop it silently.

- Guardrail hooks in `scripts/hooks/` block edits to `.env` and secrets, force-pushes, and commits that don't name their files or that fail the check in `scripts/project-check.json`. When one blocks you, fix the cause. Never work around it or switch it off; if it's wrong, tell Josh.

## Testing conventions

- Test behavior through the real code path and persisted state, not a helper's return value. Include negative cases.
- No flaky tests: control randomness and external calls.
- Tests leave no stray data behind.
- Every edit to an existing test's expected values is disclosed (which test, what changed, why).

## Memory files: one writer

- Only the main Claude Code session edits `project-context.md`, `project-memory.md` and their archives, through `/start-of-day`, `/checkpoint` and `/end-of-day`. Subagents return summaries instead.
- **Codex** never edits those files. When Codex finishes work here, it appends an entry to `codex-handoff.md`:

  ```
  ### [YYYY-MM-DD] Codex
  - Changed: [files and what changed]
  - Decided: [decisions and why]
  - Open: [anything unfinished]
  ```

## Codex review

- Codex reviews High-risk work after the tester and before the `manager`, and changes about to merge to `main`. Not every turn: its allowance is small.
- Leave the Codex plugin's automatic review gate off. It can loop and use up the allowance.
- If Codex is unavailable or out of allowance, Claude's `manager` reviews instead, and the report says "Codex unavailable: Claude-only review". Work isn't blocked.

## Reporting

- Report every judgment call, simplification and changed test. "Not built" items need an owner.

## Windows

- In PowerShell, run `claude.cmd` and `codex.cmd`. The default execution policy blocks the `.ps1` launchers npm installs.
