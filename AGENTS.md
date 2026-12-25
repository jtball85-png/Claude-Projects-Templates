# Working rules for the Claude-Projects-Templates repo

Shared by Claude Code (through `CLAUDE.md`) and Codex. These rules are for working on the templates themselves. The rules new projects get are in `project-template/AGENTS.md`.

Repo state: `project-context.md` and `project-memory.md`. The overhaul plan and its status are in `docs/overhaul-plan.md`.

## Layout

- `library/`: the single source of truth for skills (`library/skills/`) the dev-team agents (`library/agents/dev-team/`) and the guardrail hooks (`library/hooks/`).
- `library/manifest.toml`: which components ship in the template, for Claude, Codex or both.
- `project-template/`: copied to start each new project. Its `.claude/skills/`, `.agents/skills/`, `.claude/agents/` and `scripts/hooks/` are **generated**. So is this repo's own `.claude/skills/`.
- `library/reference/`: outside material kept for study. `library/lab/`: candidates not yet adopted. `library/tools/`: opt-in standalone tools.

## Rules

- Edit components only in `library/`. Then run `python scripts/build_template.py`, and confirm with `python scripts/build_template.py --check` before committing. Never edit a file carrying the "Generated from library/..." note.
- Keep `library/agents/`, `library/commands/` and `library/skills/` on `main`. 15 existing projects' `/sync-tools` command pulls from them. Don't rename or remove those folders, or anything in `library/commands/`.
- Template caps: `project-template/AGENTS.md` under 200 lines; about 10 skills, 5 agents and 4 hooks. Adding one at a cap means removing one. New components go through `library/lab/README.md` first.
- After changing the template, the generator or a hook, run `python scripts/acceptance.py`.
- Commit only the files the task changed: `git commit -m "..." -- <files>`.
- Overhaul work happens on the `overhaul` branch. Nothing merges to `main` without Josh's approval at a phase gate.
- Test claims about Claude Code or Codex behavior in a scratch folder before writing them into a rule or a doc. In a temp folder, Claude Code skips project instructions, so test in a normal folder.

## Windows

- In PowerShell, run `claude.cmd` and `codex.cmd`. Scripts and hooks call `python` directly.
