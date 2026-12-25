# Library

This is where new agents, skills, commands, tools, and loops land when you find something worth keeping — before deciding whether it belongs in a template by default.

## The convention

- Every component lives in its own subfolder under `agents/`, `skills/`, `commands/`, or `tools/`.
- `reference/` holds outside material kept for study (Matt Pocock's `skills-main`, `Alex`), not components. `lab/` lists candidates that haven't earned a place yet.
- Existing projects' `/sync-tools` pulls from `agents/`, `skills/` and `commands/` on `main`, so don't rename or remove those folders. Older projects will see the ritual skills (`start-of-day`, `end-of-day`, `checkpoint`, `new-project`, `dev-team`, `sync-tools`) listed as new: decline them there, since those projects still run the command versions.
- `manifest.toml` says which skills and agents ship in `project-template/`. `scripts/build_template.py` generates the template's copies from here; never edit the copies.
- Every component has a short README: what it does, where it came from, when to use it, when not to.
- `agents/`, `skills/`, and `commands/` are things Claude Code invokes directly — `/sync-tools` knows how to pull them into a project's `.claude/` folder. `tools/` is different: standalone scripts a human runs directly (double-clicked, or from a terminal), not wired into Claude Code at all. `/sync-tools` doesn't reach these — install by copying the folder's contents in, per its own README.
- A component only gets copied into `project-template/` once you've decided it should ship with every new project by default. Until then, it stays here and you pull it into a specific project manually when you want it.

Templates stay lean. This folder is where things accumulate.

## What's here

| Component | Type | Status |
|---|---|---|
| [dev-team](agents/dev-team/) | agents | Graduated — generated into the template's `.claude/agents/` |
| [sync-tools](commands/sync-tools.md) | commands | Legacy — for projects made before Dec 2026. New projects get the skill version, [skills/sync-tools](skills/sync-tools/) |
| [checkpoint](commands/checkpoint.md) | commands | Legacy — for projects made before Dec 2026. New projects get [skills/checkpoint](skills/checkpoint/) |
| [markitdown](skills/markitdown/) | skills | Graduated — included in the template |
| [remove-ai-marks](skills/remove-ai-marks/) | skills | Library-only — needs an external service, pull in via `/sync-tools` when wanted |
| [publish-to-github](skills/publish-to-github/) | skills | Graduated — included in the template, used by /new-project |
| [retro](skills/retro/) | skills | Graduated — proposes changes to a project's rules and tools, and applies only what is picked. Replaces nothing. Remove it if it goes unused for a few months or its proposals are always declined |
| [audit-phase](skills/audit-phase/) | skills | Graduated — included in the template |
| [start-of-day](skills/start-of-day/), [end-of-day](skills/end-of-day/), [checkpoint](skills/checkpoint/), [new-project](skills/new-project/), [dev-team](skills/dev-team/), [sync-tools](skills/sync-tools/) | skills | Graduated — the session rituals and pipeline, generated into the template (Dec 2026) |
| [hooks](hooks/) | hooks | Graduated — the three guardrails, generated into the template's `scripts/hooks/` (Dec 2026) |
| [bitwarden-env-sync](tools/bitwarden-env-sync/) | tools | Library-only (opt-in) — removed from the template in Dec 2026; copy into a project per its own README when it needs API keys synced |
| [claude-account-switcher](tools/claude-account-switcher/) | tools | Library-only — Windows-only, per-computer setup (not per-project); run `setup.ps1` on each machine per its own README |
