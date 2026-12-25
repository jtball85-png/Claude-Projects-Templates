# How this project system works

Claude has no memory between sessions. Two files are its memory, and a few skills (run as slash commands) keep them current. This page covers the whole system: day one, every day, the optional dev team, and what `/new-project` asks and why.

## The memory files

| File | What it holds | Who updates it |
| --- | --- | --- |
| `project-context.md` | What the project is, where it stands, what's next. App projects also record the architecture decision, tech stack and user flow. | `/end-of-day` and `/checkpoint` |
| `project-memory.md` | Decisions, reasoning and context from each session, newest first | `/end-of-day` and `/checkpoint` |
| `project-context-archive.md`, `project-memory-archive.md` | Finished tasks, change-log entries and sessions older than 7 days, moved word for word | `/end-of-day` |
| `AGENTS.md` | Standing rules, shared by Claude Code and Codex | You, when you decide a rule |
| `CLAUDE.md` | Imports `AGENTS.md`, plus a few Claude-only notes | Rarely |
| `codex-handoff.md` | Summaries of work Codex did, waiting for `/end-of-day` to fold them into memory | Codex |

`/start-of-day` reads the files. You only edit them by hand to correct something.

## Day one of a new project

1. Copy `project-template/` and rename the folder for your project.
2. Open it in VS Code, then open Claude Code.
3. Run `/new-project`. It interviews you, fills out `project-context.md`, creates `project-memory.md`, initializes git, commits, and offers to create the GitHub repo.
4. Work.
5. Run `/end-of-day`.

First time only: the GitHub step needs the GitHub CLI installed and signed in (`winget install --id GitHub.cli`, then `gh auth login --web`). If it's missing, `/new-project` says so and finishes the rest of setup anyway.

## Every working session

| When | Run | What it does |
| --- | --- | --- |
| Start | `/start-of-day` | Stops if anything is uncommitted, so it never pulls over your work. Otherwise it pulls from GitHub, reads both memory files, confirms where things stand, and asks what you're working on. |
| Before `/clear` | `/checkpoint` | Saves session memory mid-session, so clearing the context loses nothing |
| End | `/end-of-day` | Records the session in `project-memory.md`, updates `project-context.md`, archives entries older than 7 days, commits the memory files only, and pushes |

The memory commits include only the memory files. Anything else you have staged stays staged.

## Chat sessions (claude.ai)

Paste `Project-Instructions.txt` into the Claude Project's instructions box once. At the start of each Chat session, paste `project-context.md` so Chat knows where the project stands.

## Codex

Codex reads the same `AGENTS.md` and memory files, so it can pick up when Claude's usage runs out, or review High-risk work. It sees the shared skills in `.agents/skills/` (`start-of-day`, `audit-phase`, `markitdown`, `publish-to-github`). It never edits the memory files: it writes a summary to `codex-handoff.md`, and the next `/end-of-day` folds that into `project-memory.md`. In PowerShell, run `codex.cmd`.

## The dev team (optional)

`/dev-team [direct|pair|high] [spec:<doc or section>] <task>` splits feature work across four subagents. It isn't worth it for small, well-defined edits.

| Role | Job | Can edit? |
| --- | --- | --- |
| architect | Plans the approach. Skipped when a spec or plan already exists. | No |
| coder | Implements the plan | Yes |
| tester | Verifies independently, from the diff, not the coder's report | No |
| Codex | Second opinion from another AI, after the tester (High risk only). If it isn't available, the report says so and work continues. | No |
| manager | Reviews plan, diff, test results and Codex findings against the original ask (High risk only) | No |

The tester and manager are read-only on purpose: an agent grading its own work talks itself past its own mistakes.

**Levels** (risk decides, not file count; the full table is in `AGENTS.md`):

- **direct:** done in the session, plus a check.
- **pair:** coder, then tester.
- **high:** the plan is shown and waits for Josh's approval, then coder, tester, Codex and manager.

The old names `easy`, `medium` and `hard` still work. With no level given, Claude picks one and says why. Only the architect runs on Opus; the others run on Sonnet.

**Fix rounds:** one. If notes remain after one fix round, it stops and shows you the unresolved notes instead of looping.

## Guardrails

Three small scripts in `scripts/hooks/` check what Claude and Codex are about to do.

| Guardrail | Blocks | Still allowed |
| --- | --- | --- |
| `guard_secrets.py` | Changing `.env` files, or data in a `secrets` folder. Deleting, or adding with `git add -f`, a folder that holds one | `.env.example`, code and notes in a `secrets` folder, reading |
| `guard_push.py` | `git push` with any force option | Normal pushes |
| `guard_commit.py` | Commits that don't name their files when others are staged, `git commit -a`, commits of the whole folder, commits of secret files, and commits while the project check fails | Commits of only the memory files, even while the check fails |

**The project check.** Put the command in `scripts/project-check.json`, as a list of words: `{"command": ["python", "verify.py"], "timeout_seconds": 300}`. The longest limit is 540 seconds. With an empty list, commits go through with a note that nothing was verified. The check runs on the files in the folder, including changes that aren't part of the commit.

**Switching them on in Codex.** Codex skips a project's hooks, without saying so, until you trust the folder and approve the hooks. Open Codex in the project and run `/hooks`. Do it again whenever the hooks change.

**Limits.** They catch accidents, not a deliberate workaround: they read the command text, so a script that edits `.env` itself isn't seen, and neither is a first commit made in the same command as `git init`. They don't affect commands you type in your own terminal. If Python is missing, or a guardrail breaks, Claude Code shows "hook failed" and work continues.

**Checking them.** `python scripts/hooks/guard_push.py --selftest`, and the same for the other two.

**Switching them off.** Remove the `PreToolUse` entries from `.claude/settings.json` and `.codex/hooks.json`.

## The Codex plugin (optional)

`/dev-team high` runs the Codex review itself through the Codex CLI, so it needs no plugin. The plugin adds commands you can type. Install it once per computer, in Claude Code:

```text
/plugin marketplace add openai/codex-plugin-cc
/plugin install codex@openai-codex
/reload-plugins
/codex:setup --disable-review-gate
```

Then `/codex:review` reviews your current changes, and `/codex:rescue <problem>` hands Codex something that's stuck. Leave the review gate off: it can loop and use up the allowance.

## What `/new-project` asks

It first asks whether this is an app (something that runs in a browser) or another kind of project, then what the idea is.

**App projects** also get:
- Does it need to save data? (the architecture decision, below)
- Does it need to hide secrets from the browser?
- Tech stack: frontend, backend, database, auth, deployment, APIs.
- User flow, start to finish.
- Data model: the things in the app and how they relate.
- Environment variables it will need (names only, never values).

**Both kinds** then get:
- Current status, and what already exists.
- The first 3 tasks, and whether each is Chat work or Claude Code work.
- The command that checks the project, if there is one.
- Anything broken, blocked or uncertain.

**General projects** also get key terms, folder structure and the most important files.

### The architecture question (apps only)

"Does this app need to remember anything between visits, or between different users?"

| Answer | Build | Deploy |
| --- | --- | --- |
| No | Static frontend: HTML, CSS, JS. No server or database. | Drop the folder on Vercel or Netlify |
| Yes | Full stack: frontend, backend, database. Users log in, data persists, secrets stay off the browser. | A simple stack: HTML/JS + Supabase + Vercel |
| Not sure | Start static | Adding a backend later is easier than removing one |

## More tools

- `/sync-tools` pulls the latest skills, dev-team agents and guardrails from `library/` in the Claude-Projects-Templates repo, for both Claude and Codex. It never overwrites a file you've edited without asking.
- `/retro` looks back over recent sessions and proposes up to five changes to your rules and tools, each with its evidence. It changes only what you pick. Run it about once a month.
- The skills `markitdown`, `audit-phase` and `publish-to-github` ship with the template. See `.claude/skills/`.
- API-key syncing through Bitwarden is opt-in. Copy it from `library/tools/bitwarden-env-sync/` in the templates repo when a project needs it.
