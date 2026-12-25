---
name: sync-tools
description: Pull the latest skills and dev-team agents from library/ in the Claude-Projects-Templates repo and guardrail hooks into this project, for both Claude (.claude/skills) and Codex (.agents/skills). Never overwrites anything customized here without asking first.
disable-model-invocation: true
---

<!-- Generated from library/skills/sync-tools by scripts/build_template.py. Edit the library copy, then rerun the script. -->

# Sync Tools: pull the latest from library/

Execute these steps in order. Do not skip the confirmation step.

This is for projects made from the template after Dec 2026, which have `.claude/skills/start-of-day/`. An older project (with `.claude/commands/start-of-day.md` instead) uses its own `/sync-tools` command. Don't run this one there; tell Josh and stop.

## 1. Check, then fetch the library

```bash
git status --porcelain -- .claude/skills .agents/skills .claude/agents scripts/hooks
ls -d .sync-tools-tmp
```

- If this folder isn't a git repo, stop: there would be no way back.
- If the first command lists anything, stop. Those are uncommitted changes, and the sync commit would include them. Ask Josh to commit them first.
- The second command should say the folder doesn't exist. If `.sync-tools-tmp` is there, stop and show Josh what's in it. Don't delete it: this run didn't create it.

Then:

```bash
git clone --depth 1 https://github.com/jtball85-png/Claude-Projects-Templates.git .sync-tools-tmp
```

If the clone fails (auth, network, repo not found), stop and show Josh the exact error.

## 2. Dry run

```bash
python .sync-tools-tmp/scripts/build_template.py --dest .
```

It changes nothing. It lists each skill, agent group or hook folder that differs, with one status per file:

| Status | Meaning |
| --- | --- |
| `new` | In the library, not here yet |
| `update` | The library moved on, and this project's copy is unedited, so it's safe to update |
| `customized` | Edited in this project. Updating would overwrite those edits. |
| `remove` | Dropped from the library, unedited here |
| `orphan-customized` | Dropped from the library, but edited here |
| `extra` | A file here the library never had |
| `stale` | A whole generated skill the library no longer ships |

If it prints "Everything is up to date", clean up (step 5) and stop.

## 3. Show Josh and ask

Show the list as a short table. `new`, `update` and `remove` are applied by default; say so.

For each unit with `customized` (or `orphan-customized` / `extra`) files, ask:

"`[unit]` has local edits. Keep yours, take the library version (your edits are lost), or see the diff first?"

To show a diff: `git diff --no-index <this project's file> <the library file under .sync-tools-tmp/library/>`.

## 4. Apply

```bash
python .sync-tools-tmp/scripts/build_template.py --dest . --apply --force <unit> <unit>
```

Pass `--force` only with the units Josh chose to overwrite (for example `claude:dev-team`, or just `dev-team` for every copy of it). Leave `--force` off when he chose none. Customized files that weren't forced stay as they are.

`stale` folders are never deleted automatically. If Josh wants one gone, delete that folder.

If `scripts/hooks/` is new here, the guardrails are installed but switched off. Offer to switch them on, following "Projects already on the new layout" in `.sync-tools-tmp/docs/upgrade-and-restore.md`. Never overwrite this project's `.claude/settings.json`: add the hooks to it.

If files in `scripts/hooks/` or `.codex/hooks.json` changed, tell Josh to open Codex here and approve the hooks again with `/hooks`. Codex skips hooks it hasn't approved, without a warning.

## 5. Clean up

Delete the `.sync-tools-tmp` that this run cloned, whether later steps succeeded, failed or were skipped. If step 1 stopped because the folder was already there, leave it alone.

## 6. Report

In a few lines: what was added, updated and removed, which customized files were kept, and that nothing outside `.claude/skills/`, `.agents/skills/`, `.claude/agents/` and `scripts/hooks/` was touched (apart from the switch-on files, if Josh said yes). Commit only those paths:

```bash
git add -A -- .claude/skills .agents/skills .claude/agents scripts/hooks
git commit -m "Sync tools from library" -- .claude/skills .agents/skills .claude/agents scripts/hooks
```

If the guardrails were switched on, add `.claude/settings.json`, `.codex` and `scripts/project-check.json` to both lines.
