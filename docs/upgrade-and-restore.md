# Upgrading projects, and going back

Upgrading is optional. An older project keeps working as it is, and nothing here changes a project unless you start it. Do one project at a time, or ask Claude in that project to follow this page.

| Your project has | It is | Use |
| --- | --- | --- |
| `.claude/commands/start-of-day.md` | Older layout (before Dec 2026) | [Older projects](#older-projects) |
| `.claude/skills/start-of-day/` | New layout | [Projects already on the new layout](#projects-already-on-the-new-layout) |

## Older projects

**If you don't want to upgrade:** `/sync-tools` keeps working. It will list `start-of-day`, `end-of-day`, `checkpoint`, `new-project`, `dev-team` and `sync-tools` as new skills. Say no to those, because the project already has them as commands. `retro` is also new; it works there if you want it.

To upgrade, start with nothing uncommitted (`git status` is empty). Run the commands from the project folder.

1. **Make a branch and get the templates.**

   ```bash
   git switch -c template-upgrade
   git clone --depth 1 https://github.com/jtball85-png/Claude-Projects-Templates.git ../templates-tmp
   ```

2. **Add the generated files.** This adds the skills, agents and guardrail scripts. Files that already exist and differ are listed as `customized` and kept.

   ```bash
   python ../templates-tmp/scripts/build_template.py --dest .
   python ../templates-tmp/scripts/build_template.py --dest . --apply
   ```

   The four agents, and any skill that changed, will show as `customized` even if you never edited them, because older projects have no record of the originals. Look at each difference. To take the new version, run the second command again with `--force` and the names, such as `--force dev-team audit-phase`. This replaces your edits to those files.

3. **Copy the files that aren't there yet.** Don't copy over a file the project already has.

   From `../templates-tmp/project-template/`: `AGENTS.md`, `codex-handoff.md`, `.codex/`, `scripts/project-check.json`, `docs/HOW-IT-WORKS.md`, and `.claude/settings.json`. If the project has its own `.claude/settings.json`, add the `PreToolUse` entries to it instead.

4. **Move your rules.** Copy everything you added to `CLAUDE.md` into "Project rules" in `AGENTS.md`. Check that each rule is there, then replace `CLAUDE.md` with the template's version. In `AGENTS.md`, set "Outside services" to **not allowed** if the project holds student information or confidential material.

5. **Remove the old commands.** Delete `start-of-day.md`, `end-of-day.md`, `checkpoint.md`, `new-project.md`, `dev-team.md` and `sync-tools.md` from `.claude/commands/`. If you edited one, move your change into the matching skill first. Keep any other command.

6. **Set the project check** in `scripts/project-check.json`, then [switch the guardrails on in Codex](../project-template/docs/HOW-IT-WORKS.md#guardrails).

7. **Look it over and commit.** The memory files must not appear in the list of changes.

   ```bash
   git add AGENTS.md CLAUDE.md codex-handoff.md .claude .agents .codex scripts docs/HOW-IT-WORKS.md
   git status
   git commit -m "Upgrade to the new project template" -- AGENTS.md CLAUDE.md codex-handoff.md .claude .agents .codex scripts docs/HOW-IT-WORKS.md
   ```

   Delete `../templates-tmp`. Open a new Claude Code session, run `/start-of-day`, and merge the branch when it works.

**To undo it before merging:** `git switch main`, then `git branch -D template-upgrade`.

## Projects already on the new layout

1. Run `/sync-tools`. It adds `scripts/hooks/` and updates the skills and agents you haven't edited.
2. Switch the guardrails on. From `project-template/` in the templates repo, copy `.codex/` and `scripts/project-check.json`. Then add the `PreToolUse` entries from its `.claude/settings.json` to the project's own. Keep any hooks already there.
3. Set the project check, then approve the hooks in Codex with `/hooks`.

`/sync-tools` doesn't touch `AGENTS.md`, `CLAUDE.md` or `docs/`. Compare those by hand if you want the newer wording.

## If a `.env` file was committed

With nothing else staged, run `git rm --cached .env`, then commit with no file list: `git commit -m "Stop tracking .env"`. After that, add `.env` to `.gitignore` and commit `.gitignore` on its own. Naming `.env` in that commit doesn't work. Change every key it held, because the old commits still contain them.

## Going back to the old template

The version from before the overhaul is kept as tag `v1` and branch `v1-legacy`, both at commit `2150610`.

**Start one project from the old template,** from inside the templates repo:

```bash
git archive --format=zip -o ../old-template.zip v1 project-template
```

**Put the whole templates repo back.** This adds a commit that restores every old file. It keeps the history, so you can undo it with `git revert`, and it never needs a force-push. Start with nothing uncommitted.

```bash
git switch -c restore-v1 main
git rm -r -q .
git checkout v1 -- .
git commit -m "Restore the template to v1"
git diff --stat v1 HEAD
```

The last command prints nothing when the restore is exact. Then merge the branch into `main`.
Run these in your own terminal, because the commit guardrail blocks a commit that doesn't name its files.
