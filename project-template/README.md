# Claude Project Template

A project system for Claude Code, Codex and Chat that keeps context between sessions, for apps and general projects alike.

Full guide: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Getting started

**Day one:**

1. Copy this folder and rename it for your project.
2. Open it in VS Code, then open Claude Code.
3. Run `/new-project`.
4. Work.
5. Run `/end-of-day`.

**Every day after that:** `/start-of-day`, work, `/end-of-day`. Run `/checkpoint` before any `/clear`.

## Skills (run as slash commands)

| Command | When |
| --- | --- |
| `/new-project` | Once, on day one |
| `/start-of-day` | Every session start |
| `/end-of-day` | Every session end |
| `/checkpoint` | Mid-session, before `/clear` |
| `/dev-team` | Optional: Pair and High-risk work through the architect, coder, tester and manager subagents, with a Codex review at High risk |
| `/sync-tools` | Optional: pull the latest tools from `library/` in the templates repo |
| `/retro` | About once a month: suggests what to improve or remove in this setup. Changes only what you pick |

## What lives where

```text
your-project/
  .claude/
    agents/        architect, coder, tester, manager (generated; used by /dev-team)
    skills/        the seven skills above + markitdown, audit-phase, publish-to-github (generated)
    settings.json  switches the guardrails on for Claude
  .agents/skills/  the skills Codex can use (generated)
  .codex/          switches the guardrails on for Codex, and a reviewer agent
  scripts/
    hooks/              the guardrail scripts (generated)
    project-check.json  the command that must pass before a commit
  Tools/           capture_pages (screenshot helper)
  docs/
    HOW-IT-WORKS.md        the full guide
  project-context.md       project status (updated by /end-of-day)
  project-memory.md        session memory (updated by /end-of-day)
  project-context-archive.md  finished tasks, old change log
  project-memory-archive.md   sessions older than 7 days
  AGENTS.md                standing rules, shared by Claude Code and Codex
  CLAUDE.md                imports AGENTS.md, plus Claude-only notes
  codex-handoff.md         Codex's work summaries, folded into memory by /end-of-day
  Project-Instructions.txt paste into your Claude Project's instructions box
```

## API keys

`.env` is gitignored, so keys never reach GitHub. To sync keys between computers with Bitwarden, copy `library/tools/bitwarden-env-sync/` from the templates repo into the project. It's opt-in.

## Guardrails

Hooks stop Claude and Codex from editing `.env`, force-pushing, or committing unrelated or failing work. **In Codex they do nothing until you approve them:** open Codex in the project, trust the folder, and approve the hooks with `/hooks`. Details: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md#guardrails).

## The one rule

`project-context.md` and `project-memory.md` are the project's memory. Keep them current; `/end-of-day` does it for you.
