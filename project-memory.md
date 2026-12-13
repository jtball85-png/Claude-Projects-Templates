# Project Memory
Last updated: 2026-12-13

This file captures decisions, reasoning, and session context that
project-context.md doesn't hold. It is Claude's memory between sessions.

---

## Key decisions (permanent record)

- 2026-08-15 — Repo put under git and pushed to a private GitHub remote for the first time
- 2026-08-15 — Consolidated the two templates into one, branching in `/new-project`
- 2026-08-15 — Removed stale FIN370T files from the repo root; real project lives in its own `Finance-Class` repo
- 2026-08-15 — `git pull`/`git push` added to `/start-of-day`/`/end-of-day` — the gap that let `Finance-Class` silently diverge into two local clones
- 2026-08-15 — GitHub CLI (`gh`) installed and authenticated on this machine, enabling real repo creation from Claude Code for the first time
- 2026-08-15 — `publish-to-github` skill added and wired into `/new-project`'s final step — new projects now get a GitHub repo automatically, name/visibility always confirmed first

---

## Sessions

## Session — 2026-12-13

**Focus:** Review Codex's critique of the overhaul plan, plan and run Phase 0, then Phases 1 and 2 of the template overhaul. Full detail is in the checkpoint entry below.

**Decisions made:**
- Josh approved all 12 Phase 0 decisions; the rewritten `docs/overhaul-plan.md` is the record.
- `overhaul` branch pushed to GitHub for backup; it is not merged and `main` is unchanged.
- Phase 3 (pilot) is to be discussed next session before anything is built.

**Left unresolved:**
- Phase 3 pilot: sample project name/topic and task list still to be decided.
- Root `project-context.md` "What this project is", "Current status", file map and the Cowork tool section describe the pre-overhaul repo; /end-of-day doesn't touch those sections, so they need a deliberate edit.

**Files changed this session:**
 119 files changed, 2951 insertions(+), 1588 deletions(-) (12 commits, a4722a1 … c6bfcba, all on `overhaul`)

## Session — 2026-12-13 (checkpoint)

**Focus:** Template overhaul for Claude Code + Codex: reviewed Codex's critique of `docs/overhaul-plan.md`, ran Phase 0 (verify), rewrote the plan, completed Phase 1 (clean) and Phase 2 (foundation) on the `overhaul` branch.

**Decisions made:**
- Adopted Codex's 6-phase rollout (Verify → Clean → Foundation → Pilot → Harden → Expand) and all 12 recommendations listed in `docs/overhaul-plan.md` (Decisions table): Codex review blocks only High risk and only when available; Sonnet for coder/tester/manager, Opus only for architect; one fix round; 3-level router (Direct/Pair/High risk, risk over file count); main session is the only memory writer; skills stored once in `library/` and generated; hooks tested in both tools before claimed; legacy `library/` folders kept for the 15 existing projects; pilot moved to Phase 3 (two weeks); Bitwarden opt-in; deferred items in `library/lab/README.md`; stricter start-of-day uncommitted-work rule kept.
- Codex never edits memory files; it appends to `codex-handoff.md`, which `/end-of-day` folds into project-memory.md.
- Each generated skill/agent folder has a `.generated.json` lock so `build_template.py --dest` (used by `/sync-tools`) never overwrites local edits without `--force`.

**Problems solved:**
- Memory commits swept in unrelated staged changes: now `git commit -m ... -- <files>` (tested with a staged unrelated file, incl. a first commit).
- Root and template commands had drifted: reconciled, then replaced by generated skills.
- Phase 0 facts (tested, see `docs/phase-0-findings.md`): Claude Code reads AGENTS.md only with no CLAUDE.md (so CLAUDE.md imports `@AGENTS.md`); Claude Code does not read `.agents/skills/`, Codex does; `disable-model-invocation` and Codex `allow_implicit_invocation: false` both work; Codex hooks may not block on Windows; Claude Code ignores project instructions in temp folders.
- Updated the `claude` CLI 2.1.235 → 2.1.346, installed Codex CLI 0.177.4 (signed in), renewed Claude sign-in (expires 2027-01-12). PowerShell's default policy blocks npm `.ps1` launchers: use `claude.cmd` / `codex.cmd`.
- Deleted the stale clone at `Documents/GitHub/Claude-Projects-Templates` (nothing local-only in it).

**Left unresolved:**
- Phase 3 pilot not started: needs a sample project name/topic from Josh, created from the template on the `overhaul` branch (copy the folder locally, not from GitHub `main`).
- Usage baseline table in `docs/phase-0-findings.md` not filled in yet.
- Root `project-context.md` "What this project is", Current status and the Cowork tool section are out of date (checkpoint only updates three fields); refresh at `/end-of-day`.
- `overhaul` is pushed to GitHub but not merged; `main` unchanged.

**Files changed this session:**
11 commits on `overhaul` (a4722a1 … 07be3f9): 117 files changed, 2920 insertions(+), 1583 deletions(-). Main areas: `docs/` (plan, critique, findings), `library/skills/` + `library/manifest.toml`, `scripts/build_template.py`, `project-template/` (AGENTS.md, CLAUDE.md, generated skills/agents, docs/HOW-IT-WORKS.md), root AGENTS.md/CLAUDE.md/.claude/skills.
