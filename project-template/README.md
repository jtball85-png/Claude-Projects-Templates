# Claude Project Template

A project system for Claude Code and Chat that keeps context between sessions, for apps and general projects alike.

Full guide: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Getting started

**Day one:**

1. Copy this folder and rename it for your project.
2. Open it in VS Code, then open Claude Code.
3. Run `/new-project`.
4. Work.
5. Run `/end-of-day`.

**Every day after that:** `/start-of-day`, work, `/end-of-day`. Run `/checkpoint` before any `/clear`.

## Commands

| Command | When |
| --- | --- |
| `/new-project` | Once, on day one |
| `/start-of-day` | Every session start |
| `/end-of-day` | Every session end |
| `/checkpoint` | Mid-session, before `/clear` |
| `/dev-team` | Optional: multi-step feature work, using the architect, coder, tester and manager subagents |
| `/sync-tools` | Optional: pull the latest tools from `library/` in the templates repo |

## What lives where

```text
your-project/
  .claude/
    agents/        architect, coder, tester, manager (used by /dev-team)
    commands/      the six commands above
    skills/        markitdown, audit-phase, publish-to-github
  Tools/           capture_pages (screenshot helper)
  docs/
    HOW-IT-WORKS.md        the full guide
  project-context.md       project status (updated by /end-of-day)
  project-memory.md        session memory (updated by /end-of-day)
  project-context-archive.md  finished tasks, old change log
  project-memory-archive.md   sessions older than 7 days
  CLAUDE.md                standing rules, auto-loaded by Claude Code
  Project-Instructions.txt paste into your Claude Project's instructions box
```

## API keys

`.env` is gitignored, so keys never reach GitHub. To sync keys between computers with Bitwarden, copy `library/tools/bitwarden-env-sync/` from the templates repo into the project. It's opt-in.

## The one rule

`project-context.md` and `project-memory.md` are the project's memory. Keep them current; `/end-of-day` does it for you.
